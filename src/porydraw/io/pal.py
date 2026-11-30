"""Read and write text-based JASC-PAL 0100 palettes without color conversion."""

import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from porydraw.core.palette import Palette


class PalError(ValueError):
    """Indicate an unsupported or malformed palette file."""


def load_pal(path: Path) -> Palette:
    """Read 1–256 RGB entries, preserving order and duplicate colors.

    JASC-PAL has no alpha channel. Returned entries are opaque; applying RGB to
    an image is a separate operation that preserves existing alpha by index.
    Accept UTF-8 BOM and either LF or CRLF, but reject other PAL dialects.
    """
    with Path(path).open("rb") as stream:
        data = stream.read(65_537)
    if len(data) > 65_536:
        raise PalError("Die PAL-Datei ist zu groß (maximal 64 KiB).")
    try:
        lines = data.decode("utf-8-sig").strip().splitlines()
    except UnicodeDecodeError as error:
        raise PalError("Unterstützt wird JASC-PAL als Text, keine binäre PAL-Datei.") from error
    if len(lines) < 3 or lines[0].strip() != "JASC-PAL" or lines[1].strip() != "0100":
        raise PalError("Erwartet wird JASC-PAL mit Version 0100.")
    try:
        count = int(lines[2])
    except ValueError as error:
        raise PalError("Ungültige Farbanzahl in der PAL-Datei.") from error
    if not 1 <= count <= 256 or len(lines) != count + 3:
        raise PalError(
            "Die PAL-Datei muss 1 bis 256 Farben und genau so viele RGB-Zeilen enthalten."
        )
    colors = []
    for number, line in enumerate(lines[3:], start=4):
        try:
            color = tuple(int(component) for component in line.split())
        except ValueError as error:
            raise PalError(
                f"Zeile {number}: RGB benötigt drei Ganzzahlen von 0 bis 255."
            ) from error
        if len(color) != 3 or any(not 0 <= value <= 255 for value in color):
            raise PalError(f"Zeile {number}: RGB benötigt drei Ganzzahlen von 0 bis 255.")
        colors.append(color)
    return Palette(colors)


def save_pal(palette: Palette, path: Path) -> None:
    """Export RGB only, including unused entries, using CRLF for compatibility.

    Alpha cannot be represented by JASC-PAL. This function never changes the
    source palette or image. Replace the target only after writing succeeds.
    """
    if len(palette) > 256:
        raise PalError("JASC-PAL unterstützt höchstens 256 Farben.")
    lines = ["JASC-PAL", "0100", str(len(palette))]
    lines.extend(" ".join(str(channel) for channel in palette[i]) for i in range(len(palette)))
    payload = ("\r\n".join(lines) + "\r\n").encode("ascii")
    destination = Path(path)
    temporary: Path | None = None
    try:
        with NamedTemporaryFile(dir=destination.parent, suffix=".pal", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
