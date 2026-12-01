# Porydraw 0.4.1 — pixel feedback and UI clarity

## Changes

| Area | Behavior |
| --- | --- |
| Tilegrid | Bright mint lines with a dark contrast outline, default core width 2 screen pixels |
| Preferences | New tilegrid line-width control (1–4); stored as `display.tile_line_width` |
| Tool cursor | Pixel-aligned cell outline replacing the freely moving cross cursor on the canvas |
| Selection | Automatic full-canvas crosshair before clicking, aligned to pixels or optional tile boundaries |
| Mouse gestures | Subpixel motion does not redraw/write the same pixel repeatedly; release uses the final pixel |
| Main menu | Distinct menu surface, with Alt accelerators |
| Toolbar | Grouped file/edit icons with tooltips, labelled mode/zoom, separate text tool/raster row |
| MDI | Maximized document controls stay on the document frame instead of merging into the menu |

## What pixel snapping means

Image pixel `(x, y)` occupies the zoomed cell starting at `(x * zoom, y * zoom)`.
The cell outline and brush target advance together at that boundary. Selection
crosshairs mark the top/left boundary; the existing inclusive last pixel means a
selection from `(2, 3)` through `(5, 7)` is 4 by 5 pixels. The cursor is an overlay;
it never adds a color to a PNG. Desktop mouse speed and acceleration are untouched.

Tile snapping is an additional, separate option. With it enabled, the selection
starts at the containing tile boundary and includes complete tiles, clipped at
the image edges. It does not force the brush onto 16-pixel steps.

## Update

Merge these files into your existing repository. No additional dependencies or
new removed modules are introduced by 0.4.1. Run `uv sync`, then `uv run porydraw`.
For a copy installed with `uv tool install`, reinstall from the repository:

```bash
uv tool install --force --reinstall --python 3.13 .
```

Existing settings without `tile_line_width` continue to work and default to 2.
The new control is saved when preferences are applied. Documentation and code
comments remain English; UI labels remain German.
