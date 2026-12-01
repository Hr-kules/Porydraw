"""Pixel-aligned feedback and contrast remain independent of image content."""

import os

os.environ["QT_QPA_PLATFORM"] = "offscreen"

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QCursor, QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QToolButton

from porydraw.core.editor import EditorDocument, signature
from porydraw.settings import Settings
from porydraw.ui.main_window import MainWindow


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(app, tmp_path):
    w = MainWindow(tmp_path / "preferences.toml")
    w.show()
    app.processEvents()
    yield w
    w._closing_approved = True
    w.close()
    app.processEvents()


def motion(canvas, x, y, buttons=Qt.MouseButton.NoButton):
    event = QMouseEvent(
        QEvent.Type.MouseMove,
        QPointF(x, y),
        QPointF(x, y),
        Qt.MouseButton.NoButton,
        buttons,
        Qt.KeyboardModifier.NoModifier,
    )
    QApplication.sendEvent(canvas, event)


def test_cursor_stays_on_one_pixel_until_boundary_is_crossed(window):
    c = window.canvas
    c.set_zoom(16)
    before = signature(c.doc.image, c.doc.bpp)
    motion(c, 33, 49)
    first = c.hover_rect()
    motion(c, 47, 63)
    assert c.hover_cell == (2, 3) and c.hover_rect() == first
    motion(c, 48, 63)
    assert c.hover_cell == (3, 3) and c.hover_rect().x() == 48
    assert signature(c.doc.image, c.doc.bpp) == before and not c.doc.undo


def test_selection_activation_shows_crosshair_without_click_or_motion(window):
    c = window.canvas
    c.set_zoom(8)
    QCursor.setPos(c.mapToGlobal(QPoint(45, 59)))
    window.set_tool("select")
    assert c.selection is None
    assert c.crosshair_origin() == QPoint(40, 56)
    assert c.start is None and not c.doc.undo
    window.set_tool("brush")
    assert c.crosshair_origin() is None


def test_selection_crosshair_respects_tile_snap_but_brush_remains_pixel_based(window):
    c = window.canvas
    c.set_zoom(8)
    window.settings.snap = True
    window.set_tool("select")
    motion(c, 22 * 8 + 3, 7 * 8 + 2)
    assert c.crosshair_origin() == QPoint(16 * 8, 0)
    assert c.hover_cell == (22, 7)
    window.set_tool("brush")
    QTest.mouseClick(c, Qt.MouseButton.LeftButton, pos=QPoint(22 * 8 + 3, 7 * 8 + 2))
    assert c.doc.image.getpixel((22, 7)) == c.active_index
    assert c.doc.image.getpixel((16, 0)) == 0


def test_leave_clears_guides_and_never_touches_pixels(window):
    c = window.canvas
    window.set_tool("select")
    motion(c, 50, 50)
    assert c.crosshair_origin() is not None
    QApplication.sendEvent(c, QEvent(QEvent.Type.Leave))
    assert c.hover_rect() is None and c.crosshair_origin() is None
    assert not c.doc.undo


def test_subpixel_brush_motion_does_not_add_pixels_or_history(window):
    c = window.canvas
    c.set_zoom(16)
    QTest.mousePress(c, Qt.MouseButton.LeftButton, pos=QPoint(33, 49))
    for x, y in [(34, 50), (45, 60), (47, 63)]:
        motion(c, x, y, Qt.MouseButton.LeftButton)
    QTest.mouseRelease(c, Qt.MouseButton.LeftButton, pos=QPoint(47, 63))
    assert sum(value != 0 for value in c.doc.image.tobytes()) == 1
    assert len(c.doc.undo) == 1
    window.undo()
    assert not any(c.doc.image.tobytes())


def test_selection_release_uses_final_pixel_even_without_last_move_event(window):
    c = window.canvas
    c.set_zoom(8)
    window.set_tool("select")
    QTest.mousePress(c, Qt.MouseButton.LeftButton, pos=QPoint(2 * 8 + 1, 3 * 8 + 1))
    QTest.mouseRelease(c, Qt.MouseButton.LeftButton, pos=QPoint(5 * 8 + 1, 7 * 8 + 1))
    assert c.selection == (2, 3, 6, 8)


@pytest.mark.parametrize("background", [(250, 250, 250), (8, 10, 12), (131, 240, 215)])
def test_tile_grid_has_visible_core_and_outline_on_real_color_background(window, background):
    w = window.add_document(EditorDocument.new(32, 32, 24, False))
    c = w.view.canvas
    c.doc.image.paste(background, (0, 0, 32, 32))
    c.invalidate()
    c.set_zoom(8)
    c.hover_cell = None
    window.settings.pixel_grid = False
    window.settings.tile_grid = True
    window.settings.tile_line_width = 2
    before = c.doc.image.tobytes()
    rendered = c.grab().toImage()
    # Tile boundary is at screen x=128; compare an adjacent outline pixel.
    core = rendered.pixelColor(128, 40)
    edge = rendered.pixelColor(126, 40)
    assert core.getRgb()[:3] == (131, 240, 215)
    assert max(edge.getRgb()[:3]) < 64
    assert c.doc.image.tobytes() == before


def test_line_width_persists_and_old_config_migrates(tmp_path):
    path = tmp_path / "settings.toml"
    path.write_text("[display]\ntile_width = 8\n")
    old = Settings(path)
    assert old.tile_line_width == 2 and old.tile_width == 8
    old.tile_line_width = 4
    old.save()
    assert Settings(path).tile_line_width == 4
    path.write_text("[display]\ntile_line_width = 0")
    assert Settings(path).error and Settings(path).tile_line_width == 2


def test_toolbar_uses_icons_below_a_separate_menu(window):
    assert not window.menuBar().isNativeMenuBar()
    assert window.menuBar().actions()[0].menu() is not None
    assert window.file_bar.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonIconOnly
    assert window.tool_bar.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonTextOnly
    for name in ("new", "open", "save", "undo"):
        action = window.actions[name]
        button = window.file_bar.widgetForAction(action)
        assert isinstance(button, QToolButton) and not action.icon().isNull()
        assert button.defaultAction() is action


def test_preferences_apply_line_width_without_changing_image(window):
    before = signature(window.canvas.doc.image, window.canvas.doc.bpp)
    window.preferences.line_width.setValue(3)
    window.preferences.apply()
    assert window.settings.tile_line_width == 3
    assert signature(window.canvas.doc.image, window.canvas.doc.bpp) == before


def test_maximized_document_does_not_turn_menu_bar_into_window_decoration(window):
    sub = window.active()
    sub.showMaximized()
    QApplication.processEvents()
    assert sub.isMaximized()
    assert window.menuBar().cornerWidget(Qt.Corner.TopLeftCorner) is None
    assert window.menuBar().cornerWidget(Qt.Corner.TopRightCorner) is None
    sub.showNormal()
    QApplication.processEvents()
    assert not sub.isMaximized()
