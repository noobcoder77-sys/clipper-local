from copy import deepcopy
from pathlib import Path

from PySide6.QtCore import Qt, QUrl, QTimer, Slot
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDoubleSpinBox, QFileDialog,
    QFormLayout, QFrame, QHBoxLayout, QHeaderView, QLabel, QMainWindow, QMessageBox,
    QPushButton, QProgressBar, QSlider, QSpinBox, QSplitter, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget)

from app.core.audio import analyze_audio
from app.core.detection import detect_candidates
from app.core.export import export_clip
from app.core.media import probe
from app.core.models import Candidate, DetectionSettings, Project
from app.core.projects import load_project, save_project
from .workers import Worker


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
        self.setWindowTitle("Clipper Local · v0.1")
        self.resize(1360, 850)
        self.setMinimumSize(1060, 720)
        self.setAcceptDrops(True)
        self._build_ui()
        self._build_player()
        self._set_style()
        self._update_enabled()

    def button(self, text, slot, primary=False):
        button = QPushButton(text)
        button.clicked.connect(slot)
        if primary:
            button.setObjectName("primary")
        return button

    def _build_ui(self):
        base = QWidget()
        self.setCentralWidget(base)
        layout = QVBoxLayout(base)
        layout.setContentsMargins(22, 18, 22, 18)
        header = QHBoxLayout()
        brand = QLabel("<span style='color:#ad9aff'>Clipper</span> Local <small>v0.1</small>")
        brand.setObjectName("brand")
        header.addWidget(brand)
        header.addStretch()
        self.import_button = self.button("＋ Importar video", self.import_dialog, True)
        self.open_button = self.button("Abrir proyecto", self.open_project)
        self.save_button = self.button("Guardar proyecto", self.save)
        for b in (self.import_button, self.open_button, self.save_button):
            header.addWidget(b)
        layout.addLayout(header)
        subtitle = QLabel("Encuentra cambios sonoros. Revisa el contexto. Elige tus mejores momentos.")
        subtitle.setObjectName("muted")
        layout.addWidget(subtitle)
        self.metadata = QLabel("Arrastra una grabación MP4, MKV o MOV aquí para comenzar.")
        self.metadata.setWordWrap(True)
        self.metadata.setTextFormat(Qt.TextFormat.PlainText)
        self.metadata.setObjectName("metadata")
        layout.addWidget(self.metadata)

        split = QSplitter(Qt.Orientation.Horizontal)
        layout.addWidget(split, 1)
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 12, 0)
        self.video = QVideoWidget()
        self.video.setMinimumHeight(210)
        left_layout.addWidget(self.video, 1)
        self.position_label = QLabel("00:00:00.000 / 00:00:00.000")
        left_layout.addWidget(self.position_label)
        self.timeline = QSlider(Qt.Orientation.Horizontal)
        self.timeline.setRange(0, 0)
        self.timeline.sliderMoved.connect(self.seek)
        left_layout.addWidget(self.timeline)
        playback = QHBoxLayout()
        self.back_button = self.button("−5 s", lambda: self.seek(self.player.position()-5000))
        self.play_button = self.button("▶ Reproducir", self.toggle_play, True)
        self.forward_button = self.button("+5 s", lambda: self.seek(self.player.position()+5000))
        for b in (self.back_button, self.play_button, self.forward_button):
            playback.addWidget(b)
        playback.addWidget(QLabel("Volumen"))
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(70)
        self.volume.setMaximumWidth(90)
        playback.addWidget(self.volume)
        left_layout.addLayout(playback)

        title = QLabel("ANÁLISIS DE AUDIO")
        title.setObjectName("section")
        left_layout.addWidget(title)
        controls = QFormLayout()
        self.audio_tracks = QComboBox()
        self.audio_tracks.currentIndexChanged.connect(self.track_changed)
        controls.addRow("Pista de audio", self.audio_tracks)
        self.sensitivity = QSlider(Qt.Orientation.Horizontal)
        self.sensitivity.setRange(1, 100)
        self.sensitivity.setValue(50)
        self.sensitivity_label = QLabel("50")
        self.sensitivity.valueChanged.connect(lambda n: self.sensitivity_label.setText(str(n)))
        sensitivity_row = QHBoxLayout()
        sensitivity_row.addWidget(self.sensitivity)
        sensitivity_row.addWidget(self.sensitivity_label)
        controls.addRow("Sensibilidad", sensitivity_row)
        margins = QHBoxLayout()
        self.before = self.seconds_input(15, 0, 300)
        self.after = self.seconds_input(10, 0.1, 300)
        margins.addWidget(QLabel("Antes"))
        margins.addWidget(self.before)
        margins.addWidget(QLabel("Después"))
        margins.addWidget(self.after)
        controls.addRow("Contexto (segundos)", margins)
        self.limit = QSpinBox()
        self.limit.setRange(1, 1000)
        self.limit.setValue(100)
        controls.addRow("Máximo de candidatos", self.limit)
        left_layout.addLayout(controls)
        self.analyze_button = self.button("Buscar candidatos", self.analyze, True)
        left_layout.addWidget(self.analyze_button)
        hint = QLabel("La intensidad es una pista para revisar: no identifica por sí sola gritos, risas ni buenos clips.")
        hint.setWordWrap(True)
        hint.setObjectName("muted")
        left_layout.addWidget(hint)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(12, 0, 0, 0)
        row = QHBoxLayout()
        self.count = QLabel("CANDIDATOS · 0")
        self.count.setObjectName("section")
        row.addWidget(self.count)
        row.addStretch()
        self.manual_button = self.button("＋ Manual", self.add_manual)
        row.addWidget(self.manual_button)
        right_layout.addLayout(row)
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["N.º", "Inicio", "Final", "Duración", "Intensidad", "Estado", "ID"])
        self.table.hideColumn(6)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSortingEnabled(True)
        self.table.itemSelectionChanged.connect(self.select_candidate)
        right_layout.addWidget(self.table, 1)
        states = QHBoxLayout()
        self.accept_button = self.button("✓ Aceptar", lambda: self.set_status("aceptado"))
        self.reject_button = self.button("Descartar", lambda: self.set_status("descartado"))
        self.pending_button = self.button("Pendiente", lambda: self.set_status("pendiente"))
        for b in (self.accept_button, self.reject_button, self.pending_button):
            states.addWidget(b)
        right_layout.addLayout(states)
        edit = QHBoxLayout()
        self.start = self.seconds_input(0)
        self.end = self.seconds_input(1)
        edit.addWidget(QLabel("Inicio (s)"))
        edit.addWidget(self.start)
        edit.addWidget(QLabel("Final (s)"))
        edit.addWidget(self.end)
        self.apply_button = self.button("Aplicar", self.apply_trim)
        edit.addWidget(self.apply_button)
        right_layout.addLayout(edit)
        marks = QHBoxLayout()
        self.mark_start = self.button("Usar posición como inicio", lambda: self.start.setValue(self.player.position()/1000))
        self.mark_end = self.button("Usar posición como final", lambda: self.end.setValue(self.player.position()/1000))
        marks.addWidget(self.mark_start)
        marks.addWidget(self.mark_end)
        right_layout.addLayout(marks)
        self.mode = QComboBox()
        self.mode.addItem("Preciso · MP4 · H.264 / AAC · calidad alta", "preciso")
        self.mode.addItem("Rápido · MKV · copiar flujos", "rapido")
        right_layout.addWidget(self.mode)
        note = QLabel("Rápido: el corte depende de los fotogramas clave y puede incluir tiempo adicional. Se exporta la pista elegida.")
        note.setWordWrap(True)
        note.setObjectName("muted")
        right_layout.addWidget(note)
        export_row = QHBoxLayout()
        self.export_selected = self.button("Exportar selección", lambda: self.export(False), True)
        self.export_accepted = self.button("Exportar aceptados", lambda: self.export(True))
        export_row.addWidget(self.export_selected)
        export_row.addWidget(self.export_accepted)
        right_layout.addLayout(export_row)
        split.addWidget(left)
        split.addWidget(right)
        split.setSizes([600, 700])
        footer = QHBoxLayout()
        self.status = QLabel("Listo · procesamiento local")
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.progress = QProgressBar()
        self.progress.setMaximumWidth(220)
        self.cancel_button = self.button("Cancelar", self.cancel_job)
        footer.addWidget(self.status, 1)
        footer.addWidget(self.progress)
        footer.addWidget(self.cancel_button)
        layout.addLayout(footer)
        for key, slot in ((QKeySequence.StandardKey.Open, self.import_dialog),
                          (QKeySequence.StandardKey.Save, self.save)):
            action = QAction(self)
            action.setShortcut(QKeySequence(key))
            action.triggered.connect(slot)
            self.addAction(action)
        for control in (self.sensitivity, self.before, self.after, self.limit):
            control.valueChanged.connect(self.settings_changed)

    def seconds_input(self, value, minimum=0, maximum=10000000):
        spin = QDoubleSpinBox()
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
        self.player.durationChanged.connect(lambda n: self.timeline.setRange(0, min(n, 2147483647)))
        self.player.playbackStateChanged.connect(lambda s: self.play_button.setText("Ⅱ Pausar" if s == QMediaPlayer.PlaybackState.PlayingState else "▶ Reproducir"))
        self.player.errorOccurred.connect(lambda error, text: self.status.setText(f"Vista previa: {text}. Prueba un archivo H.264/AAC."))
        self.player.tracksChanged.connect(self.sync_preview_audio)
        self.volume.valueChanged.connect(lambda n: self.audio_output.setVolume(n / 100))

    def _set_style(self):
        self.setStyleSheet("""
            QMainWindow, QWidget { background:#14151c; color:#e9e8f0; font-family:'Segoe UI'; font-size:12px; }
            QLabel#brand { font-size:25px; font-weight:700; }
            QLabel#muted { color:#a9a9ba; font-size:12px; }
            QLabel#metadata { background:#20222d; border-radius:8px; padding:12px; }
            QLabel#section { color:#bcb4dd; font-weight:700; padding-top:10px; padding-bottom:4px; }
            QPushButton { background:#2a2c3a; border:1px solid #3c3e50; border-radius:6px; padding:9px 10px; }
            QPushButton:hover { background:#39364e; border-color:#9980ef; }
            QPushButton#primary { background:#7354cc; border-color:#8968df; color:white; font-weight:600; }
            QPushButton:disabled { color:#656575; background:#23242d; border-color:#2a2c36; }
            QTableWidget { background:#1b1d27; alternate-background-color:#222431; border:1px solid #363849; border-radius:6px; gridline-color:#303242; }
            QTableWidget::item { padding:6px; }
            QTableWidget::item:selected { background:#4d3b7b; }
            QHeaderView::section { background:#262836; color:#c7c3d8; padding:8px 5px; border:0; }
            QComboBox, QSpinBox, QDoubleSpinBox { background:#242632; border:1px solid #3b3d4f; padding:6px; border-radius:5px; }
            QSlider::groove:horizontal { height:5px; background:#343648; border-radius:2px; }
            QSlider::handle:horizontal { background:#b79af9; width:13px; margin:-5px 0; border-radius:6px; }
            QProgressBar { background:#262836; border:0; border-radius:4px; text-align:center; min-height:18px; }
            QProgressBar::chunk { background:#7354cc; border-radius:4px; }
            QToolTip { background:#292b39; color:#eeeeff; border:1px solid #736292; }
            QSplitter::handle { background:#30313e; width:2px; }
        """)
        self.table.setAlternatingRowColors(True)

    def busy(self):
        return self.worker is not None

    def _update_enabled(self):
        ready = self.project is not None and not self.busy()
        selected = ready and self.current_candidate() is not None
        for widget in (self.import_button, self.open_button):
            widget.setEnabled(not self.busy())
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

    def run_job(self, action, success):
        if self.busy():
            return
        self.progress.setValue(0)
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
        self.status.setText("Operación cancelada. Los clips ya terminados se conservan.")

    @Slot(int, str)
    def on_progress(self, percent, message):
        self.progress.setValue(percent)
        self.status.setText(message)

    @Slot()
    def job_finished(self):
        old = self.worker
        self.worker = None
        self.job_success = None
        old.deleteLater()
        self._update_enabled()
        if self.close_after_cancel:
            self.close_after_cancel = False
            QTimer.singleShot(0, self.close)

    def cancel_job(self):
        if self.worker:
            self.worker.token.cancel()
            self.status.setText("Cancelando…")

    def show_error(self, text):
        self.status.setText("La operación no pudo completarse.")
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
        self.status.setText("Leyendo metadatos…")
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
        self.metadata.setText(f"{Path(m.path).name}\n{timestamp(m.duration)} · {m.width} × {m.height} · {m.fps:.3f} FPS · {m.codec} · {len(m.audio_tracks)} pista(s) de audio")
        self.metadata.setToolTip(m.path)
        self.audio_tracks.blockSignals(True)
        self.audio_tracks.clear()
        for track in m.audio_tracks:
            self.audio_tracks.addItem(f"Pista {track.index} · {track.codec} · {track.channels} canales · {track.sample_rate} Hz · {track.language} {track.title}", track.index)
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
        if source_changed:
            self.player.setSource(source_url)
        self.position_label.setText(f"{timestamp(0)} / {timestamp(m.duration)}")
        self.refresh_table()
        self.dirty = False
        self.status.setText("Grabación cargada. Busca candidatos o añade un segmento manual.")
        self.progress.setValue(0)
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
            self.refresh_table()
            self.progress.setValue(100)
            self.status.setText(f"{len(candidates)} candidatos encontrados. Revisa cada uno; puedes ajustar la sensibilidad.")

        self.run_job(action, complete)

    def refresh_table(self):
        self.table.blockSignals(True)
        self.table.setSortingEnabled(False)
        candidates = self.project.candidates if self.project else []
        self.table.setRowCount(len(candidates))
        selected_row = None
        for row, c in enumerate(candidates):
            values = [(str(c.id), c.id), (timestamp(c.start), c.start), (timestamp(c.end), c.end),
                      (f"{c.end-c.start:.3f} s", c.end-c.start), (f"{c.score:.1f} / 100", c.score)]
            for col, (text, value) in enumerate(values):
                self.table.setItem(row, col, NumericItem(text, value))
            self.table.setItem(row, 5, QTableWidgetItem(c.status))
            self.table.setItem(row, 6, QTableWidgetItem(str(c.id)))
            if c.id == self.current_id:
                selected_row = row
        if selected_row is not None:
            self.table.selectRow(selected_row)
        self.table.setSortingEnabled(True)
        self.table.blockSignals(False)
        self.count.setText(f"CANDIDATOS · {len(candidates)}")
        self._update_enabled()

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
            self.status.setText(f"Candidato {c.id} ajustado: {timestamp(c.start)} → {timestamp(c.end)}")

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
        c = self.current_candidate()
        if c and (abs(self.start.value()-c.start) > .0005 or abs(self.end.value()-c.end) > .0005):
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
            self.status.setText(f"{len(results)} clip(s) exportado(s) en {folder}")
            QMessageBox.information(self, "Exportación terminada", f"Se exportaron {len(results)} clip(s).\n\n{folder}")

        self.run_job(action, complete)

    def save(self):
        if not self.project or self.busy():
            return False
        suggested = self.project_path or self.root / "projects" / (Path(self.project.media.path).stem+".json")
        path, _ = QFileDialog.getSaveFileName(self, "Guardar proyecto", str(suggested), "Proyecto Clipper (*.json)", options=QFileDialog.Option.DontConfirmOverwrite)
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
        self.status.setText(f"Proyecto guardado: {Path(path).name}")
        return True

    def open_project(self):
        if self.busy() or not self.may_discard():
            return
        path, _ = QFileDialog.getOpenFileName(self, "Abrir proyecto", str(self.root / "projects"), "Proyecto Clipper (*.json)")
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

    def dropEvent(self, event):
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
