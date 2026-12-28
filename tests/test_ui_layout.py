from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from app.core.media import probe
from app.core.models import Candidate, Project
from app.ui.main_window import REVIEW_TAB, SEARCH_TAB, MainWindow


def close(window):
    window.dirty = False
    window.close()


def test_pages_tabs_and_empty_states(qapp, clips, tmp_path):
    window = MainWindow(tmp_path)
    window.show()
    assert window.pages.currentIndex() == 0
    assert not window.progress.isVisible() and not window.cancel_button.isVisible()
    window.install_project(Project(probe(clips["silent"])), None)
    assert window.pages.currentIndex() == 1 and window.tabs.currentIndex() == SEARCH_TAB
    assert not window.analyze_button.isEnabled() and "no tiene audio" in window.search_hint.text()
    assert window.list_pages.currentWidget() is window.list_empty
    window.add_manual()
    assert window.list_pages.currentWidget() is window.table
    window.dirty = False
    window.install_project(Project(probe(clips["short"]), [Candidate(1, 0, 3, 1, 30)]), None)
    assert window.tabs.currentIndex() == REVIEW_TAB
    close(window)


def test_shortcuts_and_pending_trim(qapp, clips, tmp_path):
    window = MainWindow(tmp_path)
    window.show()
    window.install_project(Project(probe(clips["short"]), [Candidate(1, 0, 3, 1, 30)]), None)
    window.activateWindow()
    qapp.processEvents()
    window.table.selectRow(0)
    window.table.setFocus()
    QTest.keyClick(window.table, Qt.Key.Key_A)
    QTest.qWait(150)
    assert window.current_candidate().status == "aceptado"
    assert not window.trim_pending()
    window.end.setValue(2)
    assert window.trim_pending() and window.apply_button.property("primary")
    window.apply_trim()
    assert not window.trim_pending() and not window.apply_button.property("primary")
    close(window)


def test_timeline_mouse_and_keyboard_seek(qapp, clips, tmp_path):
    window = MainWindow(tmp_path)
    window.show()
    window.install_project(Project(probe(clips["short"])), None)
    qapp.processEvents()
    positions = []
    window.seek = positions.append
    window.timeline.sliderMoved.connect(positions.append)
    middle = QPoint(window.timeline.width() // 2, window.timeline.height() // 2)
    QTest.mouseClick(window.timeline, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, middle)
    assert positions and abs(positions[-1] - window.timeline.maximum() / 2) < 100
    positions.clear()
    before = window.timeline.sliderPosition()
    QTest.keyClick(window.timeline, Qt.Key.Key_Right)
    assert positions == [before + 1000]
    close(window)


def test_list_order_and_narrow_columns(qapp, clips, tmp_path):
    # El tamaño mínimo se comprueba en tools/capturar_ui.py: offscreen usa otras fuentes, más anchas.
    window = MainWindow(tmp_path)
    window.show()
    window.install_project(Project(probe(clips["short"]), [Candidate(1, 0, 1, .5, 30), Candidate(2, 2, 3, 2.5, 60)]), None)
    assert [window.table.item(row, 6).text() for row in range(2)] == ["1", "2"]
    window.table.resize(1200, 300)
    assert not window.table.isColumnHidden(2)
    window.table.resize(200, 300)
    assert window.table.isColumnHidden(2)
    close(window)
