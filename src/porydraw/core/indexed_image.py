"""Image data stored as palette indices instead of embedded RGB values."""

from porydraw.core.palette import Palette


class IndexedImage:
    """Store one image in row-major order: offset = y * width + x.

    Python lists also support palettes larger than 256 entries. Individual
    file formats may impose stricter limits when exporting.
    """

    def __init__(self, width: int, height: int, palette: Palette, fill: int = 0) -> None:
        if type(width) is not int or type(height) is not int or width <= 0 or height <= 0:
            raise ValueError("Image dimensions must be positive integers.")
        self._width, self._height = width, height
        self.palette = palette
        self._validate_index(fill)
        self._pixels = [fill] * (width * height)

    @property
    def width(self) -> int:
        return self._width

    @property
    def height(self) -> int:
        return self._height

    def _offset(self, x: int, y: int) -> int:
        if (
            type(x) is not int
            or type(y) is not int
            or not (0 <= x < self.width and 0 <= y < self.height)
        ):
            raise IndexError("Pixel lies outside the image.")
        return y * self.width + x

    def _validate_index(self, index: int) -> None:
        if type(index) is not int or not 0 <= index < len(self.palette):
            raise ValueError("Invalid palette index.")

    def get_pixel(self, x: int, y: int) -> int:
        return self._pixels[self._offset(x, y)]

    def set_pixel(self, x: int, y: int, index: int) -> None:
        self._validate_index(index)
        self._pixels[self._offset(x, y)] = index

    def replace_palette_rgb(self, palette: Palette) -> bool:
        """Apply RGB by index without remapping pixels or changing retained alpha.

        Reject a palette that cannot address every used pixel before mutating
        anything. Unused trailing entries may be removed; new entries are opaque.
        Return whether the palette contents actually changed.
        """
        if max(self._pixels) >= len(palette):
            raise ValueError(
                f"Palette benötigt mindestens {max(self._pixels) + 1} Einträge, "
                f"enthält aber nur {len(palette)}. Pixelindizes bleiben unverändert."
            )
        replacement = Palette(
            [palette[i] for i in range(len(palette))],
            [self.palette.alpha(i) if i < len(self.palette) else 255 for i in range(len(palette))],
        )
        changed = len(replacement) != len(self.palette) or any(
            replacement[i] != self.palette[i] for i in range(len(replacement))
        )
        if changed:
            self.palette = replacement
        return changed
