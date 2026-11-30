"""Palette-file and application semantics, including unchanged pixel indices."""

import pytest

from porydraw.core.editor import EditorDocument, set_palette
from porydraw.core.palette import Palette
from porydraw.io.pal import PalError, load_pal, save_pal


@pytest.mark.parametrize("count", [1, 16, 256])
def test_rgb_roundtrip_preserves_order_duplicates_and_unused_colors(tmp_path, count):
    palette = Palette([(i % 256, 42, 99) for i in range(count)])
    palette.set_color(count - 1, palette[0])
    path = tmp_path / "colors.pal"
    save_pal(palette, path)
    assert path.read_bytes().startswith(b"JASC-PAL\r\n0100\r\n")
    loaded = load_pal(path)
    assert len(loaded) == count
    assert [loaded[i] for i in range(count)] == [palette[i] for i in range(count)]


def test_accepts_bom_crlf_and_whitespace(tmp_path):
    path = tmp_path / "colors.pal"
    path.write_bytes(b"\xef\xbb\xbfJASC-PAL\r\n0100\r\n2\r\n 1 2 3 \r\n4\t5\t6\r\n")
    palette = load_pal(path)
    assert palette[0] == (1, 2, 3) and palette[1] == (4, 5, 6)


@pytest.mark.parametrize(
    "payload",
    [
        b"RIFF\x00\x01",
        b"JASC-PAL\n0200\n1\n0 0 0",
        b"JASC-PAL\n0100\n0",
        b"JASC-PAL\n0100\n257",
        b"JASC-PAL\n0100\n2\n0 0 0",
        b"JASC-PAL\n0100\n1\n0 0 0\n1 2 3",
        b"JASC-PAL\n0100\n1\n256 0 0",
        b"JASC-PAL\n0100\n1\n-1 0 0",
        b"JASC-PAL\n0100\n1\n0 0",
        b"JASC-PAL\n0100\n1\na b c",
        b"\xff\xfe",
        b"x" * 65537,
    ],
)
def test_rejects_invalid_or_unsupported_pal(tmp_path, payload):
    path = tmp_path / "bad.pal"
    path.write_bytes(payload)
    with pytest.raises(PalError):
        load_pal(path)


def test_apply_recolors_by_index_preserving_alpha_and_pixels(tmp_path):
    doc = EditorDocument.new(2, 1)
    set_palette(doc.image, [(1, 2, 3, 0), (4, 5, 6, 127)])
    doc.image.putpixel((1, 0), 1)
    path = tmp_path / "new.pal"
    save_pal(Palette([(10, 20, 30), (40, 50, 60), (70, 80, 90)]), path)
    doc.import_palette(path)
    assert list(doc.image.tobytes()) == [0, 1]
    assert doc.colors == [(10, 20, 30, 0), (40, 50, 60, 127), (70, 80, 90, 255)]


def test_too_small_palette_does_not_mutate_image(tmp_path):
    doc = EditorDocument.new(1, 1)
    doc.image.putpixel((0, 0), 15)
    original = doc.colors
    path = tmp_path / "small.pal"
    save_pal(Palette([(1, 2, 3)]), path)
    with pytest.raises(ValueError):
        doc.import_palette(path)
    assert doc.colors == original and doc.image.getpixel((0, 0)) == 15


def test_unused_trailing_colors_can_be_removed(tmp_path):
    doc = EditorDocument.new(1, 1)
    path = tmp_path / "small.pal"
    save_pal(Palette([(1, 2, 3)]), path)
    doc.import_palette(path)
    assert len(doc.colors) == 1 and doc.image.getpixel((0, 0)) == 0
    history_length = len(doc.undo)
    doc.import_palette(path)
    assert len(doc.undo) == history_length


def test_alpha_is_not_exported_or_modified(tmp_path):
    palette = Palette([(1, 2, 3), (4, 5, 6)], [0, 127])
    path = tmp_path / "colors.pal"
    save_pal(palette, path)
    loaded = load_pal(path)
    assert [loaded.alpha(i) for i in range(2)] == [255, 255]
    assert [palette.alpha(i) for i in range(2)] == [0, 127]


def test_failed_replace_preserves_existing_palette_file(tmp_path, monkeypatch):
    path = tmp_path / "colors.pal"
    path.write_bytes(b"original")

    def fail(*args):
        raise OSError("simulated replacement failure")

    monkeypatch.setattr("porydraw.io.pal.os.replace", fail)
    with pytest.raises(OSError):
        save_pal(Palette.default(), path)
    assert path.read_bytes() == b"original"
    assert list(tmp_path.iterdir()) == [path]
