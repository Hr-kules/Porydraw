"""Raster persistence, history and palette mapping independent of widgets."""

import pytest
from PIL import Image

from porydraw.core.editor import EditorDocument, flood_fill, line_points, set_palette
from porydraw.settings import Settings


@pytest.mark.parametrize("bpp", [4, 8, 24])
@pytest.mark.parametrize("transparent", [False, True])
def test_png_roundtrip_and_savepoint(tmp_path, bpp, transparent):
    doc = EditorDocument.new(4, 2, bpp, transparent)
    doc.image.putpixel(
        (1, 1),
        (20, 30, 40, 128) if bpp == 24 and transparent else ((20, 30, 40) if bpp == 24 else 1),
    )
    path = tmp_path / "sprite.png"
    doc.save(path)
    assert not doc.dirty
    loaded = EditorDocument.open(path)
    assert loaded.bpp == bpp
    assert loaded.image.convert("RGBA").tobytes() == doc.image.convert("RGBA").tobytes()
    before = doc.begin()
    doc.image.putpixel(
        (0, 0), (255, 1, 2, 255) if doc.image.mode == "RGBA" else ((255, 1, 2) if bpp == 24 else 2)
    )
    doc.commit(before, "test")
    assert doc.dirty
    doc.undo_edit()
    assert not doc.dirty
    doc.redo_edit()
    assert doc.dirty


def test_redo_is_removed_by_new_edit():
    doc = EditorDocument.new()
    for x in range(3):
        before = doc.begin()
        doc.image.putpixel((x, 0), 1)
        doc.commit(before, "stroke")
    doc.undo_edit()
    before = doc.begin()
    doc.image.putpixel((10, 0), 2)
    doc.commit(before, "new branch")
    assert not doc.redo and len(doc.undo) == 3


def test_cross_palette_paste_exact_match_and_rejection():
    doc = EditorDocument.new(2, 1, 4)
    source = Image.new("RGBA", (1, 1), (123, 45, 67, 255))
    with pytest.raises(ValueError):
        doc.prepare_paste(source)
    original = doc.image.copy()
    assert doc.image.tobytes() == original.tobytes()
    doc.convert(24)
    doc.place(source, (1, 0))
    assert doc.image.getpixel((1, 0)) == (123, 45, 67, 255)


def test_same_palette_paste_retains_duplicate_indices():
    doc = EditorDocument.new(3, 1, 4)
    colors = doc.colors
    colors[2] = colors[1]
    set_palette(doc.image, colors)
    doc.image.putpixel((0, 0), 2)
    doc.place(doc.image.crop((0, 0, 1, 1)), (2, 0))
    assert doc.image.getpixel((2, 0)) == 2


def test_quantization_limits_and_undo_transparency():
    doc = EditorDocument.new(32, 1, 24)
    for x in range(1, 32):
        doc.image.putpixel((x, 0), (x * 7, x * 3, 42, 255))
    original = doc.image.tobytes()
    doc.convert(4)
    assert len(doc.colors) <= 16 and doc.colors[0][3] == 0
    assert doc.image.getpixel((0, 0)) == 0
    doc.undo_edit()
    assert doc.bpp == 24 and doc.image.tobytes() == original


def test_line_and_fill_respect_storage():
    image = Image.new("P", (5, 5), 0)
    for point in line_points((2, 0), (2, 4)):
        image.putpixel(point, 1)
    flood_fill(image, (0, 0), 2)
    assert image.getpixel((0, 4)) == 2 and image.getpixel((4, 4)) == 0


def test_failed_save_retains_path_dirty_and_existing_bytes(tmp_path, monkeypatch):
    doc = EditorDocument.new()
    path = tmp_path / "sprite.png"
    path.write_bytes(b"previous")

    def fail(*args):
        raise OSError("simulated failure")

    monkeypatch.setattr("porydraw.core.editor.os.replace", fail)
    with pytest.raises(OSError):
        doc.save(path)
    assert doc.path is None and doc.dirty and path.read_bytes() == b"previous"
    assert list(tmp_path.iterdir()) == [path]


def test_settings_invalid_and_duplicate_bindings(tmp_path):
    path = tmp_path / "settings.toml"
    settings = Settings(path)
    settings.keys["brush"] = "Ctrl+S"
    with pytest.raises(ValueError):
        settings.save()
    assert not path.exists()
    path.write_text("[display]\ntile_width = -2")
    loaded = Settings(path)
    assert loaded.error and loaded.tile_width == 16


def test_eight_bit_png_with_sixteen_colors_keeps_eight_bit_mode(tmp_path):
    image = Image.new("P", (2, 1))
    set_palette(image, [(i * 10, 20, 30, 255) for i in range(16)])
    path = tmp_path / "eight.png"
    image.save(path, bits=8)
    assert EditorDocument.open(path).bpp == 8


def test_exact_rgb_to_indexed_preserves_partial_alpha():
    doc = EditorDocument.new(2, 1, 24)
    doc.image.putpixel((1, 0), (30, 40, 50, 127))
    original = doc.image.tobytes()
    doc.convert(4)
    assert doc.image.convert("RGBA").tobytes() == original


@pytest.mark.parametrize(
    "text",
    ["display = []", "[display]\ndefault_bpp = 4.0", "[shortcuts]\nbrush = 23", "this is not toml"],
)
def test_malformed_config_falls_back_completely(tmp_path, text):
    path = tmp_path / "bad.toml"
    path.write_text(text)
    settings = Settings(path)
    assert settings.error and settings.default_bpp == 4 and settings.keys["brush"] == "B"
