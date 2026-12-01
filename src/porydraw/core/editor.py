"""Raster document, bounded history, exact palette mapping and PNG persistence.

Pillow images are internal storage. Indexed modes retain pixel indices, palette
order and alpha. RGB mode uses RGBA storage when transparency is present; alpha
is independent of the advertised 24-bit RGB color depth.
"""

import os
from collections import deque
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile

from PIL import Image, ImageDraw

from porydraw.core.palette import Palette
from porydraw.io.pal import load_pal, save_pal

MAX_PIXELS = 1_048_576
HISTORY_BYTES = 64 * 1024 * 1024


def rgba_palette(image: Image.Image) -> list[tuple[int, int, int, int]]:
    raw = image.getpalette("RGB") or []
    colors = [tuple(raw[i : i + 3]) for i in range(0, len(raw), 3)]
    alpha = [255] * len(colors)
    transparency = image.info.get("transparency")
    if isinstance(transparency, int) and 0 <= transparency < len(alpha):
        alpha[transparency] = 0
    elif isinstance(transparency, bytes):
        alpha[: min(len(alpha), len(transparency))] = transparency[: len(alpha)]
    return [(*color, a) for color, a in zip(colors, alpha)]


def set_palette(image: Image.Image, colors: list[tuple[int, int, int, int]]) -> None:
    image.putpalette([channel for color in colors for channel in color[:3]])
    image.info.pop("transparency", None)
    if any(color[3] != 255 for color in colors):
        image.info["transparency"] = bytes(color[3] for color in colors)


def signature(image: Image.Image, bpp: int) -> bytes:
    digest = sha256(f"{image.size}:{bpp}:{image.mode}".encode())
    digest.update(image.tobytes())
    if image.mode == "P":
        digest.update(bytes(v for color in rgba_palette(image) for v in color))
    return digest.digest()


@dataclass
class Edit:
    label: str
    before: Image.Image
    before_bpp: int
    after: Image.Image
    after_bpp: int

    @property
    def cost(self) -> int:
        return len(self.before.tobytes()) + len(self.after.tobytes()) + 4096


class EditorDocument:
    """One independent image and history; saved signatures survive Undo/Redo.

    Undo history is limited to 64 MiB per document (at least the newest edit).
    Paths are updated only on successful saves and never participate in Undo.
    """

    def __init__(self, image: Image.Image, bpp: int, path: Path | None = None):
        if bpp not in (4, 8, 24):
            raise ValueError("Supported color depths: 4, 8, 24 bpp.")
        if image.width * image.height > MAX_PIXELS or min(image.size) < 1:
            raise ValueError("Maximal 1.048.576 Pixel pro Bild.")
        if (bpp == 24 and image.mode not in ("RGB", "RGBA")) or (
            bpp != 24 and (image.mode != "P" or len(rgba_palette(image)) > 2**bpp)
        ):
            raise ValueError("Image storage does not match its color depth.")
        self.image, self.bpp, self.path = image, bpp, path
        self.undo: deque[Edit] = deque()
        self.redo: list[Edit] = []
        self._history_cost = 0
        self._saved = signature(image, bpp) if path else None

    @classmethod
    def new(cls, width=32, height=32, bpp=4, transparent=True):
        if not 1 <= width * height <= MAX_PIXELS or min(width, height) < 1:
            raise ValueError("Maximal 1.048.576 Pixel pro Bild.")
        if bpp == 24:
            image = Image.new(
                "RGBA" if transparent else "RGB",
                (width, height),
                (0, 0, 0, 0) if transparent else (255, 255, 255),
            )
        else:
            base = Palette.default()
            colors = [(*base[i], 0 if transparent and i == 0 else 255) for i in range(16)]
            if bpp == 8:
                colors.extend((i, i, i, 255) for i in range(240))
            image = Image.new("P", (width, height), 0)
            set_palette(image, colors)
        return cls(image, bpp)

    @classmethod
    def open(cls, path: Path):
        with Image.open(path) as source:
            if source.format != "PNG":
                raise ValueError("Bitte eine PNG-Datei öffnen.")
            if source.width * source.height > MAX_PIXELS:
                raise ValueError("Maximal 1.048.576 Pixel pro Bild.")
            source.load()
            if source.mode == "P":
                image = source.copy()
                with Path(path).open("rb") as header:
                    depth = header.read(25)[24]
                bpp = 4 if depth <= 4 else 8
            else:
                image = source.convert(
                    "RGBA"
                    if source.mode in ("RGBA", "LA") or "transparency" in source.info
                    else "RGB"
                )
                bpp = 24
        return cls(image, bpp, Path(path))

    @property
    def name(self):
        return self.path.name if self.path else "Unbenannt"

    @property
    def dirty(self):
        return signature(self.image, self.bpp) != self._saved

    @property
    def colors(self):
        return rgba_palette(self.image) if self.bpp != 24 else []

    def begin(self):
        return self.image.copy(), self.bpp

    def commit(self, before, label):
        old, bpp = before
        if signature(old, bpp) == signature(self.image, self.bpp):
            return False
        edit = Edit(label, old, bpp, self.image.copy(), self.bpp)
        self.undo.append(edit)
        self.redo.clear()
        self._history_cost = sum(item.cost for item in self.undo)
        while self._history_cost > HISTORY_BYTES and len(self.undo) > 1:
            self._history_cost -= self.undo.popleft().cost
        return True

    def undo_edit(self):
        if self.undo:
            edit = self.undo.pop()
            self.redo.append(edit)
            self.image, self.bpp = edit.before.copy(), edit.before_bpp
            return True
        return False

    def redo_edit(self):
        if self.redo:
            edit = self.redo.pop()
            self.undo.append(edit)
            self.image, self.bpp = edit.after.copy(), edit.after_bpp
            return True
        return False

    def save(self, path: Path):
        destination = Path(path)
        temporary = None
        try:
            with NamedTemporaryFile(dir=destination.parent, suffix=".png", delete=False) as stream:
                temporary = Path(stream.name)
                options = {"bits": self.bpp} if self.bpp != 24 else {}
                self.image.save(stream, format="PNG", **options)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, destination)
        finally:
            if temporary:
                temporary.unlink(missing_ok=True)
        self.path = destination
        self._saved = signature(self.image, self.bpp)

    def convert(self, bpp):
        """Explicit RGB quantization; reserve a transparent entry when needed.

        If all RGBA colors fit, reduction is exact. Otherwise median-cut RGB
        quantization without dithering reserves a transparent entry as needed.
        This can reduce partial alpha; the UI confirms every depth reduction.
        """
        if bpp not in (4, 8, 24):
            raise ValueError("Invalid color depth.")
        if bpp == self.bpp:
            return
        before = self.begin()
        if bpp == 24:
            self.image = self.image.convert("RGBA")
        elif self.bpp != 24 and len(self.colors) <= 2**bpp:
            pass
        else:
            rgba = self.image.convert("RGBA")
            # Pillow quantization handles RGB; alpha-aware mapping below avoids
            # turning transparent pixels opaque when the source has alpha.
            limit = 2**bpp
            pixels = (
                list(rgba.get_flattened_data())
                if hasattr(rgba, "get_flattened_data")
                else list(rgba.getdata())
            )
            exact = list(dict.fromkeys(pixels))
            if len(exact) <= limit:
                result = Image.new("P", rgba.size)
                set_palette(result, exact)
                lookup = {color: index for index, color in enumerate(exact)}
                result.putdata([lookup[color] for color in pixels])
                self.image, self.bpp = result, bpp
                self.commit(before, "Farbmodus")
                return
            transparent = any(c[3] == 0 for c in pixels)
            opaque = Image.new("RGB", rgba.size)
            opaque.putdata([c[:3] for c in pixels])
            quantized = opaque.quantize(
                colors=limit - int(transparent),
                method=Image.Quantize.MEDIANCUT,
                dither=Image.Dither.NONE,
            )
            raw = quantized.getpalette("RGB")
            used = max(quantized.tobytes(), default=0) + 1
            colors = [(*raw[i * 3 : i * 3 + 3], 255) for i in range(used)]
            if transparent:
                colors = [(0, 0, 0, 0)] + colors
            result = Image.new("P", rgba.size)
            set_palette(result, colors)
            indices = quantized.tobytes()
            result.putdata(
                [
                    0 if transparent and c[3] == 0 else indices[i] + int(transparent)
                    for i, c in enumerate(pixels)
                ]
            )
            self.image = result
        self.bpp = bpp
        self.commit(before, "Farbmodus")

    def import_palette(self, path):
        if self.bpp == 24:
            raise ValueError("PAL laden benötigt 4bpp oder 8bpp. Zuerst den Farbmodus wechseln.")
        palette = load_pal(path)
        if len(palette) > 2**self.bpp:
            raise ValueError(f"Die Palette hat zu viele Einträge für {self.bpp}bpp.")
        if max(self.image.tobytes(), default=0) >= len(palette):
            raise ValueError("Die Palette enthält nicht alle im Bild verwendeten Indizes.")
        before = self.begin()
        old = self.colors
        set_palette(
            self.image,
            [(*palette[i], old[i][3] if i < len(old) else 255) for i in range(len(palette))],
        )
        self.commit(before, "Palette laden")

    def export_palette(self, path):
        if self.bpp == 24:
            raise ValueError("24bpp hat keine feste Palette. Zuerst auf 8bpp oder 4bpp umstellen.")
        save_pal(Palette([c[:3] for c in self.colors]), path)

    def prepare_paste(self, block: Image.Image):
        """Map clipboard colors exactly, adding entries only if capacity allows.

        Identical indexed palettes take the fast path so duplicate color indices
        survive copying inside the same palette. Never silently approximate RGB.
        """
        if self.bpp == 24:
            return block.convert("RGBA"), None
        colors = self.colors.copy()
        if block.mode == "P" and rgba_palette(block) == colors:
            return block.copy(), colors
        rgba = block.convert("RGBA")
        pixels = (
            rgba.get_flattened_data() if hasattr(rgba, "get_flattened_data") else rgba.getdata()
        )
        lookup = {c: i for i, c in enumerate(colors)}
        mapped = []
        for color in pixels:
            if color[3] == 0:
                # Transparent source pixels are skipped during placement.
                mapped.append(0)
                continue
            if color not in lookup:
                if len(colors) >= 2**self.bpp:
                    raise ValueError(
                        "Farben passen nicht exakt in die Zielpalette. "
                        "Zielbild auf 24bpp umstellen oder Palette anpassen."
                    )
                lookup[color] = len(colors)
                colors.append(color)
            mapped.append(lookup[color])
        result = Image.new("P", block.size)
        set_palette(result, colors)
        result.putdata(mapped)
        return result, colors

    def place(self, block, position):
        prepared, colors = self.prepare_paste(block)
        if colors is not None:
            set_palette(self.image, colors)
        alpha = block.convert("RGBA").getchannel("A")
        # Binary mask preserves partially transparent palette entries exactly.
        mask = alpha.point(lambda a: 255 if a else 0)
        if self.bpp == 24:
            if self.image.mode != "RGBA":
                self.image = self.image.convert("RGBA")
            self.image.paste(prepared, position, mask)
        else:
            self.image.paste(prepared, position, mask)


def line_points(a, b):
    """Inclusive integer Bresenham line, shared by brush and line preview."""
    x, y = a
    bx, by = b
    dx, dy = abs(bx - x), -abs(by - y)
    sx, sy = (1 if x < bx else -1), (1 if y < by else -1)
    error = dx + dy
    while True:
        yield x, y
        if (x, y) == (bx, by):
            break
        double = 2 * error
        if double >= dy:
            error += dy
            x += sx
        if double <= dx:
            error += dx
            y += sy


def flood_fill(image, point, color):
    """Contiguous four-neighbor fill using exact stored pixels, without recursion."""
    target = image.getpixel(point)
    if target == color:
        return
    ImageDraw.floodfill(image, point, color, thresh=0)
