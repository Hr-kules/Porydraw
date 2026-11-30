"""Qt-independent document lifecycle and saved-state tracking."""

from dataclasses import dataclass
from pathlib import Path

from porydraw.core.indexed_image import IndexedImage
from porydraw.core.palette import Palette


@dataclass
class Document:
    """Own an image, its optional file path, and its unsaved-change flag.

    A new blank document is dirty because it has never been saved. File paths
    and clean state are committed only after a successful read or write.
    """

    image: IndexedImage
    path: Path | None = None
    dirty: bool = True

    @classmethod
    def new(cls, width: int = 32, height: int = 32, transparent: bool = True) -> "Document":
        return cls(IndexedImage(width, height, Palette.default(transparent)))

    @property
    def name(self) -> str:
        return self.path.name if self.path else "Unbenannt"

    def mark_changed(self) -> None:
        self.dirty = True

    def mark_saved(self, path: Path) -> None:
        self.path = Path(path)
        self.dirty = False
