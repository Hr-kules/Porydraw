"""RGB palette with independent, per-entry alpha values."""

from collections.abc import Iterable

RGB = tuple[int, int, int]


class Palette:
    """Store indexed colors without a hardcoded palette size.

    Alpha belongs to each palette entry, not each pixel. Editing RGB never
    changes alpha. Hardware-specific color quantization is deliberately separate.
    """

    def __init__(self, colors: Iterable[RGB], alphas: Iterable[int] | None = None) -> None:
        self._colors = [self._validate(color) for color in colors]
        if not self._colors:
            raise ValueError("A palette needs at least one color.")
        self._alphas = list(alphas) if alphas is not None else [255] * len(self)
        if len(self._alphas) != len(self) or any(
            type(a) is not int or not 0 <= a <= 255 for a in self._alphas
        ):
            raise ValueError("Alpha values must match the palette and be integers from 0 to 255.")

    @staticmethod
    def _validate(color: RGB) -> RGB:
        if len(color) != 3 or any(type(c) is not int or not 0 <= c <= 255 for c in color):
            raise ValueError("RGB requires three integers from 0 to 255.")
        return tuple(color)

    def __len__(self) -> int:
        return len(self._colors)

    def __getitem__(self, index: int) -> RGB:
        return self._colors[index]

    def alpha(self, index: int) -> int:
        """Return the opacity of one palette entry (0 transparent, 255 opaque)."""
        return self._alphas[index]

    def set_color(self, index: int, color: RGB) -> None:
        """Replace RGB without changing pixel indices or opacity."""
        self._colors[index] = self._validate(color)

    @classmethod
    def default(cls, transparent: bool = False) -> "Palette":
        """Create 16 starter colors; optionally make index 0 transparent."""
        colors = [
            (26, 28, 44),
            (93, 39, 93),
            (177, 62, 83),
            (239, 125, 87),
            (255, 205, 117),
            (167, 240, 112),
            (56, 183, 100),
            (37, 113, 121),
            (41, 54, 111),
            (59, 93, 201),
            (65, 166, 246),
            (115, 239, 247),
            (244, 244, 244),
            (148, 176, 194),
            (86, 108, 134),
            (51, 60, 87),
        ]
        return cls(colors, [0 if transparent else 255] + [255] * 15)
