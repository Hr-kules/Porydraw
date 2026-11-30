"""Lossless indexed PNG input/output using Pillow; no implicit quantization."""

import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from PIL import Image

from porydraw.core.indexed_image import IndexedImage
from porydraw.core.palette import Palette


class PngError(ValueError):
    """Report an unsupported or invalid image without replacing the document."""


# A conservative prototype limit bounds Python object and rendering costs.
MAX_PIXELS = 33554432


def load_png(path: Path) -> IndexedImage:
    """Preserve indices, palette order, unused colors, and palette alpha.

    Truecolor and grayscale inputs are rejected rather than silently converted.
    PNG can encode up to 256 palette entries; partial and multiple alpha values
    are retained through the tRNS table.
    """
    with Image.open(path) as source:
        if source.format != "PNG" or source.mode != "P":
            raise PngError("Bitte eine palettierte PNG öffnen (Indexed Color / Modus P).")
        if source.width * source.height > MAX_PIXELS:
            raise PngError("Das Bild überschreitet das Limit von 1.048.576 Pixeln.")
        source.load()
        raw = source.getpalette("RGB")
        if not raw or len(raw) % 3 or len(raw) > 768:
            raise PngError("Die PNG enthält keine gültige RGB-Palette.")
        colors = [tuple(raw[i : i + 3]) for i in range(0, len(raw), 3)]
        alpha = [255] * len(colors)
        transparency = source.info.get("transparency")
        if isinstance(transparency, int):
            if not 0 <= transparency < len(colors):
                raise PngError("Ungültiger Transparenzindex.")
            alpha[transparency] = 0
        elif isinstance(transparency, bytes):
            if len(transparency) > len(colors):
                raise PngError("Ungültige Transparenzpalette.")
            alpha[: len(transparency)] = transparency
        result = IndexedImage(source.width, source.height, Palette(colors, alpha))
        pixels = source.tobytes()
        if any(index >= len(colors) for index in pixels):
            raise PngError("Ein Pixel verweist auf einen fehlenden Paletteneintrag.")
        for y in range(result.height):
            for x in range(result.width):
                result.set_pixel(x, y, pixels[y * result.width + x])
        return result


def save_png(image: IndexedImage, path: Path) -> None:
    """Atomically replace the destination only after encoding succeeds.

    Metadata unrelated to pixel data (text, color profiles, DPI) is not retained.
    The palette entry count is kept by passing its exact RGB table to Pillow.
    """
    if len(image.palette) > 256:
        raise PngError("Palettierte PNG unterstützt höchstens 256 Farben.")
    destination = Path(path)
    output = Image.new("P", (image.width, image.height))
    output.putpalette([c for i in range(len(image.palette)) for c in image.palette[i]])
    output.putdata([image.get_pixel(x, y) for y in range(image.height) for x in range(image.width)])
    alpha = bytes(image.palette.alpha(i) for i in range(len(image.palette)))
    options = {"transparency": alpha} if any(a != 255 for a in alpha) else {}
    temporary: Path | None = None
    try:
        with NamedTemporaryFile(dir=destination.parent, suffix=".png", delete=False) as handle:
            temporary = Path(handle.name)
            output.save(handle, format="PNG", **options)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        output.close()
