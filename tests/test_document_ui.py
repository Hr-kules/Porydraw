"""Regression tests for the actual MDI editor and tool interactions."""

import os

os.environ["QT_QPA_PLATFORM"] = "offscreen"

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QKeySequence, QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from porydraw.core.editor import EditorDocument
from porydraw.ui.main_window import MainWindow


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(app, tmp_path):
    w = MainWindow(tmp_path / "settings.toml")
    w.show()
    app.processEvents()
    yield w
    w._closing_approved = True
    w.close()
    app.processEvents()


def stroke(canvas, a, b):
    z = canvas.zoom
    first, last = (
        QPoint(a[0] * z + z // 2, a[1] * z + z // 2),
        QPoint(b[0] * z + z // 2, b[1] * z + z // 2),
    )
    QTest.mousePress(canvas, Qt.MouseButton.LeftButton, pos=first)
    event = QMouseEvent(
        QEvent.Type.MouseMove,
        QPointF(last),
        QPointF(last),
        Qt.MouseButton.NoButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    QApplication.sendEvent(canvas, event)
    QTest.mouseRelease(canvas, Qt.MouseButton.LeftButton, pos=last)


@pytest.mark.parametrize("tool", ["brush", "line", "rect", "filled_rect", "fill", "eraser"])
def test_tools_undo_as_one_operation(window, tool):
    c = window.canvas
    if tool == "eraser":
        c.doc.image.paste(1, (0, 0, 32, 32))
        c.invalidate()
    original = c.doc.image.tobytes()
    window.set_tool(tool)
    stroke(c, (2, 2), (5, 5))
    assert c.doc.image.tobytes() != original
    assert len(c.doc.undo) == 1
    window.undo()
    assert c.doc.image.tobytes() == original
    window.redo()
    assert c.doc.image.tobytes() != original


def test_separate_windows_preserve_zoom_colors_history(window):
    a = window.active()
    a.view.canvas.set_zoom(3)
    stroke(a.view.canvas, (1, 1), (4, 1))
    b = window.add_document(EditorDocument.new(16, 16, 24))
    b.view.canvas.set_zoom(12)
    b.view.canvas.fg = (10, 20, 30, 255)
    stroke(b.view.canvas, (1, 1), (4, 1))
    window.mdi.setActiveSubWindow(a)
    assert window.canvas.zoom == 3 and a.doc.image.getpixel((1, 1)) == 1
    window.undo()
    assert a.doc.image.getpixel((1, 1)) == 0
    assert b.doc.image.getpixel((1, 1)) == (10, 20, 30, 255)
    window.mdi.setActiveSubWindow(b)
    assert window.canvas.zoom == 12


def test_copy_flip_paste_confirm_and_cancel_move(window):
    c = window.canvas
    c.doc.image.putpixel((0, 0), 1)
    c.doc.image.putpixel((1, 0), 2)
    c.selection = (0, 0, 2, 1)
    window.copy()
    window.paste()
    window.flip(True)
    c.float_pos = (5, 5)
    assert c.finish_float()
    assert [c.doc.image.getpixel((x, 5)) for x in (5, 6)] == [2, 1]
    window.undo()
    assert c.doc.image.getpixel((5, 5)) == 0
    window.redo()
    window.set_tool("select")
    c.selection = (5, 5, 7, 6)
    original = c.doc.image.tobytes()
    stroke(c, (5, 5), (9, 9))
    assert c.floating is not None
    QTest.keyClick(c, Qt.Key.Key_Escape)
    assert c.floating is None and c.doc.image.tobytes() == original


def test_cut_copy_does_not_clear_image_until_cut(window):
    c = window.canvas
    c.doc.image.putpixel((1, 1), 2)
    c.selection = (1, 1, 2, 2)
    window.copy()
    assert c.doc.image.getpixel((1, 1)) == 2
    window.cut()
    assert c.doc.image.getpixel((1, 1)) == 0
    window.undo()
    assert c.doc.image.getpixel((1, 1)) == 2


def test_save_all_cancellation_preserves_open_documents(window, tmp_path, monkeypatch):
    a = window.active()
    b = window.add_document(EditorDocument.new(4, 4, 24))
    answers = iter([(str(tmp_path / "one.png"), ""), ("", "")])
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: next(answers))
    assert not window.save_all()
    assert (tmp_path / "one.png").exists()
    assert len(window.mdi.subWindowList()) == 2
    assert b.doc.dirty and not a.doc.dirty


def test_close_cancel_keeps_all_windows(window, monkeypatch):
    window.add_document(EditorDocument.new())
    replies = iter([QMessageBox.StandardButton.Discard, QMessageBox.StandardButton.Cancel])
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: next(replies))
    assert not window.close()
    assert len(window.mdi.subWindowList()) == 2


def test_palette_import_undo_preserves_transparency_and_pixels(window, tmp_path, monkeypatch):
    from porydraw.core.palette import Palette
    from porydraw.io.pal import save_pal

    path = tmp_path / "two.pal"
    save_pal(Palette([(1, 2, 3), (4, 5, 6)]), path)
    c = window.canvas
    c.doc.image.putpixel((0, 0), 1)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(path), ""))
    window.load_palette()
    assert c.doc.colors == [(1, 2, 3, 0), (4, 5, 6, 255)]
    assert c.doc.image.getpixel((0, 0)) == 1
    window.undo()
    assert len(c.doc.colors) == 16


def test_settings_tab_save_and_reload(window):
    preferences = window.preferences
    window.tabs.setCurrentIndex(1)
    assert not window.actions["brush"].isEnabled()
    preferences.width.setValue(8)
    preferences.edits["brush"].setKeySequence(QKeySequence("P"))
    preferences.apply()
    from porydraw.settings import Settings

    loaded = Settings(window.settings.path)
    assert loaded.tile_width == 8 and loaded.keys["brush"] == "P"
    window.tabs.setCurrentIndex(0)
    assert window.actions["brush"].shortcut().toString() == "P"


def test_indexed_to_rgb_and_back_undo(window, monkeypatch):
    c = window.canvas
    before = c.doc.image.tobytes()
    window.mode.setCurrentIndex(window.mode.findData(24))
    assert c.doc.bpp == 24
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Yes)
    window.mode.setCurrentIndex(window.mode.findData(8))
    assert c.doc.bpp == 8
    window.undo()
    assert c.doc.bpp == 24
    window.undo()
    assert c.doc.bpp == 4 and c.doc.image.tobytes() == before


def test_truecolor_can_use_more_than_sixteen_colors(window):
    w = window.add_document(EditorDocument.new(32, 1, 24, False))
    for x in range(32):
        w.view.canvas.fg = (x * 7, 20, 30, 255)
        stroke(w.view.canvas, (x, 0), (x, 0))
    assert len(set(w.doc.image.get_flattened_data())) == 32


@pytest.mark.parametrize("tool", ["brush", "line", "rect", "filled_rect", "fill"])
def test_selection_clips_drawing(window, tool):
    c = window.canvas
    c.selection = (2, 2, 5, 5)
    window.set_tool(tool)
    stroke(c, (0, 0), (7, 7))
    assert c.doc.image.getpixel((0, 0)) == 0
    assert c.doc.image.getpixel((7, 7)) == 0
    if tool != "fill":
        # Rectangles can have their entire outline outside the selection.
        if tool not in ("rect",):
            assert c.doc.image.getpixel((3, 3)) == 1


def test_rgb_cut_clears_to_alpha_and_undo_restores_storage(window):
    w = window.add_document(EditorDocument.new(3, 1, 24, False))
    c = w.view.canvas
    c.doc.image.putpixel((1, 0), (10, 20, 30))
    c.selection = (1, 0, 2, 1)
    window.cut()
    assert c.doc.image.mode == "RGBA"
    assert c.doc.image.getpixel((1, 0))[3] == 0
    window.undo()
    assert c.doc.image.mode == "RGB" and c.doc.image.getpixel((1, 0)) == (10, 20, 30)


def test_snap_click_selects_tile_containing_cursor(window):
    c = window.canvas
    window.settings.snap = True
    window.set_tool("select")
    stroke(c, (22, 7), (22, 7))
    assert c.selection == (16, 0, 32, 16)


def test_zoom_limits_do_not_change_scroll(window):
    view = window.active().view
    view.canvas.set_zoom(64)
    view.scroll.horizontalScrollBar().setValue(120)
    original = view.scroll.horizontalScrollBar().value()
    view.zoom_at(1, QPoint(200, 200))
    assert view.canvas.zoom == 64 and view.scroll.horizontalScrollBar().value() == original


def test_failed_cross_palette_paste_leaves_image_and_history(window, monkeypatch):
    from PIL import Image

    c = window.canvas
    original = c.doc.image.tobytes()
    window.clipboard = Image.new("RGB", (1, 1), (123, 45, 67))
    messages = []
    monkeypatch.setattr(window, "report", messages.append)
    window.paste()
    assert messages and c.floating is None
    assert c.doc.image.tobytes() == original and not c.doc.undo


def test_ctrl_wheel_event_and_settings_roundtrip_keep_active_document(window):
    from PySide6.QtGui import QWheelEvent

    a = window.active()
    canvas = a.view.canvas
    initial = canvas.zoom
    event = QWheelEvent(
        QPointF(20, 20),
        QPointF(20, 20),
        QPoint(0, 0),
        QPoint(0, 120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.ControlModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(canvas, event)
    assert canvas.zoom == initial + 1
    window.tabs.setCurrentIndex(1)
    assert window.active() is a
    window.tabs.setCurrentIndex(0)
    assert window.active() is a and window.canvas.zoom == initial + 1
