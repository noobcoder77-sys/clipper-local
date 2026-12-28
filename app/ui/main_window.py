from copy import deepcopy
from pathlib import Path

from PySide6.QtCore import Qt, QUrl, QTimer, Slot
from PySide6.QtGui import QAction, QColor, QIcon, QKeySequence
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (QAbstractItemView, QAbstractSlider, QComboBox,
    QFileDialog, QFrame, QHBoxLayout, QHeaderView, QLabel, QMainWindow, QMessageBox,
    QPushButton, QProgressBar, QScrollArea, QSlider, QSplitter, QStackedWidget,
    QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from app.core.audio import analyze_audio
from app.core.detection import detect_candidates
from app.core.export import export_clip
from app.core.media import probe
from app.core.models import Candidate, DetectionSettings, Project
from app.core.projects import load_project, save_project
from app.identity import DISPLAY_NAME, ICON_PATH, PROJECT_FILTER, VERSION_LABEL
from . import theme
from .widgets import CandidateTable, Combo, ElidedLabel, NumberSpin, SecondsSpin, Timeline
from .workers import Worker

SEARCH_TAB, REVIEW_TAB = 0, 1
MODE_NOTES = {
    "preciso": "Corta en el fotograma elegido y recodifica. Sirve para redes sociales.",
    "rapido": "Copia sin recodificar. El corte depende de los fotogramas clave y puede incluir tiempo adicional.",
}


def set_flag(widget, name, value):
    """Cambia una propiedad usada por la hoja de estilo y la vuelve a aplicar."""
    if widget.property(name) != value:
        widget.setProperty(name, value)
        widget.style().unpolish(widget)
        widget.style().polish(widget)
        widget.update()


def timestamp(seconds):
    millis = max(0, round(seconds * 1000))
    hours, millis = divmod(millis, 3600000)
    minutes, millis = divmod(millis, 60000)
    seconds, millis = divmod(millis, 1000)
    return f"{hours:02}:{minutes:02}:{seconds:02}.{millis:03}"


class NumericItem(QTableWidgetItem):
    def __init__(self, text, value):
        super().__init__(text)
        self.value = value

    def __lt__(self, other):
        return self.value < other.value


class MainWindow(QMainWindow):
    def __init__(self, root):
        super().__init__()
        self.root = Path(root)
        self.project = None
        self.project_path = None
        self.dirty = False
        self.worker = None
        self.job_success = None
        self.current_id = None
        self.review_segment = False
        self.close_after_cancel = False
        self.analyzed = False
        self.setWindowTitle(f"{DISPLAY_NAME} · {VERSION_LABEL}")
        self.resize(1360, 850)
        self.setMinimumSize(1000, 520)
        self.setAcceptDrops(True)
        self._build_ui()
        self._build_player()
        self.setStyleSheet(theme.STYLE)
        self._update_enabled()

    def button(self, text, slot, primary=False, icon=None, key=None, tip=None):
        button = QPushButton(text)
        button.clicked.connect(slot)
        button.setProperty("primary", primary)
        if icon:
            button.setIcon(theme.icon(icon, theme.ON_PRIMARY if primary else theme.TEXT))
        if key:
            button.setShortcut(QKeySequence(key))
        if tip:
            button.setToolTip(f"{tip} ({key})" if key else tip)
        return button

    def label(self, text, name=None, buddy=None, wrap=False):
        label = QLabel(text)
        label.setWordWrap(wrap)
        if name:
            label.setObjectName(name)
        if buddy:
            label.setBuddy(buddy)
            buddy.setAccessibleName(text)
        return label

    def _build_ui(self):
        base = QWidget()
        self.setCentralWidget(base)
        layout = QVBoxLayout(base)
        layout.setContentsMargins(16, 12, 16, 8)
        layout.setSpacing(10)
        layout.addLayout(self._build_header())
        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_empty())
        self.pages.addWidget(self._build_workspace())
        layout.addWidget(self.pages, 1)
        layout.addLayout(self._build_footer())
        for key, slot in ((QKeySequence.StandardKey.Open, self.import_dialog),
                          (QKeySequence.StandardKey.Save, self.save)):
            action = QAction(self)
            action.setShortcut(QKeySequence(key))
            action.triggered.connect(slot)
            self.addAction(action)
        for control in (self.sensitivity, self.before, self.after, self.limit):
            control.valueChanged.connect(self.settings_changed)
        for control in (self.start, self.end):
            control.valueChanged.connect(self.trim_changed)

    def _build_brand(self):
        brand = QWidget()
        row = QHBoxLayout(brand)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        mark = QLabel()
        mark.setPixmap(QIcon(str(ICON_PATH)).pixmap(32, 32))
        row.addWidget(mark)
        row.addWidget(self.label(DISPLAY_NAME, "brand"))
        return brand

    def _build_header(self):
        header = QHBoxLayout()
        header.setSpacing(8)
        header.addWidget(self._build_brand())
        header.addSpacing(16)
        source = QVBoxLayout()
        source.setSpacing(0)
        self.file_name = ElidedLabel()
        self.file_name.setObjectName("strong")
        self.metadata = ElidedLabel()
        self.metadata.setObjectName("muted")
        source.addWidget(self.file_name)
        source.addWidget(self.metadata)
        header.addLayout(source, 1)
        self.import_button = self.button("Importar video", self.import_dialog, icon="import", tip="Importar una grabación (Ctrl+O)")
        self.open_button = self.button("Abrir proyecto", self.open_project, icon="open")
        self.save_button = self.button("Guardar proyecto", self.save, icon="save", tip="Guardar el proyecto (Ctrl+S)")
        for b in (self.import_button, self.open_button, self.save_button):
            header.addWidget(b)
        return header

    def _build_empty(self):
        self.empty = QFrame()
        self.empty.setObjectName("drop")
        column = QWidget()
        column.setMaximumWidth(660)
        centered = QHBoxLayout(self.empty)
        centered.setContentsMargins(48, 24, 48, 24)
        centered.addStretch(1)
        centered.addWidget(column, 100)
        centered.addStretch(1)
        layout = QVBoxLayout(column)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        layout.addStretch()
        layout.addWidget(self.label("Suelta aquí la grabación de tu stream", "title", wrap=True))
        layout.addWidget(self.label("MP4, MKV o MOV. El video se lee desde donde está: no se copia, no se modifica y no sale de esta PC.", "muted", wrap=True))
        actions = QHBoxLayout()
        self.empty_import = self.button("Importar video", self.import_dialog, True, "import")
        self.empty_open = self.button("Abrir proyecto", self.open_project, icon="open")
        actions.addWidget(self.empty_import)
        actions.addWidget(self.empty_open)
        actions.addStretch()
        layout.addSpacing(6)
        layout.addLayout(actions)
        layout.addSpacing(18)
        for step in (f"1. Busca candidatos. {DISPLAY_NAME} detecta picos de volumen.",
                     "2. Revisa cada uno, ajusta su inicio y su final, y acepta los que sirvan.",
                     "3. Exporta los aceptados como clips."):
            layout.addWidget(self.label(step, "muted", wrap=True))
        layout.addStretch()
        return self.empty

    def _build_workspace(self):
        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)
        split.setHandleWidth(1)
        split.addWidget(self._build_preview())
        self.tabs = QTabWidget()
        self.tabs.setMinimumWidth(380)
        self.tabs.addTab(self._build_search(), "Buscar")
        self.tabs.addTab(self._build_review(), "Revisar y exportar")
        side = QWidget()
        side_layout = QVBoxLayout(side)
        side_layout.setContentsMargins(12, 0, 0, 0)
        side_layout.addWidget(self.tabs)
        split.addWidget(side)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 0)
        split.setSizes([790, 550])
        return split

    def _build_preview(self):
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 12, 0)
        left_layout.setSpacing(8)
        self.video = QVideoWidget()
        self.video.setMinimumHeight(160)
        left_layout.addWidget(self.video, 1)
        self.timeline = Timeline()
        self.timeline.setRange(0, 0)
        self.timeline.sliderMoved.connect(self.seek)
        self.timeline.actionTriggered.connect(self.timeline_key)
        left_layout.addWidget(self.timeline)

        playback = QHBoxLayout()
        self.back_button = self.button("5 s", lambda: self.seek(self.player.position()-5000), icon="back", key="J", tip="Retroceder 5 segundos")
        self.back_button.setAccessibleName("Retroceder 5 segundos")
        self.play_button = self.button("Reproducir", self.toggle_play, icon="play", key="K", tip="Reproducir o pausar")
        self.forward_button = self.button("5 s", lambda: self.seek(self.player.position()+5000), icon="forward", key="L", tip="Avanzar 5 segundos")
        self.forward_button.setAccessibleName("Avanzar 5 segundos")
        for b in (self.back_button, self.play_button, self.forward_button):
            playback.addWidget(b)
        self.position_label = QLabel("00:00:00.000 / 00:00:00.000")
        playback.addWidget(self.position_label)
        playback.addStretch()
        speaker = QLabel()
        speaker.setPixmap(theme.icon("volume", theme.MUTED).pixmap(18, 18))
        playback.addWidget(speaker)
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(70)
        self.volume.setMinimumWidth(50)
        self.volume.setMaximumWidth(100)
        self.volume.setAccessibleName("Volumen")
        self.volume.setToolTip("Volumen de la vista previa")
        playback.addWidget(self.volume)
        left_layout.addLayout(playback)

        # El corte vive junto al reproductor: se marca mirando el video.
        trim = QHBoxLayout()
        self.start = self.seconds_input(0)
        self.end = self.seconds_input(1)
        self.mark_start = self.button("Inicio aquí", lambda: self.start.setValue(self.player.position()/1000), icon="mark_start", key="I", tip="Usar la posición actual como inicio")
        self.mark_end = self.button("Final aquí", lambda: self.end.setValue(self.player.position()/1000), icon="mark_end", key="O", tip="Usar la posición actual como final")
        self.apply_button = self.button("Aplicar", self.apply_trim, tip="Guardar el inicio y el final en el candidato")
        for spin, name in ((self.start, "Inicio en segundos"), (self.end, "Final en segundos")):
            spin.setAccessibleName(name)
            spin.setToolTip(f"{name} desde el comienzo de la grabación")
            spin.setSuffix(" s")
            spin.setMinimumWidth(108)
        for widget in (self.mark_start, self.start, self.mark_end, self.end):
            trim.addWidget(widget)
        trim.addStretch()
        trim.addWidget(self.apply_button)
        left_layout.addLayout(trim)
        return left

    def _build_search(self):
        page = QWidget()
        form = QVBoxLayout(page)
        form.setContentsMargins(0, 14, 0, 0)
        form.setSpacing(6)
        self.audio_tracks = Combo()
        self.audio_tracks.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.audio_tracks.setMinimumContentsLength(12)
        self.audio_tracks.currentIndexChanged.connect(self.track_changed)
        form.addWidget(self.label("Pista de audio", buddy=self.audio_tracks))
        form.addWidget(self.audio_tracks)
        form.addSpacing(8)

        self.sensitivity = QSlider(Qt.Orientation.Horizontal)
        self.sensitivity.setRange(1, 100)
        self.sensitivity.setValue(50)
        self.sensitivity_label = QLabel("50")
        self.sensitivity.valueChanged.connect(lambda n: self.sensitivity_label.setText(str(n)))
        row = QHBoxLayout()
        row.addWidget(self.label("Sensibilidad", buddy=self.sensitivity))
        row.addStretch()
        row.addWidget(self.sensitivity_label)
        form.addLayout(row)
        form.addWidget(self.sensitivity)
        form.addWidget(self.label("Más alta encuentra cambios menores y también más falsos positivos.", "muted", wrap=True))
        form.addSpacing(8)

        self.before = self.seconds_input(15, 0, 300)
        self.after = self.seconds_input(10, 0.1, 300)
        self.limit = NumberSpin()
        self.limit.setRange(1, 1000)
        self.limit.setValue(100)
        row = QHBoxLayout()
        for text, control in (("Segundos antes", self.before), ("Segundos después", self.after), ("Máximo de candidatos", self.limit)):
            column = QVBoxLayout()
            column.setSpacing(4)
            column.addWidget(self.label(text, buddy=control))
            column.addWidget(control)
            row.addLayout(column, 1)
        form.addLayout(row)
        form.addSpacing(14)
        self.analyze_button = self.button("Buscar candidatos", self.analyze, True, "search")
        form.addWidget(self.analyze_button)
        self.search_hint = self.label("", "muted", wrap=True)
        form.addWidget(self.search_hint)
        form.addStretch()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(page)
        return scroll

    def _build_review(self):
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 10, 0, 0)
        right_layout.setSpacing(8)
        row = QHBoxLayout()
        self.count = QLabel()
        self.count.setObjectName("strong")
        row.addWidget(self.count)
        row.addStretch()
        self.manual_button = self.button("Añadir manual", self.add_manual, icon="add", tip="Crear un segmento desde la posición actual")
        row.addWidget(self.manual_button)
        right_layout.addLayout(row)
        self.table = CandidateTable(0, 7)
        self.table.setAccessibleName("Candidatos")
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setHorizontalHeaderLabels(["N.º", "Inicio", "Final", "Duración", "Intensidad", "Estado", "ID"])
        self.table.hideColumn(6)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setHighlightSections(False)
        self.table.sortByColumn(0, Qt.SortOrder.AscendingOrder)
        self.table.setSortingEnabled(True)
        self.table.itemSelectionChanged.connect(self.select_candidate)
        self.list_empty = self.label("", "muted", wrap=True)
        self.list_empty.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.list_pages = QStackedWidget()
        self.list_pages.addWidget(self.list_empty)
        self.list_pages.addWidget(self.table)
        right_layout.addWidget(self.list_pages, 1)
        states = QHBoxLayout()
        self.accept_button = self.button("Aceptar", lambda: self.set_status("aceptado"), icon="aceptado", key="A", tip="Aceptar la selección")
        self.reject_button = self.button("Descartar", lambda: self.set_status("descartado"), icon="descartado", key="D", tip="Descartar la selección")
        self.pending_button = self.button("Pendiente", lambda: self.set_status("pendiente"), icon="pendiente", key="P", tip="Dejar la selección como pendiente")
        for b in (self.accept_button, self.reject_button, self.pending_button):
            states.addWidget(b)
        right_layout.addLayout(states)
        right_layout.addSpacing(6)
        self.mode = Combo()
        self.mode.setAccessibleName("Formato de exportación")
        self.mode.setToolTip("Los clips llevan la pista de audio elegida en Buscar.")
        self.mode.addItem("Preciso: MP4, H.264 y AAC", "preciso")
        self.mode.addItem("Rápido: MKV, sin recodificar", "rapido")
        right_layout.addWidget(self.mode)
        self.mode_note = self.label(MODE_NOTES["preciso"], "muted", wrap=True)
        self.mode.currentIndexChanged.connect(lambda: self.mode_note.setText(MODE_NOTES[self.mode.currentData()]))
        right_layout.addWidget(self.mode_note)
        export_row = QHBoxLayout()
        self.export_selected = self.button("Exportar selección", lambda: self.export(False))
        self.export_accepted = self.button("Exportar aceptados", lambda: self.export(True), True, "export")
        export_row.addWidget(self.export_selected)
        export_row.addWidget(self.export_accepted)
        right_layout.addLayout(export_row)
        return right

    def _build_footer(self):
        footer = QHBoxLayout()
        self.status = ElidedLabel("Listo. Todo se procesa en esta PC.")
        self.status.setProperty("kind", "info")
        self.status.setMinimumHeight(32)
        self.progress = QProgressBar()
        self.progress.setFixedWidth(220)
        self.progress.setAccessibleName("Progreso de la operación")
        self.cancel_button = self.button("Cancelar", self.cancel_job, icon="descartado")
        footer.addWidget(self.status, 1)
        footer.addWidget(self.progress)
        footer.addWidget(self.cancel_button)
        return footer

    def say(self, text, kind="info"):
        self.status.setText(text)
        set_flag(self.status, "kind", kind)

    def timeline_key(self, action):
        # sliderMoved sólo cubre el ratón; aquí llegan flechas, Re Pág, Av Pág, Inicio y Fin.
        if action != QAbstractSlider.SliderAction.SliderMove.value:
            self.seek(self.timeline.sliderPosition())

    def seconds_input(self, value, minimum=0, maximum=10000000):
        spin = SecondsSpin()
        spin.setRange(minimum, maximum)
        spin.setDecimals(3)
        spin.setValue(value)
        spin.setKeyboardTracking(False)
        return spin

    def _build_player(self):
        self.player = QMediaPlayer(self)
        self.audio_output = QAudioOutput(self)
        self.audio_output.setVolume(0.7)
        self.player.setAudioOutput(self.audio_output)
        self.player.setVideoOutput(self.video)
        self.player.positionChanged.connect(self.position_changed)
        # Al cargar otra fuente llega un 0 transitorio: se conserva la duración ya conocida del proyecto.
        self.player.durationChanged.connect(lambda n: self.timeline.setRange(0, min(n, 2147483647)) if n else None)
        self.player.playbackStateChanged.connect(self.playback_changed)
        self.player.errorOccurred.connect(lambda error, text: self.say(f"No se puede mostrar la vista previa: {text}. Prueba un archivo H.264/AAC.", "error"))
        self.player.tracksChanged.connect(self.sync_preview_audio)
        self.volume.valueChanged.connect(lambda n: self.audio_output.setVolume(n / 100))

    def playback_changed(self, state):
        playing = state == QMediaPlayer.PlaybackState.PlayingState
        self.play_button.setText("Pausar" if playing else "Reproducir")
        self.play_button.setIcon(theme.icon("pause" if playing else "play"))
        self.play_button.setShortcut(QKeySequence("K"))  # setText borra el atajo.

    def busy(self):
        return self.worker is not None

    def _update_enabled(self):
        ready = self.project is not None and not self.busy()
        selected = ready and self.current_candidate() is not None
        for widget in (self.import_button, self.open_button, self.empty_import, self.empty_open):
            widget.setEnabled(not self.busy())
        for widget in (self.import_button, self.open_button, self.save_button):
            widget.setVisible(self.project is not None)  # Sin grabación, la pantalla inicial ya ofrece esas acciones.
        for widget in (self.save_button, self.manual_button, self.audio_tracks, self.sensitivity,
                       self.before, self.after, self.limit, self.mode, self.table):
            widget.setEnabled(ready)
        self.analyze_button.setEnabled(ready and bool(self.project.media.audio_tracks))
        for widget in (self.accept_button, self.reject_button, self.pending_button, self.start, self.end,
                       self.apply_button, self.mark_start, self.mark_end, self.export_selected):
            widget.setEnabled(bool(selected))
        self.export_accepted.setEnabled(bool(ready and any(c.status == "aceptado" for c in self.project.candidates)))
        for widget in (self.play_button, self.back_button, self.forward_button, self.timeline):
            widget.setEnabled(self.project is not None)
        self.cancel_button.setEnabled(self.busy())
        self.cancel_button.setVisible(self.busy())
        self.progress.setVisible(self.busy())

    def run_job(self, action, success):
        if self.busy():
            return
        self.progress.setRange(0, 0)  # Indeterminado hasta el primer porcentaje.
        self.worker = Worker(action, self)
        worker = self.worker
        self.job_success = success
        # Todos los receptores son slots del objeto GUI, con entrega encolada explícita.
        queued = Qt.ConnectionType.QueuedConnection
        worker.progress.connect(self.on_progress, queued)
        worker.succeeded.connect(self.on_job_success, queued)
        worker.failed.connect(self.on_job_error, queued)
        worker.cancelled.connect(self.on_job_cancelled, queued)
        worker.finished.connect(self.job_finished, queued)
        self._update_enabled()
        worker.start()

    @Slot(object)
    def on_job_success(self, result):
        if self.job_success:
            self.job_success(result)

    @Slot(str)
    def on_job_error(self, message):
        self.show_error(message)

    @Slot()
    def on_job_cancelled(self):
        self.say("Operación cancelada. Los clips ya terminados se conservan.")

    @Slot(int, str)
    def on_progress(self, percent, message):
        self.progress.setRange(0, 100)
        self.progress.setValue(percent)
        self.say(message)

    @Slot()
    def job_finished(self):
        old = self.worker
        self.worker = None
        self.job_success = None
        old.deleteLater()
        self.progress.setRange(0, 100)
        self.analyze_button.setText("Buscar candidatos")
        self._update_enabled()
        if self.close_after_cancel:
            self.close_after_cancel = False
            QTimer.singleShot(0, self.close)

    def cancel_job(self):
        if self.worker:
            self.worker.token.cancel()
            self.say("Cancelando…")

    def show_error(self, text):
        self.say("La operación no pudo completarse.", "error")
        QMessageBox.warning(self, "No se pudo completar", str(text))

    def may_discard(self):
        if not self.dirty:
            return True
        answer = QMessageBox.question(self, "Cambios sin guardar", "¿Guardar los cambios del proyecto antes de continuar?",
                                      QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel)
        if answer == QMessageBox.StandardButton.Save:
            return self.save()
        return answer == QMessageBox.StandardButton.Discard

    def import_dialog(self):
        if self.busy():
            return
        path, _ = QFileDialog.getOpenFileName(self, "Importar grabación", str(self.root / "recordings"), "Videos (*.mp4 *.mkv *.mov);;Todos los archivos (*)")
        if path:
            self.import_media(path)

    def import_media(self, path):
        if self.busy() or not self.may_discard():
            return
        self.say("Leyendo metadatos…")
        self.run_job(lambda token, progress: probe(path, token), lambda media: self.install_project(Project(media), None))

    def install_project(self, project, path):
        source_url = QUrl.fromLocalFile(project.media.path)
        source_changed = self.player.source() != source_url
        if source_changed:
            self.player.stop()
        else:
            self.player.pause()
        self.project = project
        self.project_path = path
        self.current_id = None
        self.review_segment = False
        m = project.media
        self.analyzed = False
        tracks = {0: "sin audio", 1: "1 pista de audio"}.get(len(m.audio_tracks), f"{len(m.audio_tracks)} pistas de audio")
        self.file_name.setText(Path(m.path).name)
        self.file_name.setToolTip(m.path)
        self.metadata.setText(f"{timestamp(m.duration)}, {m.width} × {m.height}, {m.fps:.3f} FPS, {m.codec}, {tracks}")
        self.search_hint.setText(f"{DISPLAY_NAME} compara el volumen con lo que suena alrededor. Es una pista para revisar: no reconoce gritos, risas ni buenos clips."
                                 if m.audio_tracks else "Esta grabación no tiene audio, así que no hay nada que buscar. Puedes añadir segmentos en Revisar y exportar.")
        self.audio_tracks.blockSignals(True)
        self.audio_tracks.clear()
        for track in m.audio_tracks:
            channels = {1: "mono", 2: "estéreo"}.get(track.channels, f"{track.channels} canales")
            language = "" if track.language == "und" else track.language
            details = ", ".join(filter(None, (track.title, track.codec, channels, f"{track.sample_rate} Hz", language)))
            self.audio_tracks.addItem(f"Pista {track.index}: {details}", track.index)
        index = self.audio_tracks.findData(project.audio_index)
        self.audio_tracks.setCurrentIndex(max(0, index) if m.audio_tracks else -1)
        self.audio_tracks.blockSignals(False)
        self.project.audio_index = self.audio_tracks.currentData()
        for control, value in ((self.sensitivity, project.settings.sensitivity), (self.before, project.settings.before),
                               (self.after, project.settings.after), (self.limit, project.settings.max_candidates)):
            control.blockSignals(True)
            control.setValue(value)
            control.blockSignals(False)
        self.sensitivity_label.setText(str(project.settings.sensitivity))
        self.start.setMaximum(m.duration)
        self.end.setMaximum(m.duration)
        self.timeline.setRange(0, min(round(m.duration*1000), 2147483647))
        self.timeline.setValue(0)
        # La página del video se muestra antes de cargar la fuente para que exista su superficie.
        self.pages.setCurrentIndex(1)
        self.tabs.setCurrentIndex(REVIEW_TAB if project.candidates else SEARCH_TAB)
        if source_changed:
            self.player.setSource(source_url)
            self.player.pause()  # Muestra el primer fotograma en vez de un cuadro negro.
        self.position_label.setText(f"{timestamp(0)} / {timestamp(m.duration)}")
        self.refresh_table()
        self.dirty = False
        self.say("Proyecto abierto. Elige un candidato para revisarlo." if project.candidates
                 else "Grabación cargada. Busca candidatos o añade un segmento manual.")
        self._update_enabled()

    def settings_changed(self, *args):
        if self.project and not self.busy():
            self.project.settings = self.read_settings()
            self.dirty = True

    def read_settings(self):
        return DetectionSettings(self.sensitivity.value(), self.before.value(), self.after.value(), max_candidates=self.limit.value())

    def track_changed(self):
        if self.project and not self.busy():
            self.project.audio_index = self.audio_tracks.currentData()
            self.dirty = True
            self.sync_preview_audio()

    def sync_preview_audio(self):
        if self.project and self.project.audio_index is not None:
            for i, track in enumerate(self.project.media.audio_tracks):
                if track.index == self.project.audio_index and i < len(self.player.audioTracks()):
                    self.player.setActiveAudioTrack(i)
                    break

    def analyze(self):
        if not self.project or self.busy():
            return
        if self.project.candidates and QMessageBox.question(self, "Repetir análisis", "El nuevo análisis reemplazará los candidatos y ajustes manuales actuales. ¿Continuar?") != QMessageBox.StandardButton.Yes:
            return
        settings = self.read_settings()
        media = deepcopy(self.project.media)
        audio_index = self.audio_tracks.currentData()
        self.player.pause()

        def action(token, progress):
            envelope = analyze_audio(media, settings, token, lambda n, msg: progress(int(n*.85), msg), audio_index)
            return detect_candidates(envelope, media.duration, settings, token, lambda n, msg: progress(85+int(n*.15), msg))

        def complete(candidates):
            self.project.candidates = candidates
            self.project.settings = settings
            self.project.audio_index = audio_index
            self.current_id = None
            self.dirty = True
            self.analyzed = True
            self.refresh_table()
            self.tabs.setCurrentIndex(REVIEW_TAB)
            self.progress.setValue(100)
            if candidates:
                self.say(f"{len(candidates)} candidatos encontrados. Elige uno para revisarlo.", "ok")
            else:
                self.say("El análisis terminó sin candidatos. Prueba con más sensibilidad.")

        self.analyze_button.setText("Buscando…")
        self.run_job(action, complete)

    def refresh_table(self):
        self.table.blockSignals(True)
        self.table.setSortingEnabled(False)
        candidates = self.project.candidates if self.project else []
        self.table.setRowCount(len(candidates))
        selected_row = None
        icons = {status: theme.icon(status, color) for status, color in theme.STATUS.items()}
        for row, c in enumerate(candidates):
            values = [(str(c.id), c.id), (timestamp(c.start), c.start), (timestamp(c.end), c.end),
                      (f"{c.end-c.start:.3f} s", c.end-c.start), (f"{c.score:.1f}", c.score)]
            color = QColor(theme.STATUS[c.status])
            for col, (text, value) in enumerate(values):
                item = NumericItem(text, value)
                if c.status == "descartado":
                    item.setForeground(color)
                self.table.setItem(row, col, item)
            state = QTableWidgetItem(icons[c.status], c.status.capitalize())
            state.setForeground(color)
            self.table.setItem(row, 5, state)
            self.table.setItem(row, 6, QTableWidgetItem(str(c.id)))
            if c.id == self.current_id:
                selected_row = row
        if selected_row is not None:
            self.table.selectRow(selected_row)
        self.table.setSortingEnabled(True)
        self.table.blockSignals(False)
        accepted = sum(c.status == "aceptado" for c in candidates)
        self.count.setText(f"{len(candidates)} candidato{'s' * (len(candidates) != 1)}, {accepted} aceptado{'s' * (accepted != 1)}")
        self.list_empty.setText("No se encontraron cambios claros de volumen. Sube la sensibilidad en Buscar, o añade un segmento manual."
                                if self.analyzed else "Todavía no hay candidatos. Empieza en Buscar, o añade un segmento manual desde la posición actual del video.")
        self.list_pages.setCurrentIndex(1 if candidates else 0)
        self.table.fit_columns()
        self.trim_changed()
        self._update_enabled()

    def trim_pending(self):
        c = self.current_candidate()
        return bool(c and (abs(self.start.value()-c.start) > .0005 or abs(self.end.value()-c.end) > .0005))

    def trim_changed(self, *args):
        set_flag(self.apply_button, "primary", self.trim_pending())
        self.timeline.show_candidates(self.project.candidates if self.project else [], self.current_id,
                                      (self.start.value(), self.end.value()) if self.current_candidate() else None)

    def selected_candidates(self):
        ids = {int(self.table.item(index.row(), 6).text()) for index in self.table.selectionModel().selectedRows()}
        return [c for c in self.project.candidates if c.id in ids] if self.project else []

    def current_candidate(self):
        return next((c for c in self.project.candidates if c.id == self.current_id), None) if self.project else None

    def select_candidate(self):
        row = self.table.currentRow()
        if row < 0 or not self.table.item(row, 6):
            self.current_id = None
        else:
            self.current_id = int(self.table.item(row, 6).text())
            c = self.current_candidate()
            self.start.setValue(c.start)
            self.end.setValue(c.end)
            self.player.pause()
            self.player.setPosition(round(c.start*1000))
            self.review_segment = True
        self.trim_changed()
        self._update_enabled()

    def set_status(self, status):
        chosen = self.selected_candidates()
        for c in chosen:
            c.status = status
        if chosen:
            self.dirty = True
            self.refresh_table()

    def apply_trim(self):
        c = self.current_candidate()
        if c:
            updated = deepcopy(c)
            updated.start, updated.end = self.start.value(), self.end.value()
            try:
                updated.validate(self.project.media.duration)
            except ValueError as exc:
                self.show_error(str(exc))
                return
            c.start, c.end = updated.start, updated.end
            self.dirty = True
            self.player.pause()
            self.player.setPosition(round(c.start*1000))
            self.review_segment = True
            self.refresh_table()
            self.say(f"Candidato {c.id} ajustado: de {timestamp(c.start)} a {timestamp(c.end)}.", "ok")

    def add_manual(self):
        if not self.project or self.busy():
            return
        duration = self.project.media.duration
        event = min(duration, self.player.position()/1000)
        start = max(0.0, min(event, duration-0.1))
        c = Candidate(max((c.id for c in self.project.candidates), default=0)+1, start, min(duration, start+25), event, 0)
        self.project.candidates.append(c)
        self.current_id = c.id
        self.start.setValue(c.start)
        self.end.setValue(c.end)
        self.dirty = True
        self.refresh_table()
        self.say(f"Segmento manual {c.id} añadido. Ajusta su inicio y su final bajo el video.", "ok")

    def toggle_play(self):
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            c = self.current_candidate()
            if c and (self.player.position()/1000 >= c.end or self.player.position()/1000 < c.start):
                self.player.setPosition(round(c.start*1000))
            self.review_segment = c is not None
            self.player.play()

    def seek(self, value):
        self.review_segment = False
        self.player.setPosition(max(0, min(value, self.player.duration())))

    def position_changed(self, position):
        if not self.timeline.isSliderDown():
            self.timeline.setValue(position)
        total = self.project.media.duration if self.project else 0
        self.position_label.setText(f"{timestamp(position/1000)} / {timestamp(total)}")
        c = self.current_candidate()
        if c and self.review_segment and position >= round(c.end*1000):
            self.player.pause()
            self.review_segment = False

    def export(self, accepted):
        if not self.project or self.busy():
            return
        candidates = [c for c in self.project.candidates if c.status == "aceptado"] if accepted else self.selected_candidates()
        if not candidates:
            return
        if self.trim_pending():
            QMessageBox.information(self, "Ajustes pendientes", "Pulsa Aplicar para guardar los tiempos editados antes de exportar.")
            return
        folder = QFileDialog.getExistingDirectory(self, "Carpeta de exportación", str(self.root / "exports"))
        if not folder:
            return
        mode = self.mode.currentData()
        media, candidates = deepcopy(self.project.media), deepcopy(candidates)
        audio_index = self.project.audio_index
        self.player.pause()

        def action(token, progress):
            results = []
            for i, c in enumerate(candidates):
                token.check()
                extension = ".mp4" if mode == "preciso" else ".mkv"
                stem = f"{Path(media.path).stem}_clip_{c.id:03d}_{round(c.start*1000)}"
                path = Path(folder) / (stem+extension)
                suffix = 2
                while path.exists():
                    path = Path(folder) / f"{stem}_{suffix}{extension}"
                    suffix += 1
                try:
                    export_clip(media, c, path, mode, token,
                                lambda n, msg: progress(int((i+n/100)/len(candidates)*100), f"Clip {i+1}/{len(candidates)} · {msg}"), audio_index)
                except Exception as exc:
                    from app.core.process import OperationCancelled
                    if isinstance(exc, OperationCancelled):
                        raise
                    raise RuntimeError(f"Se completaron {len(results)} de {len(candidates)} clips en {folder}.\n{exc}") from exc
                results.append(str(path))
            return results

        def complete(results):
            self.progress.setValue(100)
            done = "1 clip exportado" if len(results) == 1 else f"{len(results)} clips exportados"
            self.say(f"{done} en {folder}", "ok")
            QMessageBox.information(self, "Exportación terminada", f"{done}.\n\n{folder}")

        self.run_job(action, complete)

    def save(self):
        if not self.project or self.busy():
            return False
        suggested = self.project_path or self.root / "projects" / (Path(self.project.media.path).stem+".json")
        path, _ = QFileDialog.getSaveFileName(self, "Guardar proyecto", str(suggested), PROJECT_FILTER, options=QFileDialog.Option.DontConfirmOverwrite)
        if not path:
            return False
        if not path.lower().endswith(".json"):
            path += ".json"
        if Path(path).resolve() == Path(self.project.media.path).resolve():
            self.show_error("El proyecto no puede reemplazar el video original.")
            return False
        overwrite = Path(path).exists()
        if overwrite and QMessageBox.question(self, "Reemplazar proyecto", f"El proyecto {Path(path).name} ya existe. ¿Reemplazarlo?") != QMessageBox.StandardButton.Yes:
            return False
        try:
            save_project(self.project, path, overwrite=overwrite)
        except Exception as exc:
            self.show_error(str(exc))
            return False
        self.project_path = Path(path)
        self.dirty = False
        self.say(f"Proyecto guardado: {Path(path).name}", "ok")
        return True

    def open_project(self):
        if self.busy() or not self.may_discard():
            return
        path, _ = QFileDialog.getOpenFileName(self, "Abrir proyecto", str(self.root / "projects"), PROJECT_FILTER)
        if not path:
            return
        try:
            project, changed = load_project(path)
            if not Path(project.media.path).is_file():
                QMessageBox.information(self, "Localizar grabación", "El video del proyecto cambió de ubicación. Selecciona la grabación original.")
                source, _ = QFileDialog.getOpenFileName(self, "Localizar grabación original", str(self.root), "Videos (*.mp4 *.mkv *.mov)")
                if not source:
                    return
                project.media.path = source
                changed = True
            if changed and QMessageBox.question(self, "Verificar grabación", "El archivo cambió o fue localizado de nuevo. Comprueba que sea la misma grabación. ¿Continuar?") != QMessageBox.StandardButton.Yes:
                return
        except Exception as exc:
            self.show_error(str(exc))
            return

        def action(token, progress):
            media = probe(project.media.path, token)
            for c in project.candidates:
                c.validate(media.duration)
            if project.audio_index is not None and project.audio_index not in [t.index for t in media.audio_tracks]:
                raise ValueError("La pista guardada no existe en esta grabación.")
            project.media = media
            return project

        self.run_job(action, lambda p: self.install_project(p, Path(path)))

    def dragEnterEvent(self, event):
        urls = event.mimeData().urls()
        if not self.busy() and len(urls) == 1 and urls[0].isLocalFile() and Path(urls[0].toLocalFile()).suffix.lower() in (".mp4", ".mkv", ".mov"):
            event.acceptProposedAction()
            set_flag(self.empty, "over", True)

    def dragLeaveEvent(self, event):
        set_flag(self.empty, "over", False)

    def dropEvent(self, event):
        set_flag(self.empty, "over", False)
        urls = event.mimeData().urls()
        if urls:
            self.import_media(urls[0].toLocalFile())
            event.acceptProposedAction()

    def closeEvent(self, event):
        if self.busy():
            if QMessageBox.question(self, "Operación en curso", "¿Cancelar la operación y cerrar cuando termine?") == QMessageBox.StandardButton.Yes:
                self.close_after_cancel = True
                self.cancel_job()
            event.ignore()
        elif self.may_discard():
            self.player.stop()
            self.player.setSource(QUrl())
            self.player.setVideoOutput(None)
            self.player.setAudioOutput(None)
            event.accept()
        else:
            event.ignore()
