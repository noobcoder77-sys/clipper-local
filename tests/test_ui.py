import time
from pathlib import Path

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtTest import QTest

from app.core.media import probe
from app.core.models import Candidate, Project
from app.ui.main_window import MainWindow


def wait_until(qapp, condition, timeout=10000):
    started = time.monotonic()
    while not condition() and (time.monotonic()-started)*1000 < timeout:
        qapp.processEvents()
        QTest.qWait(20)
    assert condition(), "La operación de interfaz no terminó a tiempo."


def test_window_and_candidate_edit(qapp, clips, tmp_path):
    window = MainWindow(tmp_path)
    window.show()
    window.install_project(Project(probe(clips["short"]), [Candidate(1, 0, 3, 1, 30)]), None)
    window.table.selectRow(0)
    qapp.processEvents()
    assert window.current_candidate().id == 1
    window.start.setValue(.5)
    window.end.setValue(2.5)
    window.apply_trim()
    assert (window.current_candidate().start, window.current_candidate().end) == (.5, 2.5)
    window.set_status("aceptado")
    assert window.export_accepted.isEnabled()
    window.dirty = False
    window.close()


def test_async_import_analysis_and_heartbeat(qapp, clips, tmp_path):
    window = MainWindow(tmp_path)
    window.show()
    errors = []
    window.show_error = errors.append
    window.import_media(str(clips["bursts"]))
    wait_until(qapp, lambda: not window.busy())
    assert window.project is not None
    heartbeat = []
    timer = QTimer()
    timer.setInterval(5)
    timer.timeout.connect(lambda: heartbeat.append(1))
    timer.start()
    window.analyze()
    wait_until(qapp, lambda: not window.busy(), 20000)
    timer.stop()
    assert not errors
    assert len(window.project.candidates) == 3
    assert len(heartbeat) > 1
    assert window.progress.value() == 100
    window.dirty = False
    window.close()


def test_player_load_seek_and_play(qapp, clips, tmp_path):
    window = MainWindow(tmp_path)
    window.show()
    window.install_project(Project(probe(clips["short"])), None)
    wait_until(qapp, lambda: window.player.duration() > 0)
    assert window.player.error() == QMediaPlayer.Error.NoError
    window.seek(1000)
    window.toggle_play()
    wait_until(qapp, lambda: window.player.position() > 1200)
    window.toggle_play()
    assert window.player.playbackState() == QMediaPlayer.PlaybackState.PausedState
    window.close()


def test_ui_worker_cancel(qapp, clips, tmp_path):
    from app.core.process import CancelToken
    window = MainWindow(tmp_path)
    window.show()
    successes = []

    def action(token, progress):
        while True:
            token.check()
            time.sleep(.01)

    window.run_job(action, successes.append)
    window.cancel_job()
    wait_until(qapp, lambda: not window.busy())
    assert not successes
    assert "cancelada" in window.status.text()
    window.close()


def test_worker_result_is_delivered_on_gui_thread(qapp, tmp_path):
    import threading
    window = MainWindow(tmp_path)
    main_thread = threading.get_ident()
    observations = []
    window.run_job(lambda token, progress: threading.get_ident(),
                   lambda worker_thread: observations.append((worker_thread, threading.get_ident())))
    wait_until(qapp, lambda: not window.busy())
    assert observations[0][0] != main_thread
    assert observations[0][1] == main_thread
    window.close()


def test_ui_batch_export_save_and_open(qapp, clips, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog, QMessageBox
    from app.core.projects import load_project
    window = MainWindow(tmp_path)
    window.show()
    window.install_project(Project(probe(clips["short"]), [Candidate(1, .25, 1.5, .5, 30, "aceptado"),
                                                          Candidate(2, 2, 3, 2.5, 60, "aceptado")]), None)
    messages, errors = [], []
    window.show_error = errors.append
    monkeypatch.setattr(QMessageBox, "information", lambda *args: messages.append(args[-1]))
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *args: str(tmp_path))
    window.export(True)
    wait_until(qapp, lambda: not window.busy(), 15000)
    assert not errors and len(list(tmp_path.glob("*.mp4"))) == 2
    window.export(True)
    wait_until(qapp, lambda: not window.busy(), 15000)
    assert not errors and len(list(tmp_path.glob("*.mp4"))) == 4
    target = tmp_path / "sesión de revisión.json"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args, **kwargs: (str(target), ""))
    assert window.save()
    assert len(load_project(target)[0].candidates) == 2
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(target), ""))
    window.open_project()
    wait_until(qapp, lambda: not window.busy())
    assert not errors and len(window.project.candidates) == 2
    assert window.project.candidates[1].status == "aceptado"
    window.close()


def test_sorted_selection_and_segment_end(qapp, clips, tmp_path):
    from PySide6.QtCore import Qt
    window = MainWindow(tmp_path)
    window.show()
    window.install_project(Project(probe(clips["short"]), [Candidate(1, 0, .8, .5, 30), Candidate(2, 2, 3, 2.5, 60)]), None)
    window.table.sortItems(1, Qt.SortOrder.AscendingOrder)
    window.table.selectRow(0)
    assert window.current_candidate().id == 1
    wait_until(qapp, lambda: window.player.duration() > 0)
    window.toggle_play()
    wait_until(qapp, lambda: window.player.position() >= 800 and window.player.playbackState() == QMediaPlayer.PlaybackState.PausedState)
    assert window.player.position() < 1200
    window.close()
