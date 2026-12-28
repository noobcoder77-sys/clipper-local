"""Colores, hoja de estilo e iconos. La identidad de marca se conecta aquí y en MainWindow._build_brand."""
from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

# Grises sin tinte: no alteran la percepción del color del video.
# El color se reserva para significado: estado del candidato, foco y error.
BASE = "#1E1E1E"
RAISED = "#2B2B2B"
LINE = "#454545"
CONTROL = "#707070"  # Borde de controles: 3:1 o más sobre BASE.
TEXT = "#EDEDED"
MUTED = "#ABABAB"
DISABLED = "#7D7D7D"
PRIMARY = "#EDEDED"
ON_PRIMARY = "#1A1A1A"
FOCUS = "#6FA8FF"
SELECTION = "#33445C"
ERROR = "#FF9A8F"
STATUS = {"aceptado": "#62C78A", "pendiente": "#E0B04A", "descartado": "#B4B4B4"}

PATHS = {
    "open": "M3 6h6l2 2h10v11H3z",
    "import": "M12 4v11M7 10l5 5 5-5M4 20h16",
    "export": "M12 15V4M7 9l5-5 5 5M4 20h16",
    "save": "M5 4h11l3 3v13H5zM8 4v5h7V4M8 20v-6h8v6",
    "play": "M7 5v14l11-7z",
    "pause": "M8 5v14M16 5v14",
    "back": "M11 7l-5 5 5 5M18 7l-5 5 5 5",
    "forward": "M13 7l5 5-5 5M6 7l5 5-5 5",
    "volume": "M4 10v4h4l5 4V6L8 10zM16.5 9a4.5 4.5 0 0 1 0 6",
    "search": "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14M16 16l4.5 4.5",
    "add": "M12 5v14M5 12h14",
    "aceptado": "M5 12.5l4.5 4.5L19 7.5",
    "descartado": "M6 6l12 12M18 6L6 18",
    "pendiente": "M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16M12 8v4.5l3 2",
    "mark_start": "M8 4v16M8 6h9l-2.5 3L17 12H8",
    "mark_end": "M16 4v16M16 6H7l2.5 3L7 12h9",
}


def icon(name, color=TEXT):
    result = QIcon()
    for mode, tint in ((QIcon.Mode.Normal, color), (QIcon.Mode.Selected, color), (QIcon.Mode.Disabled, DISABLED)):
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{PATHS[name]}" fill="none" '
               f'stroke="{tint}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>')
        renderer = QSvgRenderer(QByteArray(svg.encode()))
        for size in (18, 27, 36, 54):  # Escalas de Windows de 100 a 300 %.
            pixmap = QPixmap(size, size)
            pixmap.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pixmap)
            renderer.render(painter)
            painter.end()
            result.addPixmap(pixmap, mode)
    return result


STYLE = f"""
QMainWindow, QWidget {{ background:{BASE}; color:{TEXT}; font-family:'Segoe UI Variable Text','Segoe UI'; font-size:13px; }}
QLabel#brand {{ font-size:17px; font-weight:600; }}
QLabel#title {{ font-size:22px; font-weight:600; }}
QLabel#strong {{ font-weight:600; }}
QLabel#muted {{ color:{MUTED}; }}
QLabel[kind="info"] {{ color:{MUTED}; }}
QLabel[kind="ok"] {{ color:{STATUS["aceptado"]}; }}
QLabel[kind="error"] {{ color:{ERROR}; }}
QFrame#drop {{ border:2px dashed {CONTROL}; border-radius:10px; }}
QFrame#drop[over="true"] {{ border-color:{FOCUS}; }}

QPushButton {{ background:{RAISED}; border:1px solid {CONTROL}; border-radius:5px; padding:6px 10px; }}
QPushButton:hover {{ background:#383838; border-color:{MUTED}; }}
QPushButton:pressed {{ background:#242424; }}
QPushButton:focus {{ border-color:{FOCUS}; }}
QPushButton[primary="true"] {{ background:{PRIMARY}; border-color:{PRIMARY}; color:{ON_PRIMARY}; font-weight:600; }}
QPushButton[primary="true"]:hover {{ background:#FFFFFF; }}
QPushButton[primary="true"]:pressed {{ background:#CFCFCF; }}
QPushButton[primary="true"]:focus {{ border:2px solid {FOCUS}; padding:5px 9px; }}
QPushButton:disabled, QPushButton[primary="true"]:disabled {{ color:{DISABLED}; background:{BASE}; border-color:#383838; }}

QTabWidget::pane {{ border:0; border-top:1px solid {LINE}; }}
QTabBar::tab {{ color:{MUTED}; padding:8px 14px; border:0; border-bottom:2px solid transparent; }}
QTabBar::tab:hover {{ color:{TEXT}; }}
QTabBar::tab:selected {{ color:{TEXT}; font-weight:600; border-bottom-color:{TEXT}; }}
QTabBar::tab:selected:focus {{ border-bottom-color:{FOCUS}; }}
QScrollArea {{ border:0; }}

QTableWidget {{ background:{BASE}; alternate-background-color:#242424; border:1px solid {LINE}; border-radius:5px;
    selection-background-color:{SELECTION}; selection-color:{TEXT}; }}
QTableWidget:focus {{ border-color:{FOCUS}; }}
QTableWidget::item {{ padding:5px 3px; }}
QTableWidget::item:selected {{ background:{SELECTION}; }}
QHeaderView::section {{ background:{RAISED}; color:{MUTED}; padding:6px 3px; border:0; }}
QScrollBar {{ background:{BASE}; border:0; margin:0; }}
QScrollBar:vertical {{ width:12px; }}
QScrollBar:horizontal {{ height:12px; }}
QScrollBar::handle {{ background:{CONTROL}; border-radius:4px; margin:2px; }}
QScrollBar::handle:vertical {{ min-height:28px; }}
QScrollBar::handle:horizontal {{ min-width:28px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width:0; height:0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background:transparent; }}

QComboBox, QSpinBox, QDoubleSpinBox {{ background:{RAISED}; border:1px solid {CONTROL}; border-radius:5px; padding:5px; }}
QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{ border-color:{FOCUS}; }}
QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled {{ color:{DISABLED}; background:{BASE}; border-color:#383838; }}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{ subcontrol-origin:border; width:22px; border:0; background:transparent; }}
QAbstractSpinBox::up-button {{ subcontrol-position:top right; }}
QAbstractSpinBox::down-button {{ subcontrol-position:bottom right; }}
QAbstractSpinBox::up-arrow, QAbstractSpinBox::down-arrow {{ image:none; width:0; height:0; }}
QComboBox::drop-down {{ border:0; width:22px; }}
QComboBox::down-arrow {{ image:none; width:0; height:0; }}
QComboBox QAbstractItemView {{ background:{RAISED}; border:1px solid {LINE}; selection-background-color:{SELECTION}; }}

QSlider::groove:horizontal {{ height:4px; background:{LINE}; border-radius:2px; }}
QSlider::sub-page:horizontal {{ background:{MUTED}; border-radius:2px; }}
QSlider::handle:horizontal {{ background:{TEXT}; width:14px; margin:-5px 0; border-radius:7px; }}
QSlider::handle:horizontal:focus {{ background:{FOCUS}; }}
QSlider::handle:horizontal:disabled {{ background:{DISABLED}; }}

QProgressBar {{ background:{RAISED}; border:0; border-radius:3px; text-align:center; min-height:18px; }}
QProgressBar::chunk {{ background:#3F6FAE; border-radius:3px; }}
QToolTip {{ background:{RAISED}; color:{TEXT}; border:1px solid {LINE}; padding:4px; }}
QSplitter::handle {{ background:{LINE}; }}
"""
