# Porydraw 0.4.1

A desktop sprite editor with a palette-aware, multi-document workspace. Built
with Python, PySide6 and Pillow. Documentation, comments, and docstrings are
English; the UI is German.

## Run on Arch / EndeavourOS

```bash
sudo pacman -Syu --needed git python uv
cd /path/to/Porydraw
uv sync
uv run porydraw
```

Alternative launchers: `uv run python -m porydraw` and `uv run python main.py`.
The first sync downloads Python 3.13 and dependencies into `.venv`. PySide6 ships
Qt. No new system packages are needed when upgrading from the earlier starter.
Commit `pyproject.toml`, `uv.lock`, and `.python-version`; do not commit `.venv`.

Copy the **contents** of this archive's `porydraw` folder into your repository
root, merging your own changes first. See [migration notes](docs/migration.md)
for source files removed since 0.3. No remote is configured and nothing is pushed.

## Precision update (0.4.1)

- Stronger tilegrid: a bright mint core with a dark contrast outline. Set the core
  width from 1–4 screen pixels in **Einstellungen**; default is 2. Existing config
  files gain this default automatically.
- The in-canvas cursor is a one-image-pixel outline. It advances only when an image
  pixel boundary is crossed. Free desktop mouse movement is not slowed or warped.
- Selecting the rectangle tool immediately enables full-canvas, high-contrast
  crosshair guides at the hovered pixel boundary, before any click. They follow
  mouse entry, hotkey/tool activation, and optional tile snapping automatically.
- Menus are visually separated from the grouped icon toolbar and text tool row.
  Maximized MDI documents retain their own window controls, outside the menu bar.

See [release notes](docs/changes-0.4.1.md). After copying an update, use `uv run
porydraw` for the working tree. To update a separately installed copy, run this
from your repository root:

```bash
uv tool install --force --reinstall --python 3.13 .
```

## Color modes

| Mode | Storage / capacity | Use |
| --- | --- | --- |
| 24bpp | Full RGB, no palette cap | Full-color artwork and Porytiles input assets |
| 8bpp | Indexed, up to 256 entries | Larger indexed palettes |
| 4bpp | Indexed, up to 16 entries | Small sprite palettes |

Choose the mode in **New**, change it in the toolbar, or set the default for new
images in **Einstellungen**. Opening an RGB PNG never quantizes it. PNG indexed
bit depths 1/2/4 become 4bpp; 8-bit indexed PNG stays 8bpp, even with few colors.

Transparency is independent of RGB depth. A transparent full-color image uses
RGBA internally and is saved as RGBA PNG (32 stored bits including alpha), while
an opaque full-color image can use RGB PNG (24 stored bits). “24bpp” in the UI
means unrestricted RGB color, with optional alpha; it does not discard alpha.

Reducing depth asks for confirmation and is undoable. When used RGBA colors fit,
conversion is exact. Otherwise RGB is quantized without dithering, with an entry
reserved for fully transparent pixels. In this lossy case partial alpha becomes
opaque. Increasing indexed depth preserves current colors and indices. Saving
indexed PNG explicitly uses 4 or 8 bits; palette tables may be padded to the
format's selected capacity. Source indices and existing entry order are retained.

## Workspace and files

- Open multiple PNGs at once; each has its own movable, resizable subwindow,
  scroll position, zoom, active color and Undo/Redo history.
- Use **Ansicht → Fenster nebeneinander** or **Fenster überlappend** to arrange them.
- **Ctrl+wheel** zooms around the cursor, 1x–64x; plain wheel scrolls.
- New, Open, Save, Save As, Save All, and Close are available through central actions.
- Unsaved documents show `*`. Closing asks Save / Discard / Cancel.
- Cancelling application shutdown leaves all windows open. Files already saved
  during the prompt sequence remain saved. Save All stops on cancel or error;
  it does not roll back files already written.
- PNG writes use a same-directory temporary file plus atomic replacement.

## Tools

| Tool | Default key | Interaction |
| --- | --- | --- |
| Brush | B | Left-drag a one-pixel stroke; gaps between mouse events are filled |
| Line | L | Drag for preview; release to commit |
| Bucket fill | F | Contiguous four-neighbor fill, exact stored-color/index match |
| Rectangle | R | Drag an outline |
| Filled rectangle | Shift+R | Drag a filled shape |
| Rectangular selection | M | Drag; then drag inside it to move its contents |
| Eyedropper | I | Pick a color or exact palette index |
| Eraser | E | Clear to transparency; indexed fallback is index 0 |

Right mouse draws with the same clear/background value. Drawing and fill respect
an existing selection. A complete stroke/shape/fill is one undo operation. There
is no smoothing or antialiasing.

## Selection workflow

1. Select a rectangle, or use Ctrl+A.
2. Ctrl+C copies; Ctrl+X cuts into Porydraw's internal image clipboard.
3. Ctrl+V creates a floating selection. Drag it or nudge it with arrow keys.
4. H / V flips the floating selection horizontally / vertically.
5. Enter confirms placement; Esc cancels it, restoring the source of a move.

With an ordinary selection, H / V flips only that rectangle. With no selection,
it flips the whole image. Explicit **Bild** menu actions always flip the whole
image. Delete clears a selected rectangle without replacing the clipboard.
Ctrl+D clears the selection, first committing a floating placement.

Floating placements can extend beyond the image and are clipped on confirmation.
A wholly out-of-bounds placement must be moved back or cancelled. Save commits
an outstanding floating placement; closing still offers Discard/Cancel.
Transparent source pixels are skipped during paste; nonzero alpha is copied
exactly rather than blended. Move/cut operations are undoable.

Copy/paste between indexed documents retains indices when palettes match. For
different palettes, RGBA colors are matched exactly and missing colors are added
if space is available. Otherwise paste is rejected without changing the target;
convert the target to 24bpp or adjust its palette. There is no silent nearest-color
mapping. The image clipboard currently works inside Porydraw, across all its
windows; external image-clipboard interoperability is not implemented. RGB text
copy uses the system clipboard.

## Palette and RGB controls

The right panel follows the active document. Indexed mode shows palette indices;
24bpp shows starter swatches plus a free drawing color. The color dialog supports
RGB and alpha. The text field accepts `255, 120, 64` or `#ff7840` (Enter applies,
retaining alpha), and **RGB kopieren** copies RGB text to the system clipboard.
Changing indexed colors recolors corresponding pixels and is undoable. Changing
the 24bpp drawing color affects only subsequent drawing.

Add palette entries while capacity remains. A new 4bpp document starts with 16
entries; 8bpp starts with 256. Imported or converted palettes may contain fewer
entries. The full-color drawing color is not limited to those swatches.

**Palette laden** imports JASC-PAL 0100 RGB by index, retaining existing alpha.
The palette must fit the document's capacity and cover every used index.
**Palette exportieren** writes all current RGB entries, including unused and
duplicate colors; JASC-PAL cannot represent alpha. Export does not save the PNG
or clear its unsaved flag. PAL operations are disabled in full-color mode because
there is no fixed palette. Binary RIFF/GBA PAL and GPL are not supported.

## Grids and preferences

The separate **Einstellungen** tab contains:

- Pixelgrid, tilegrid, and optional selection snapping.
- Independent tile width and height, 1–256 pixels (use 8x8 or 16x16 as needed).
- Tilegrid core line width, 1–4 screen pixels, with an additional dark outline.
- Default new-image color depth.
- Editable single-chord shortcuts, with duplicate-binding rejection and a reset
  button. Empty bindings disable that action's shortcut. Enter/Esc are reserved
  for floating selection confirmation/cancellation.

Click **Einstellungen übernehmen und speichern** to validate and persist changes.
Config is readable TOML at `$XDG_CONFIG_HOME/porydraw/settings.toml`, or
`~/.config/porydraw/settings.toml`. Edit it while Porydraw is closed; it is loaded
on startup. A complete default example is included as
[`docs/settings.example.toml`](docs/settings.example.toml). Invalid configuration falls back to defaults with a status message.
Grid changes apply to all current documents. Toolbar grid toggles are temporary
until applied in preferences. Raster overlays are never exported. Selection
edges extend across the canvas as alignment guides and show the pixel size. Before drawing a selection, the crosshair is already
visible at the hovered pixel boundary. Pixel snapping is always active for tools;
optional tile snapping only coarsens selection alignment.

Common shortcuts: Ctrl+Z Undo, Ctrl+Shift+Z Redo, Ctrl+N New, Ctrl+O Open,
Ctrl+S Save, Ctrl+Shift+S Save As, Ctrl+Alt+S Save All, Ctrl+W Close,
Ctrl+Alt+O Load PAL, Ctrl+Alt+E Export PAL, G pixelgrid, Shift+G tilegrid.

## Project layout and tests

| Path | Responsibility |
| --- | --- |
| `core/editor.py` | Raster document, modes, PNG persistence, bounded history, exact paste mapping |
| `core/palette.py` | Standalone validated RGB/alpha palette used by PAL codec |
| `io/pal.py` | Strict text JASC-PAL codec and atomic export |
| `settings.py` | TOML preferences and shortcut validation |
| `ui/editor_view.py` | Canvas, tools, selections, preview, scroll and zoom |
| `ui/main_window.py` | MDI windows, file lifecycle, actions and active palette |
| `ui/icons.py` | Code-native toolbar icons |
| `ui/preferences.py` | Preferences tab |
| `tests/` | Model, format, settings and offscreen UI behavior regressions |

Paths in this table are relative to `src/porydraw`, except `tests`.

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

## Scope and limits

This release implements the six sprite-editor milestones together. It is still
a development version: use copies of valuable artwork while testing it. Images
are limited to 1,048,576 pixels, and snapshot history has a 64 MiB budget per
document (at least the latest operation is retained). History is not persisted.
PNG text, ICC, DPI and other metadata are not retained. Native desktop dialog and
window-manager behavior should be checked on your own system; automated UI tests
run offscreen. There is no animation, layer system, tilemap editor, Porytiles
compiler integration, or automatic GBA palette assignment yet. Full-color PNG
editing prepares assets; it does not validate Porytiles build constraints.
