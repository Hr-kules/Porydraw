"""Preferences tab: validated display options and editable shortcut table."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QKeySequenceEdit,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from porydraw.settings import DEFAULT_KEYS, Settings


class Preferences(QWidget):
    applied = Signal()

    def __init__(self, settings, labels):
        super().__init__()
        self.settings = settings
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.pixel, self.tile, self.snap = QCheckBox(), QCheckBox(), QCheckBox()
        self.width, self.height = QSpinBox(), QSpinBox()
        for field in (self.width, self.height):
            field.setRange(1, 256)
        self.line_width = QSpinBox()
        self.line_width.setRange(1, 4)
        self.line_width.setSuffix(" px")
        self.bpp = QComboBox()
        for depth in (4, 8, 24):
            self.bpp.addItem(f"{depth} bpp", depth)
        form.addRow("Pixelgrid", self.pixel)
        form.addRow("Tilegrid", self.tile)
        form.addRow("Auswahl am Tilegrid einrasten", self.snap)
        form.addRow("Tilebreite (8 / 16 / frei)", self.width)
        form.addRow("Tilehöhe (8 / 16 / frei)", self.height)
        form.addRow("Tilegrid-Linienstärke (mit Kontrastkontur)", self.line_width)
        hint = QLabel(
            "Werkzeuge rasten immer auf einzelne Bildpixel ein. "
            "Das Auswahl-Fadenkreuz erscheint automatisch; "
            "Tile-Einrasten richtet die Auswahl zusätzlich am gröberen Raster aus."
        )
        hint.setWordWrap(True)
        form.addRow(hint)
        form.addRow("Farbmodus für neue Bilder", self.bpp)
        layout.addLayout(form)
        self.table = QTableWidget(len(DEFAULT_KEYS), 2)
        self.table.setHorizontalHeaderLabels(["Aktion", "Tastenkürzel"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 280)
        self.edits = {}
        for row, key in enumerate(DEFAULT_KEYS):
            item = QTableWidgetItem(labels.get(key, key))
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 0, item)
            edit = QKeySequenceEdit()
            edit.setMaximumSequenceLength(1)
            self.table.setCellWidget(row, 1, edit)
            self.edits[key] = edit
        layout.addWidget(self.table)
        note = QLabel(
            f"Konfiguration: {settings.path}\nEnter / Esc: Ausschnitt bestätigen / abbrechen. "
            "Ein leeres Kürzel deaktiviert die Belegung."
        )
        note.setWordWrap(True)
        note.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(note)
        save = QPushButton("Einstellungen übernehmen und speichern")
        save.clicked.connect(self.apply)
        reset = QPushButton("Vorgaben in Formular laden")
        reset.clicked.connect(self.reset)
        layout.addWidget(save)
        layout.addWidget(reset)
        self.populate(settings)

    def populate(self, source):
        self.pixel.setChecked(source.pixel_grid)
        self.tile.setChecked(source.tile_grid)
        self.snap.setChecked(source.snap)
        self.width.setValue(source.tile_width)
        self.height.setValue(source.tile_height)
        self.line_width.setValue(source.tile_line_width)
        self.bpp.setCurrentIndex(self.bpp.findData(source.default_bpp))
        for key, edit in self.edits.items():
            edit.setKeySequence(QKeySequence(source.keys[key]))

    def reset(self):
        defaults = Settings.__new__(Settings)
        defaults.keys = DEFAULT_KEYS.copy()
        defaults.pixel_grid, defaults.tile_grid, defaults.snap = True, True, False
        defaults.tile_width, defaults.tile_height, defaults.default_bpp = 16, 16, 4
        defaults.tile_line_width = 2
        self.populate(defaults)

    def apply(self):
        candidate = Settings(self.settings.path)
        candidate.keys = {
            key: edit.keySequence().toString(QKeySequence.SequenceFormat.PortableText)
            for key, edit in self.edits.items()
        }
        candidate.pixel_grid, candidate.tile_grid = self.pixel.isChecked(), self.tile.isChecked()
        candidate.snap = self.snap.isChecked()
        candidate.tile_width, candidate.tile_height = self.width.value(), self.height.value()
        candidate.default_bpp = self.bpp.currentData()
        candidate.tile_line_width = self.line_width.value()
        try:
            candidate.save()
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, "Einstellungen nicht gespeichert", str(error))
            return
        self.settings.__dict__.update(candidate.__dict__)
        self.applied.emit()
