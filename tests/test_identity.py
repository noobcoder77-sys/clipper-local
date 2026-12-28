from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QLabel

from app import __version__
from app.identity import DISPLAY_NAME, ICON_PATH, VERSION_LABEL
from app.ui.main_window import MainWindow


def test_brand_and_title(qapp, tmp_path):
    window = MainWindow(tmp_path)
    try:
        assert window.windowTitle() == f"{DISPLAY_NAME} · v{__version__}"
        assert VERSION_LABEL == f"v{__version__}"
        assert window.findChild(QLabel, "brand").text() == DISPLAY_NAME
    finally:
        window.close()


def test_windows_icon_sizes(qapp):
    sizes = {size.width() for size in QIcon(str(ICON_PATH)).availableSizes()}
    assert {16, 32, 48, 256} <= sizes
