"""Behavior tests for the Qt-independent image model."""

import pytest

from porydraw.core.indexed_image import IndexedImage
from porydraw.core.palette import Palette


def test_palette_edit_recolors_pixels_without_changing_indices():
    palette = Palette([(0, 0, 0), (255, 255, 255)])
    image = IndexedImage(2, 2, palette)
    image.set_pixel(1, 0, 1)
    palette.set_color(1, (12, 34, 56))
    assert image.get_pixel(1, 0) == 1
    assert palette[image.get_pixel(1, 0)] == (12, 34, 56)
    assert image.get_pixel(0, 1) == 0


@pytest.mark.parametrize("x,y", [(-1, 0), (0, -1), (2, 0), (0, 2)])
def test_coordinates_cannot_wrap_to_another_row(x, y):
    image = IndexedImage(2, 2, Palette.default())
    with pytest.raises(IndexError):
        image.set_pixel(x, y, 1)


@pytest.mark.parametrize("index", [-1, 16, True])
def test_invalid_palette_index_is_rejected(index):
    image = IndexedImage(2, 2, Palette.default())
    with pytest.raises(ValueError):
        image.set_pixel(0, 0, index)


def test_palette_size_is_not_hardcoded():
    palette = Palette([(0, 0, 0)] * 300)
    image = IndexedImage(1, 1, palette, fill=299)
    assert image.get_pixel(0, 0) == 299


@pytest.mark.parametrize("color", [(256, 0, 0), (-1, 0, 0), (1, 2), (1.5, 0, 0)])
def test_invalid_rgb_is_rejected(color):
    with pytest.raises(ValueError):
        Palette([color])


@pytest.mark.parametrize("width,height", [(0, 1), (1, -1), (1.5, 1)])
def test_invalid_dimensions_are_rejected(width, height):
    with pytest.raises(ValueError):
        IndexedImage(width, height, Palette.default())
