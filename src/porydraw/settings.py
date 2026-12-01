"""Human-editable TOML preferences with validated keyboard bindings."""

import os
import tomllib
from pathlib import Path

DEFAULT_KEYS = {
    "new": "Ctrl+N",
    "open": "Ctrl+O",
    "save": "Ctrl+S",
    "save_as": "Ctrl+Shift+S",
    "save_all": "Ctrl+Alt+S",
    "undo": "Ctrl+Z",
    "redo": "Ctrl+Shift+Z",
    "cut": "Ctrl+X",
    "copy": "Ctrl+C",
    "paste": "Ctrl+V",
    "select_all": "Ctrl+A",
    "deselect": "Ctrl+D",
    "flip_h": "H",
    "flip_v": "V",
    "brush": "B",
    "line": "L",
    "fill": "F",
    "select": "M",
    "rect": "R",
    "filled_rect": "Shift+R",
    "picker": "I",
    "eraser": "E",
    "pixel_grid": "G",
    "tile_grid": "Shift+G",
    "load_pal": "Ctrl+Alt+O",
    "export_pal": "Ctrl+Alt+E",
    "close": "Ctrl+W",
}


class Settings:
    """Store display defaults and shortcuts under XDG_CONFIG_HOME.

    Invalid files fall back to defaults and provide an error for the UI. Applying
    settings validates duplicate shortcuts before writing. Enter/Esc are reserved
    for floating selections. Existing documents receive grid changes immediately.
    """

    def __init__(self, path=None):
        self.path = (
            Path(path)
            if path
            else Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
            / "porydraw/settings.toml"
        )
        self.keys = DEFAULT_KEYS.copy()
        self.pixel_grid, self.tile_grid, self.snap = True, True, False
        self.tile_width, self.tile_height, self.default_bpp = 16, 16, 4
        self.tile_line_width = 2
        self.error = ""
        if self.path.exists():
            try:
                self._load(tomllib.loads(self.path.read_text()))
            except (OSError, ValueError, TypeError) as error:
                self.keys = DEFAULT_KEYS.copy()
                self.pixel_grid, self.tile_grid, self.snap = True, True, False
                self.tile_width, self.tile_height, self.default_bpp = 16, 16, 4
                self.tile_line_width = 2
                self.error = str(error)

    def _load(self, data):
        from PySide6.QtGui import QKeySequence

        if not isinstance(data, dict):
            raise ValueError("Invalid configuration root.")
        keys = data.get("shortcuts", {})
        if not isinstance(keys, dict):
            raise ValueError("Invalid shortcuts table.")
        for name in self.keys:
            if name in keys:
                if not isinstance(keys[name], str):
                    raise ValueError("Shortcuts must be strings.")
                self.keys[name] = keys[name]
        normalized = []
        for value in self.keys.values():
            sequence = QKeySequence.fromString(value, QKeySequence.SequenceFormat.PortableText)
            if value and (
                sequence.isEmpty() or sequence.count() > 1 or sequence[0].key() == 0x1FFFFFF
            ):
                raise ValueError(f"Invalid shortcut: {value}")
            key = sequence.toString(QKeySequence.SequenceFormat.PortableText)
            if key in ("Return", "Enter", "Esc"):
                raise ValueError("Enter/Esc are reserved for selections.")
            if key:
                normalized.append(key)
        if len(normalized) != len(set(normalized)):
            raise ValueError("Ein Tastenkürzel ist mehrfach belegt.")
        display = data.get("display", {})
        if not isinstance(display, dict):
            raise ValueError("Invalid display table.")
        for name in ("pixel_grid", "tile_grid", "snap"):
            value = display.get(name, getattr(self, name))
            if type(value) is not bool:
                raise ValueError(f"Invalid boolean: {name}")
            setattr(self, name, value)
        for name in ("tile_width", "tile_height"):
            value = display.get(name, getattr(self, name))
            if type(value) is not int or not 1 <= value <= 256:
                raise ValueError("Tile grid must be between 1 and 256 pixels.")
            setattr(self, name, value)
        line_width = display.get("tile_line_width", self.tile_line_width)
        if type(line_width) is not int or not 1 <= line_width <= 4:
            raise ValueError("Tile line width must be between 1 and 4 screen pixels.")
        self.tile_line_width = line_width
        bpp = display.get("default_bpp", 4)
        if type(bpp) is not int or bpp not in (4, 8, 24):
            raise ValueError("Invalid default color depth.")
        self.default_bpp = bpp

    def save(self):
        import json
        from tempfile import NamedTemporaryFile

        self._load(
            {
                "shortcuts": self.keys,
                "display": {
                    name: getattr(self, name)
                    for name in (
                        "pixel_grid",
                        "tile_grid",
                        "snap",
                        "tile_width",
                        "tile_height",
                        "tile_line_width",
                        "default_bpp",
                    )
                },
            }
        )
        lines = ["[display]"]
        for name in (
            "pixel_grid",
            "tile_grid",
            "snap",
            "tile_width",
            "tile_height",
            "tile_line_width",
            "default_bpp",
        ):
            lines.append(f"{name} = {str(getattr(self, name)).lower()}")
        lines += ["", "[shortcuts]"]
        lines.extend(f"{name} = {json.dumps(value)}" for name, value in self.keys.items())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with NamedTemporaryFile(mode="w", dir=self.path.parent, delete=False) as stream:
                temporary = Path(stream.name)
                stream.write("\n".join(lines) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
        finally:
            if temporary:
                temporary.unlink(missing_ok=True)
