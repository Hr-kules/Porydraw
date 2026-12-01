# Architecture

## Document and color modes

`EditorDocument` owns one Pillow image, color depth (4, 8 or 24), optional PNG
path and independent history. Indexed storage is mode P, with RGB palette and
optional per-entry tRNS alpha. Truecolor storage is RGB or RGBA. Pixel color and
transparency are deliberately separate concepts: the UI's 24bpp mode permits
alpha as an extra channel rather than claiming that RGBA PNG is 24 stored bits.

New/open/convert are the only places choosing depth. Opening never quantizes.
Indexed PNG IHDR bit depth distinguishes 4bpp from 8bpp even if few colors are
present. One/two-bit indexed files use the four-bit editing capacity. Explicit
reductions ask for confirmation and are undoable. If RGBA colors fit, reduction
is exact; overflow uses Pillow median-cut RGB without dithering, reserving fully
transparent pixels. Partial alpha may become opaque in lossy reduction.

## History and dirty state

Each completed operation stores before/after image snapshots with depth and a
label. A brush gesture commits once on release. Line and rectangle previews do
not modify the document. Fill, cut, flips, palette changes, depth changes and
floating placement each commit once. No-op commits are ignored; new edits clear
Redo. Saved state is a SHA-256 fingerprint including mode, dimensions, depth,
pixel bytes, palette RGB and alpha. Undo back to that state clears the dirty flag.
File paths are not part of history and are updated only after successful save.

History costs are bounded to 64 MiB per document across Undo/Redo, except that the
latest operation is always retained. Snapshots favor straightforward correctness
over tile-delta complexity; large images or many windows still consume memory.
A future tiled delta history could improve that without changing UI actions.

## File and palette operations

PNG is read/written by `EditorDocument`. The indexed writer explicitly requests
four or eight bits. The full-color writer preserves RGB/RGBA storage. Saving
flushes a same-directory temporary file before atomically replacing the target.
This protects against ordinary encoding/write failures, not every power-loss
scenario. PNG auxiliary metadata is outside the file contract.

`io/pal.py` reads/writes JASC-PAL 0100, RGB only. `Palette` validates standalone
entries. Applying PAL validates depth capacity and highest used index before any
mutation, then retains existing alpha by index. New entries are opaque. Palette
export never changes PNG saved state. PAL is unavailable for 24bpp documents.

## Workspace and actions

`MainWindow` hosts a QTabWidget with Editor and Preferences. Editor contains a
QMdiArea. Each DocumentWindow owns an EditorView (scroll area plus RasterCanvas).
The palette panel follows the active document. Zoom, scroll, drawing color/index
and selection remain per document. The selected tool and display preferences are
shared. Central QActions back menus, toolbars and configured shortcuts.

Closing a single document delegates Save/Discard/Cancel to MainWindow. Closing
the application prompts all documents before closing any window. Save All stops
on failure/cancel; previously saved files remain saved. A filename already opened
in another window cannot become a second Save As target.

## Tools and selection transactions

RasterCanvas maps mouse coordinates through integer zoom. Bresenham interpolation
prevents brush gaps. Drawing and contiguous fill clip to a rectangular selection.
A cached QImage displays Pillow data, and rendering overlays are independent of
exported data. Pixelgrid is visible only at useful zoom; tilegrid uses independent
width/height. Viewport-aware grid loops avoid iterating over offscreen grid lines.
Ctrl+wheel anchors zoom to the cursor where scroll bounds permit.

Moving an existing selection starts a temporary transaction: its source is
cleared, its cropped block is rendered as a floating overlay, and the original
snapshot is retained. Enter commits one placement operation; Esc restores the
snapshot. Paste begins a floating transaction without clearing a source. Cut
clears and commits immediately. Transparent paste pixels are skipped; other alpha
values replace destination pixels exactly. Selection guides never affect pixels.

The internal image clipboard holds a Pillow image and its source palette. Equal
palettes retain exact pixel indices, including duplicate-color indices. Otherwise
RGBA colors map exactly to destination entries, adding missing colors only within
capacity. Failure occurs before mutation. Indexed targets never silently quantize
clipboard content; users can explicitly choose a larger depth or RGB.

## Preferences

Settings uses TOML via Python's standard-library tomllib. The preferences tab
edits a candidate, validates it, atomically writes it, and applies it to the live
workspace. Shortcuts use portable Qt text, are limited to one chord, reject
conflicts, and reserve Enter/Esc for selection control. Editor action shortcuts
are disabled while preferences is active. RGB text fields and Qt input controls
keep their normal text-editing shortcuts. Invalid startup files produce defaults
and a status message instead of partially applied values.

## Validation and future work

Tests exercise the actual raster document and editor actions rather than the
removed indexed-only prototype. They cover all depth roundtrips, saved-state
Undo/Redo, drawing gestures, fill boundaries, selection clipping/movement/cancel,
flips, indexed color mapping, PAL input validation, MDI isolation, Save All cancel,
shutdown cancel, config persistence and conflict rejection.

The six sprite-editor milestones are implemented. Future work remains layers,
animation, native project files, external image clipboard, tiling/delta history,
Porytiles project/export validation and tilemap editing. These are not claimed as
part of the current PNG sprite editor.


## Precision feedback and menu separation (0.4.1)

The raster model always uses integer image coordinates. RasterCanvas now also
stores an integer `hover_cell` and paints the cursor as a one-pixel image-cell
outline. The native in-canvas cursor is hidden; it is not warped or globally
slowed. Hover is updated on entry, movement, and tool activation; leaving removes
the overlay. Brush and shape previews ignore movement within one image cell.
Release still consumes the final coordinate, preventing a missed final pixel when
mouse-move events are coalesced. Interpolation retains continuous pixel strokes.

The selection crosshair is active before a press. It aligns to the hovered
pixel's top/left boundary, or the containing tile's top/left boundary when tile
snapping is enabled. Selection edges remain independent guides after drawing.
Overlays never touch the raster, saved signature, or history. During a floating
placement the cell cursor remains visible; the selection rectangle provides the
placement bounds rather than a second full-canvas hover crosshair.

Tilegrid rendering uses two cosmetic pen passes: a dark outline and a bright
opaque mint core. Core thickness is a validated 1–4 screen-pixel setting; unlike
tile spacing it does not scale with zoom. The pen radius is accounted for when
finding lines for partial repaints. Pixelgrid remains thinner and lower contrast.

The application menu is explicitly non-native and has its own background and
separator. File/edit commands share the same QAction objects as a grouped icon
bar with descriptive tooltips. Drawing tools retain visible text and checked
state. DocumentStyle overrides Qt's maximized MDI workspace hint, keeping document
window decoration out of the application's menu bar. Document windows remain
movable/resizable when restored; this does not change desktop window decoration.
