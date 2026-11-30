"""Per-document canvas, tools, floating selections and scroll/zoom state."""

from PIL import ImageDraw, ImageOps
from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QScrollArea, QVBoxLayout, QWidget

from porydraw.core.editor import EditorDocument, flood_fill, line_points


def rectangle(a, b):
    return (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]) + 1, max(a[1], b[1]) + 1)


class RasterCanvas(QWidget):
    """Tools operate in image coordinates; overlays never enter exported PNGs."""

    changed = Signal()
    position = Signal(int, int)
    picked = Signal(object)
    error = Signal(str)
    zoom_request = Signal(int, object)

    def __init__(self, document: EditorDocument, settings):
        super().__init__()
        self.doc, self.settings = document, settings
        self.zoom, self.tool, self.active_index = (
            8,
            "brush",
            min(1, max(0, len(document.colors) - 1)),
        )
        self.fg = (244, 244, 244, 255)
        self.selection = None
        self.floating = None
        self.float_pos = (0, 0)
        self.float_before = None
        self.drag_offset = None
        self.start = self.last = None
        self.stroke_before = None
        self.preview = None
        self._cache = None
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.set_zoom(self.zoom)

    def set_zoom(self, value):
        self.zoom = max(1, min(64, value))
        self.setFixedSize(self.doc.image.width * self.zoom, self.doc.image.height * self.zoom)
        self.update()

    def invalidate(self):
        self._cache = None
        self.active_index = min(self.active_index, max(0, len(self.doc.colors) - 1))
        self.set_zoom(self.zoom)

    def notify(self):
        self.invalidate()
        self.changed.emit()

    def color(self, background=False):
        if self.doc.bpp != 24:
            if background or self.tool == "eraser":
                return next((i for i, c in enumerate(self.doc.colors) if c[3] == 0), 0)
            return min(self.active_index, len(self.doc.colors) - 1)
        if background or self.tool == "eraser":
            if self.doc.image.mode != "RGBA":
                self.doc.image = self.doc.image.convert("RGBA")
            return (0, 0, 0, 0)
        if self.fg[3] < 255 and self.doc.image.mode != "RGBA":
            self.doc.image = self.doc.image.convert("RGBA")
        return self.fg if self.doc.image.mode == "RGBA" else self.fg[:3]

    def image_point(self, event, clamp=True):
        x, y = int(event.position().x() // self.zoom), int(event.position().y() // self.zoom)
        if clamp:
            x = max(0, min(self.doc.image.width - 1, x))
            y = max(0, min(self.doc.image.height - 1, y))
        return x, y

    def snap_point(self, point):
        if not self.settings.snap:
            return point
        w, h = self.settings.tile_width, self.settings.tile_height
        return (
            max(0, min(self.doc.image.width - 1, (point[0] // w) * w)),
            max(0, min(self.doc.image.height - 1, (point[1] // h) * h)),
        )

    def paintEvent(self, event):
        painter = QPainter(self)
        checker = QPixmap(16, 16)
        checker.fill(QColor("#c4c8d0"))
        cp = QPainter(checker)
        cp.fillRect(0, 0, 8, 8, QColor("#e7e9ed"))
        cp.fillRect(8, 8, 8, 8, QColor("#e7e9ed"))
        cp.end()
        painter.fillRect(event.rect(), QBrush(checker))
        if self._cache is None:
            rgba = self.doc.image.convert("RGBA")
            self._cache = QImage(
                rgba.tobytes(),
                rgba.width,
                rgba.height,
                rgba.width * 4,
                QImage.Format.Format_RGBA8888,
            ).copy()
        image = self._cache
        if self.preview:
            preview = self.doc.image.copy()
            self.draw_shape(preview, self.start, self.preview, self._gesture_color)
            rgba = preview.convert("RGBA")
            image = QImage(
                rgba.tobytes(),
                rgba.width,
                rgba.height,
                rgba.width * 4,
                QImage.Format.Format_RGBA8888,
            ).copy()
        painter.drawImage(self.rect(), image)
        if self.floating is not None:
            rgba = self.floating.convert("RGBA")
            overlay = QImage(
                rgba.tobytes(),
                rgba.width,
                rgba.height,
                rgba.width * 4,
                QImage.Format.Format_RGBA8888,
            ).copy()
            painter.drawImage(
                QRect(
                    self.float_pos[0] * self.zoom,
                    self.float_pos[1] * self.zoom,
                    rgba.width * self.zoom,
                    rgba.height * self.zoom,
                ),
                overlay,
            )
        visible = event.rect()
        if self.settings.pixel_grid and self.zoom >= 6:
            self._grid(painter, visible, 1, 1, QColor(255, 255, 255, 40))
        if self.settings.tile_grid:
            self._grid(
                painter,
                visible,
                self.settings.tile_width,
                self.settings.tile_height,
                QColor(90, 220, 195, 180),
            )
        bounds = self.selection
        if self.floating is not None:
            x, y = self.float_pos
            bounds = (x, y, x + self.floating.width, y + self.floating.height)
        if bounds:
            x, y, right, bottom = bounds
            painter.setPen(QPen(QColor("#ffdf75"), 1, Qt.PenStyle.DashLine))
            painter.drawRect(
                QRect(
                    x * self.zoom, y * self.zoom, (right - x) * self.zoom, (bottom - y) * self.zoom
                )
            )
            # Full-length guides make selection edges comparable with the tile grid.
            for edge in (x, right):
                painter.drawLine(edge * self.zoom, 0, edge * self.zoom, self.height())
            for edge in (y, bottom):
                painter.drawLine(0, edge * self.zoom, self.width(), edge * self.zoom)
            painter.fillRect(
                max(0, x * self.zoom), max(0, y * self.zoom), 112, 19, QColor("#222633")
            )
            painter.drawText(
                max(0, x * self.zoom) + 4, max(0, y * self.zoom) + 14, f"{right - x} × {bottom - y}"
            )
        painter.end()

    def _grid(self, painter, visible, width, height, color):
        painter.setPen(QPen(color, 1))
        sx, sy = width * self.zoom, height * self.zoom
        for x in range(max(0, visible.left() // sx) * sx, visible.right() + 1, sx):
            painter.drawLine(x, visible.top(), x, visible.bottom())
        for y in range(max(0, visible.top() // sy) * sy, visible.bottom() + 1, sy):
            painter.drawLine(visible.left(), y, visible.right(), y)

    def inside_selection(self, point):
        if self.selection is None:
            return True
        x, y, right, bottom = self.selection
        return x <= point[0] < right and y <= point[1] < bottom

    def put_brush_pixel(self, point):
        if self.inside_selection(point):
            self.doc.image.putpixel(point, self._gesture_color)

    def draw_shape(self, image, a, b, color):
        target = image.copy() if self.selection else image
        draw = ImageDraw.Draw(target)
        if self.tool == "line":
            draw.line([a, b], fill=color)
        else:
            x, y, right, bottom = rectangle(a, b)
            draw.rectangle(
                (x, y, right - 1, bottom - 1),
                outline=color,
                fill=color if self.tool == "filled_rect" else None,
            )
        if self.selection:
            image.paste(target.crop(self.selection), self.selection[:2])

    def mousePressEvent(self, event):
        if event.button() not in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton):
            return
        self.setFocus()
        point = self.image_point(event)
        if self.floating is not None:
            self.drag_offset = (point[0] - self.float_pos[0], point[1] - self.float_pos[1])
            return
        if self.tool == "picker":
            value = self.doc.image.getpixel(point)
            if self.doc.bpp == 24:
                self.fg = (*value, 255) if len(value) == 3 else value
            else:
                self.active_index = value
            self.picked.emit(self.fg if self.doc.bpp == 24 else self.active_index)
            return
        if self.tool == "select":
            if self.selection:
                x, y, right, bottom = self.selection
                if x <= point[0] < right and y <= point[1] < bottom:
                    self.float_before = self.doc.begin()
                    self.floating = self.doc.image.crop(self.selection)
                    self.float_pos = (x, y)
                    self.drag_offset = (point[0] - x, point[1] - y)
                    background = self.color(True)
                    ImageDraw.Draw(self.doc.image).rectangle(
                        (x, y, right - 1, bottom - 1), fill=background
                    )
                    self.selection = None
                    self.invalidate()
                    self.changed.emit()
                    return
            self.start = self.snap_point(point)
            if self.settings.snap:
                x, y = self.start
                self.selection = (
                    x,
                    y,
                    min(self.doc.image.width, x + self.settings.tile_width),
                    min(self.doc.image.height, y + self.settings.tile_height),
                )
            else:
                self.selection = rectangle(self.start, self.start)
            self.update()
            return
        self.start = self.last = point
        self.stroke_before = self.doc.begin()
        self._gesture_color = self.color(event.button() == Qt.MouseButton.RightButton)
        if self.tool == "fill":
            if self.selection and self.inside_selection(point):
                x, y, _, _ = self.selection
                region = self.doc.image.crop(self.selection)
                flood_fill(region, (point[0] - x, point[1] - y), self._gesture_color)
                self.doc.image.paste(region, (x, y))
            elif self.selection is None:
                flood_fill(self.doc.image, point, self._gesture_color)
            self.doc.commit(self.stroke_before, "Füllen")
            self.stroke_before = None
            self.start = None
            self.notify()
        elif self.tool in ("brush", "eraser"):
            self.put_brush_pixel(point)
            self.invalidate()
        else:
            self.preview = point
            self.update()

    def mouseMoveEvent(self, event):
        point = self.image_point(event)
        self.position.emit(*point)
        if not event.buttons() & (Qt.MouseButton.LeftButton | Qt.MouseButton.RightButton):
            return
        if self.floating is not None and self.drag_offset:
            free = self.image_point(event, False)
            self.float_pos = (free[0] - self.drag_offset[0], free[1] - self.drag_offset[1])
            if self.settings.snap:
                w, h = self.settings.tile_width, self.settings.tile_height
                self.float_pos = (
                    round(self.float_pos[0] / w) * w,
                    round(self.float_pos[1] / h) * h,
                )
            self.update()
        elif self.start is not None:
            if self.tool == "select":
                end = self.snap_point(point)
                if self.settings.snap:
                    w, h = self.settings.tile_width, self.settings.tile_height
                    # Selection bounds are exclusive; include complete snapped tiles.
                    x, y = min(self.start[0], end[0]), min(self.start[1], end[1])
                    self.selection = (
                        x,
                        y,
                        min(self.doc.image.width, max(self.start[0], end[0]) + w),
                        min(self.doc.image.height, max(self.start[1], end[1]) + h),
                    )
                else:
                    self.selection = rectangle(self.start, point)
                self.update()
            elif self.tool in ("brush", "eraser"):
                for pixel in line_points(self.last, point):
                    self.put_brush_pixel(pixel)
                self.last = point
                self.invalidate()
            else:
                self.preview = point
                self.update()

    def mouseReleaseEvent(self, event):
        self.drag_offset = None
        if self.stroke_before:
            if self.tool in ("brush", "eraser") and self.last is not None:
                for pixel in line_points(self.last, self.image_point(event)):
                    self.put_brush_pixel(pixel)
            if self.preview is not None:
                self.draw_shape(
                    self.doc.image, self.start, self.image_point(event), self._gesture_color
                )
            self.doc.commit(self.stroke_before, "Zeichnen")
            self.stroke_before = self.preview = None
            self.notify()
        self.start = self.last = None

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            delta = event.angleDelta().y()
            if delta:
                self.zoom_request.emit(1 if delta > 0 else -1, event.position().toPoint())
            event.accept()
        else:
            event.ignore()

    def start_paste(self, block):
        if not self.finish_float():
            return False
        self.doc.prepare_paste(block)  # Validate before making a floating selection.
        self.floating = block.copy()
        self.float_before = self.doc.begin()
        self.float_pos = self.selection[:2] if self.selection else (0, 0)
        self.selection = None
        self.update()
        return True

    def finish_float(self):
        if self.floating is None:
            return True
        x, y = self.float_pos
        if (
            x >= self.doc.image.width
            or y >= self.doc.image.height
            or (x + self.floating.width <= 0 or y + self.floating.height <= 0)
        ):
            self.error.emit("Der Ausschnitt liegt vollständig außerhalb des Bildes. Esc bricht ab.")
            return False
        try:
            self.doc.place(self.floating, self.float_pos)
        except ValueError as error:
            self.error.emit(str(error))
            return False
        self.doc.commit(self.float_before, "Ausschnitt platzieren")
        self.selection = (
            max(0, x),
            max(0, y),
            min(self.doc.image.width, x + self.floating.width),
            min(self.doc.image.height, y + self.floating.height),
        )
        self.floating = self.float_before = None
        self.notify()
        return True

    def cancel_float(self):
        if self.float_before:
            self.doc.image, self.doc.bpp = self.float_before
        self.floating = self.float_before = None
        self.notify()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.finish_float()
        elif event.key() == Qt.Key.Key_Delete and self.selection and self.floating is None:
            self.cut()
        elif event.key() == Qt.Key.Key_Escape:
            self.cancel_float()
            self.selection = None
            self.update()
        elif self.floating is not None and event.key() in (
            Qt.Key.Key_Left,
            Qt.Key.Key_Right,
            Qt.Key.Key_Up,
            Qt.Key.Key_Down,
        ):
            dx = int(event.key() == Qt.Key.Key_Right) - int(event.key() == Qt.Key.Key_Left)
            dy = int(event.key() == Qt.Key.Key_Down) - int(event.key() == Qt.Key.Key_Up)
            self.float_pos = (self.float_pos[0] + dx, self.float_pos[1] + dy)
            self.update()
        else:
            super().keyPressEvent(event)

    def copy_block(self):
        if self.floating is not None:
            return self.floating.copy()
        return self.doc.image.crop(self.selection) if self.selection else None

    def cut(self):
        if self.floating is not None:
            block = self.floating.copy()
            # For a moved block, keep its source cleared. For an unplaced paste,
            # the document is unchanged and the history commit is a no-op.
            self.doc.commit(self.float_before, "Ausschneiden")
            self.floating = self.float_before = None
            self.selection = None
            self.notify()
            return block
        if not self.selection:
            return None
        block = self.copy_block()
        before = self.doc.begin()
        x, y, right, bottom = self.selection
        background = self.color(True)
        ImageDraw.Draw(self.doc.image).rectangle((x, y, right - 1, bottom - 1), fill=background)
        self.doc.commit(before, "Ausschneiden")
        self.selection = None
        self.notify()
        return block

    def flip(self, horizontal, whole=False):
        operation = ImageOps.mirror if horizontal else ImageOps.flip
        if self.floating is not None and not whole:
            self.floating = operation(self.floating)
            self.update()
            return
        if not self.finish_float():
            return
        before = self.doc.begin()
        if self.selection and not whole:
            block = operation(self.doc.image.crop(self.selection))
            self.doc.image.paste(block, self.selection[:2])
        else:
            self.doc.image = operation(self.doc.image)
        self.doc.commit(before, "Horizontal spiegeln" if horizontal else "Vertikal spiegeln")
        self.notify()


class ZoomScrollArea(QScrollArea):
    """Handle Ctrl+wheel in the margins as well as directly over the canvas."""

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier and event.angleDelta().y():
            canvas = self.widget()
            point = canvas.mapFrom(self.viewport(), event.position().toPoint())
            canvas.zoom_request.emit(1 if event.angleDelta().y() > 0 else -1, point)
            event.accept()
        else:
            super().wheelEvent(event)


class EditorView(QWidget):
    """Own independent scroll and integer zoom state for one MDI document."""

    def __init__(self, document, settings):
        super().__init__()
        self.canvas = RasterCanvas(document, settings)
        self.scroll = ZoomScrollArea()
        self.scroll.setWidget(self.canvas)
        self.scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.scroll)
        self.canvas.zoom_request.connect(self.zoom_at)

    def zoom_at(self, direction, point):
        anchor = self.canvas.mapTo(self.scroll.viewport(), point)
        next_zoom = max(1, min(64, self.canvas.zoom + direction))
        ratio = next_zoom / self.canvas.zoom
        image_point = QPoint(round(point.x() * ratio), round(point.y() * ratio))
        self.canvas.set_zoom(next_zoom)
        new_anchor = self.canvas.mapTo(self.scroll.viewport(), image_point)
        self.scroll.horizontalScrollBar().setValue(
            self.scroll.horizontalScrollBar().value() + new_anchor.x() - anchor.x()
        )
        self.scroll.verticalScrollBar().setValue(
            self.scroll.verticalScrollBar().value() + new_anchor.y() - anchor.y()
        )
        self.canvas.changed.emit()
