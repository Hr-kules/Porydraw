"""Small code-native toolbar icons; tooltips retain the full action names."""

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF


def action_icon(name):
    pixmap = QPixmap(32, 32)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor("#dce5ef"), 2))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    if name == "new":
        painter.drawRoundedRect(7, 4, 18, 24, 2, 2)
        painter.setPen(QPen(QColor("#83f0d7"), 2))
        painter.drawLine(11, 16, 21, 16)
        painter.drawLine(16, 11, 16, 21)
    elif name == "open":
        painter.drawPolyline(
            QPolygonF(
                [
                    QPointF(4, 24),
                    QPointF(4, 8),
                    QPointF(13, 8),
                    QPointF(16, 11),
                    QPointF(26, 11),
                    QPointF(26, 15),
                ]
            )
        )
        painter.setBrush(QColor("#83f0d7"))
        painter.drawPolygon(
            QPolygonF([QPointF(4, 25), QPointF(9, 15), QPointF(29, 15), QPointF(24, 25)])
        )
    elif name in ("save", "save_all"):
        if name == "save_all":
            painter.drawRoundedRect(10, 3, 18, 22, 1, 1)
            painter.translate(-3, 4)
        painter.setBrush(QColor("#222633"))
        painter.drawRoundedRect(6, 4, 20, 23, 1, 1)
        painter.setBrush(QColor("#83f0d7"))
        painter.drawRect(11, 5, 10, 7)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(10, 18, 12, 8)
    elif name in ("undo", "redo"):
        if name == "redo":
            painter.translate(32, 0)
            painter.scale(-1, 1)
        path = QPainterPath(QPointF(26, 24))
        path.cubicTo(28, 9, 17, 7, 7, 13)
        painter.drawPath(path)
        painter.drawPolyline(QPolygonF([QPointF(8, 5), QPointF(6, 14), QPointF(15, 15)]))
    elif name in ("flip_h", "flip_v"):
        if name == "flip_v":
            painter.translate(32, 0)
            painter.rotate(90)
        painter.setBrush(QColor("#83f0d7"))
        painter.drawPolygon(QPolygonF([QPointF(4, 23), QPointF(12, 8), QPointF(12, 23)]))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPolygon(QPolygonF([QPointF(28, 23), QPointF(20, 8), QPointF(20, 23)]))
        painter.setPen(QPen(QColor("#dce5ef"), 1, Qt.PenStyle.DashLine))
        painter.drawLine(16, 4, 16, 28)
    painter.end()
    return QIcon(pixmap)
