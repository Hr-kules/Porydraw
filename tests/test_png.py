"""Verify externally visible PNG behavior, including failure safety."""

import pytest
from PIL import Image

from porydraw.core.indexed_image import IndexedImage
from porydraw.core.palette import Palette
from porydraw.io.png import PngError, load_png, save_png


@pytest.mark.parametrize("size", [2, 16, 17, 256])
@pytest.mark.parametrize("transparent", [False, True])
def test_roundtrip_preserves_palette_indices_and_alpha(tmp_path, size, transparent):
    colors = [(i, (i * 7) % 256, (i * 13) % 256) for i in range(size)]
    colors[-1] = colors[0]  # Duplicate colors must not collapse to the same index.
    alpha = [255] * size
    if transparent:
        alpha[0], alpha[1] = 0, 127
    original = IndexedImage(3, 2, Palette(colors, alpha))
    original.set_pixel(0, 0, size - 1)
    original.set_pixel(2, 1, 1)
    path = tmp_path / "sprite.png"
    save_png(original, path)
    restored = load_png(path)
    assert (restored.width, restored.height) == (3, 2)
    assert len(restored.palette) == size
    assert [restored.palette[i] for i in range(size)] == colors
    assert [restored.palette.alpha(i) for i in range(size)] == alpha
    assert [restored.get_pixel(x, y) for y in range(2) for x in range(3)] == [
        original.get_pixel(x, y) for y in range(2) for x in range(3)
    ]


def test_external_four_bit_png_with_single_transparent_index(tmp_path):
    path = tmp_path / "external.png"
    source = Image.new("P", (2, 1))
    palette = Palette.default()
    source.putpalette([channel for i in range(len(palette)) for channel in palette[i]])
    source.putdata([0, 15])
    source.save(path, bits=4, transparency=15)
    loaded = load_png(path)
    assert len(loaded.palette) == 16
    assert loaded.get_pixel(1, 0) == 15
    assert loaded.palette.alpha(15) == 0
    assert loaded.palette.alpha(0) == 255


@pytest.mark.parametrize("mode", ["RGB", "RGBA", "L"])
def test_truecolor_or_grayscale_is_not_silently_quantized(tmp_path, mode):
    path = tmp_path / "unsupported.png"
    Image.new(mode, (1, 1)).save(path)
    with pytest.raises(PngError):
        load_png(path)


def test_failed_replace_preserves_existing_file_and_cleans_temporary(tmp_path, monkeypatch):
    target = tmp_path / "existing.png"
    target.write_bytes(b"original contents")

    def fail(*args):
        raise OSError("simulated replacement failure")

    monkeypatch.setattr("porydraw.io.png.os.replace", fail)
    with pytest.raises(OSError):
        save_png(IndexedImage(1, 1, Palette.default()), target)
    assert target.read_bytes() == b"original contents"
    assert list(tmp_path.iterdir()) == [target]


def test_large_palette_is_rejected_before_writing(tmp_path):
    target = tmp_path / "not-created.png"
    with pytest.raises(PngError):
        save_png(IndexedImage(1, 1, Palette([(0, 0, 0)] * 257)), target)
    assert not target.exists()
