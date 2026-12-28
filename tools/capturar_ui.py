"""Captura la interfaz y recorre importar, detectar, recortar y exportar con la demo.

Uso: capturar_ui.py CARPETA [REVISION_GIT de main_window.py]
"""
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import types

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.config import configure_paths

root = configure_paths()
from PySide6.QtCore import QEventLoop, Qt, QTimer
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox
from app.core.media import probe

SIZES = ((1000, 520), (1366, 768), (1920, 1080))


def window_class(revision):
    if not revision:
        from app.ui.main_window import MainWindow
        return MainWindow
    source = subprocess.run(["git", "show", f"{revision}:app/ui/main_window.py"], cwd=ROOT,
                            check=True, capture_output=True).stdout.decode("utf-8")
    module = types.ModuleType("app.ui.main_window_original")
    module.__package__ = "app.ui"
    exec(compile(source, "main_window_original.py", "exec"), module.__dict__)
    return module.MainWindow


def pause(millis):
    # QTest.qWait retiene el GIL y frena los hilos de trabajo; un bucle de eventos real no.
    loop = QEventLoop()
    QTimer.singleShot(millis, loop.quit)
    loop.exec()


def wait(condition, what, seconds=20):
    limit = time.monotonic() + seconds
    while not condition():
        if time.monotonic() > limit:
            raise SystemExit(f"Tiempo agotado: {what}.")
        pause(20)


def shoot(window, folder, name):
    for width, height in SIZES:
        window.resize(width, height)
        pause(150)
        image = window.grab()
        # grab() no incluye la superficie nativa del video: se dibuja su fotograma actual encima.
        frame = window.video.videoSink().videoFrame().toImage()
        if window.video.isVisible() and not frame.isNull():
            fitted = frame.size().scaled(window.video.size(), Qt.AspectRatioMode.KeepAspectRatio)
            center = window.video.mapTo(window, window.video.rect().center())
            painter = QPainter(image)
            painter.drawImage(center.x() - fitted.width() // 2, center.y() - fitted.height() // 2,
                              frame.scaled(fitted, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            painter.end()
        path = folder / f"{name}_{width}x{height}.png"
        assert image.save(str(path)), path
        needed = window.centralWidget().minimumSizeHint()
        # El mínimo de la ventana puede impedir el tamaño pedido: se informa el real.
        print(f"{path.name}: ventana {window.width()}x{window.height()}, el contenido necesita {needed.width()}x{needed.height()}")
        if len(sys.argv) == 2:
            assert needed.width() <= window.width() and needed.height() <= window.height(), "El contenido no cabe."


def main():
    folder = Path(sys.argv[1]).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    app = QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    QMessageBox.warning = lambda *args: None
    QMessageBox.information = lambda *args: None
    window = window_class(sys.argv[2] if len(sys.argv) > 2 else None)(root)
    window.show()
    shoot(window, folder, "1_vacio")

    window.import_media(str(root / "recordings" / "demo_reacciones.mkv"))
    wait(lambda: not window.busy(), "importar")
    assert window.project, "Primero ejecuta tools/crear_demo.py."
    wait(lambda: window.player.duration() > 0, "cargar la vista previa")
    pause(300)
    shoot(window, folder, "2_importado")

    window.run_job(lambda token, progress: (progress(42, "Analizando niveles de audio…"), time.sleep(1.5)), lambda _: None)
    pause(100)
    shoot(window, folder, "3_trabajando")
    wait(lambda: not window.busy(), "terminar el trabajo de ejemplo")

    started = time.monotonic()
    window.analyze()
    wait(lambda: not window.busy(), "analizar")
    print(f"Detección: {len(window.project.candidates)} candidatos en {time.monotonic() - started:.2f} s")
    assert len(window.project.candidates) == 3
    window.table.selectRow(0)
    window.set_status("aceptado")
    window.table.selectRow(2)
    window.set_status("descartado")
    window.table.selectRow(1)
    window.player.play()
    pause(700)
    window.player.pause()
    pause(200)
    shoot(window, folder, "4_revisar")

    window.end.setValue(window.end.value() - 5)
    window.show_error("Error de ejemplo")
    shoot(window, folder, "5_error_y_ajuste")

    window.apply_trim()
    window.set_status("aceptado")
    clip = window.current_candidate()
    with tempfile.TemporaryDirectory(dir=root / "temp") as output:
        QFileDialog.getExistingDirectory = lambda *args: output
        for mode in ("preciso", "rapido"):
            window.mode.setCurrentIndex(window.mode.findData(mode))
            window.export(mode == "preciso")
            wait(lambda: not window.busy(), f"exportar en modo {mode}")
        for path in sorted(Path(output).iterdir()):
            result = probe(path)
            print(f"Exportado {path.name}: {result.duration:.3f} s, {result.codec}, {len(result.audio_tracks)} pista de audio")
        names = [path.suffix for path in Path(output).iterdir()]
        assert sorted(names) == [".mkv", ".mp4", ".mp4"], names
        trimmed = probe(next(Path(output).glob(f"*_clip_{clip.id:03d}_*.mp4")))
        assert abs(trimmed.duration - (clip.end - clip.start)) < 0.2, trimmed.duration
    print(f"Recorte: el candidato {clip.id} pide {clip.end - clip.start:.3f} s y el MP4 dura {trimmed.duration:.3f} s")
    # Las capturas se publican: no deben mostrar la ruta personal.
    window.status.setText(window.status.text().replace(output, "exports"))
    shoot(window, folder, "6_exportado")
    window.dirty = False
    window.close()


if __name__ == "__main__":
    main()
