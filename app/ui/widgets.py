from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QComboBox, QDoubleSpinBox, QLabel, QSlider, QSpinBox, QTableWidget

from . import theme


def draw_arrows(widget, *arrows):
    """Fusion deja casi invisibles las flechas de un campo con borde propio; se dibujan aquí."""
    painter = QPainter(widget)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor(theme.TEXT if widget.isEnabled() else theme.DISABLED), 1.5))
    x = widget.width() - 11
    for offset, tip in arrows:
        y = widget.height() / 2 + offset
        painter.drawPolyline([QPointF(x - 3, y - tip), QPointF(x, y + tip), QPointF(x + 3, y - tip)])


class Combo(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        draw_arrows(self, (0, 1.5))


class SpinArrows:
    def __init__(self):
        super().__init__()
        self.lineEdit().setTextMargins(5, 0, 0, 0)

    def paintEvent(self, event):
        super().paintEvent(event)
        draw_arrows(self, (-5, -1.5), (5, 1.5))


class NumberSpin(SpinArrows, QSpinBox):
    pass


class SecondsSpin(SpinArrows, QDoubleSpinBox):
    pass


class ElidedLabel(QLabel):
    """Una línea que se acorta por el centro; text() y el tooltip conservan el texto completo."""
    full_text = ""

    def __init__(self, text=""):
        super().__init__()
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setText(text)

    def text(self):
        return self.full_text

    def setText(self, text):
        self.full_text = text
        self.setToolTip(text)
        self.setAccessibleName(text)
        self.elide()
        self.updateGeometry()

    def elide(self):
        super().setText(self.fontMetrics().elidedText(self.full_text, Qt.TextElideMode.ElideMiddle, self.width()))

    def sizeHint(self):
        return QSize(self.fontMetrics().horizontalAdvance(self.full_text) + 4, super().sizeHint().height())

    def minimumSizeHint(self):
        return QSize(40, super().minimumSizeHint().height())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.elide()


class CandidateTable(QTableWidget):
    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit_columns()

    def fit_columns(self):
        """Oculta Final si no caben todas las columnas: Inicio y Duración ya lo determinan."""
        header = self.horizontalHeader()
        needed = sum(max(self.sizeHintForColumn(c), header.sectionSizeHint(c)) for c in range(6))
        self.setColumnHidden(2, needed > self.viewport().width())


class Timeline(QSlider):
    """Barra de posición que además dibuja los candidatos: el alto es su intensidad y el color su estado."""
    MARGIN = 7

    def __init__(self):
        super().__init__(Qt.Orientation.Horizontal)
        self.candidates = []
        self.current_id = None
        self.trim = None
        self.setFixedHeight(52)
        self.setSingleStep(1000)
        self.setPageStep(10000)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName("Posición en la grabación")
        self.setToolTip("Haz clic o arrastra para recorrer la grabación. Flechas: 1 s. Re Pág y Av Pág: 10 s.")

    def show_candidates(self, candidates, current_id, trim):
        self.candidates, self.current_id, self.trim = candidates, current_id, trim
        self.update()

    def x_at(self, millis):
        return self.MARGIN + millis / max(1, self.maximum()) * (self.width() - 2 * self.MARGIN)

    def move_to(self, x):
        fraction = (x - self.MARGIN) / max(1, self.width() - 2 * self.MARGIN)
        self.setSliderPosition(round(min(1, max(0, fraction)) * self.maximum()))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.setSliderDown(True)
            self.move_to(event.position().x())

    def mouseMoveEvent(self, event):
        if self.isSliderDown():
            self.move_to(event.position().x())

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.setSliderDown(False)

    def wheelEvent(self, event):
        event.ignore()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        track = QRectF(self.MARGIN, 4, self.width() - 2 * self.MARGIN, self.height() - 14)
        painter.setPen(QPen(QColor(theme.FOCUS if self.hasFocus() else theme.LINE), 1))
        painter.setBrush(QColor(theme.RAISED))
        painter.drawRoundedRect(track, 4, 4)

        painter.setPen(Qt.PenStyle.NoPen)
        for c in self.candidates:
            left, right = self.x_at(c.start * 1000), self.x_at(c.end * 1000)
            height = 8 + (track.height() - 10) * c.score / 100
            color = QColor(theme.STATUS[c.status])
            color.setAlphaF(1.0 if c.id == self.current_id else 0.55)
            painter.setBrush(color)
            painter.drawRect(QRectF(left, track.bottom() - height, max(3, right - left), height))

        if self.trim:
            left, right = (self.x_at(seconds * 1000) for seconds in self.trim)
            painter.setPen(QPen(QColor(theme.FOCUS), 2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(QRectF(left, track.top(), max(3, right - left), track.height()))

        x = self.x_at(self.sliderPosition())
        painter.setPen(QPen(QColor(theme.TEXT), 2))
        painter.drawLine(QPointF(x, track.top()), QPointF(x, track.bottom()))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(theme.TEXT))
        bottom = self.height() - 1
        painter.drawPolygon(QPolygonF([QPointF(x, track.bottom()), QPointF(x - 6, bottom), QPointF(x + 6, bottom)]))
