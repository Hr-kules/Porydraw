# Upgrade from 0.3 to 0.4

The active editor now uses `EditorDocument` with Pillow-backed raster storage,
replacing the single-image indexed-only prototype. Public launch commands stay
the same. There are no extra system dependencies. Run `uv sync` after copying.

Copy into your existing repository after merging any changes of your own. The
following old files are no longer used and should be removed if they remain in
your checkout after extracting over the previous release:

- `src/porydraw/core/document.py`
- `src/porydraw/core/indexed_image.py`
- `src/porydraw/ui/canvas.py`
- `src/porydraw/io/png.py`
- `tests/test_image.py`
- `tests/test_png.py`

Their current equivalents are `core/editor.py`, `ui/editor_view.py`, and the
behavior tests in `tests/test_editor.py` and `tests/test_document_ui.py`.

Existing PNG and JASC-PAL files remain usable. Opening RGB/RGBA PNGs now uses
full color instead of rejecting them. Old source imports of `IndexedImage` or
`Document` need adaptation; there is no compatibility shim. The archive contains
no `.git` directory, credentials, or local environment.
