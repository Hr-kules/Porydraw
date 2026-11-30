"""Pixel-accurate rendering and basic brush interaction."""

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QColor, QMouseEvent, QPainter
from PySide6.QtWidgets import QWidget

from porydraw.core.indexed_image import IndexedImage


class CanvasWidget(QWidget):
    """Render image data and an independent grid overlay.

    A scroll area hosts the fixed-size canvas. Integer zoom keeps coordinate
    conversion straightforward and pixel edges sharp.
    """

    pixel_changed = Signal()
    cursor_moved = Signal(int, int)

    def __init__(self, image: IndexedImage) -> None:
        super().__init__()
        self.image = image
        self.active_index = min(12, len(image.palette) - 1)
        self.zoom = 16
        self.show_grid = True
        self._last: QPoint | None = None
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.set_zoom(self.zoom)

    def set_zoom(self, zoom: int) -> None:
        self.zoom = max(1, min(32, zoom))
        self.setFixedSize(self.image.width * self.zoom, self.image.height * self.zoom)
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        # Integer rectangles without antialiasing preserve crisp pixel edges.
        for y in range(self.image.height):
            for x in range(self.image.width):
                index = self.image.get_pixel(x, y)
                background = QColor("#b7bdc8" if (x // 4 + y // 4) % 2 else "#e1e4ea")
                painter.fillRect(x * self.zoom, y * self.zoom, self.zoom, self.zoom, background)
                color = QColor(*self.image.palette[index], self.image.palette.alpha(index))
                painter.fillRect(x * self.zoom, y * self.zoom, self.zoom, self.zoom, color)
        if self.show_grid and self.zoom >= 4:
            painter.setPen(QColor(255, 255, 255, 45))
            for x in range(self.image.width + 1):
                painter.drawLine(x * self.zoom, 0, x * self.zoom, self.height())
            for y in range(self.image.height + 1):
                painter.drawLine(0, y * self.zoom, self.width(), y * self.zoom)
        painter.end()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._last = None
            self._draw(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        x, y = int(event.position().x()) // self.zoom, int(event.position().y()) // self.zoom
        self.cursor_moved.emit(x, y)
        if event.buttons() & Qt.MouseButton.LeftButton:
            self._draw(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._last = None

    def _draw(self, event: QMouseEvent) -> None:
        x, y = int(event.position().x()) // self.zoom, int(event.position().y()) // self.zoom
        if not 0 <= x < self.image.width or not 0 <= y < self.image.height:
            self._last = None
            return
        # Interpolate to avoid gaps when the mouse moves far between events.
        start = self._last or QPoint(x, y)
        dx, dy = x - start.x(), y - start.y()
        steps = max(abs(dx), abs(dy), 1)
        changed = False
        for step in range(steps + 1):
            px = round(start.x() + dx * step / steps)
            py = round(start.y() + dy * step / steps)
            if self.image.get_pixel(px, py) != self.active_index:
                self.image.set_pixel(px, py, self.active_index)
                changed = True
        self._last = QPoint(x, y)
        self.update()
        if changed:
            self.pixel_changed.emit()
