"""MDI workspace, central actions, shared palette and preferences tab."""

from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QAction, QActionGroup, QColor, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDockWidget,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMdiArea,
    QMdiSubWindow,
    QMessageBox,
    QProxyStyle,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStyle,
    QTabWidget,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from porydraw.core.editor import EditorDocument, set_palette
from porydraw.core.palette import Palette
from porydraw.settings import Settings
from porydraw.ui.editor_view import EditorView
from porydraw.ui.icons import action_icon
from porydraw.ui.preferences import Preferences

TOOLS = {
    "brush": "Pinsel",
    "line": "Linie",
    "fill": "Füllen",
    "select": "Auswahl",
    "rect": "Rechteck",
    "filled_rect": "Gefülltes Rechteck",
    "picker": "Pipette",
    "eraser": "Radierer",
}


class DocumentStyle(QProxyStyle):
    """Keep maximized MDI window controls out of the application's menu bar."""

    def styleHint(self, hint, option=None, widget=None, returnData=None):
        if hint == QStyle.StyleHint.SH_Workspace_FillSpaceOnMaximize:
            return 1
        return super().styleHint(hint, option, widget, returnData)


class DocumentWindow(QMdiSubWindow):
    """Delegate save/discard/cancel to the owning workspace."""

    def __init__(self, owner, document):
        super().__init__()
        self.owner = owner
        self._document_style = DocumentStyle("Fusion")
        self._document_style.setParent(self)
        self.setStyle(self._document_style)
        self.view = EditorView(document, owner.settings)
        self.setWidget(self.view)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.resize(580, 520)

    @property
    def doc(self):
        return self.view.canvas.doc

    def closeEvent(self, event):
        if self.owner._closing_approved or self.owner.confirm_close(self):
            event.accept()
        else:
            event.ignore()


class MainWindow(QMainWindow):
    """Route every edit to the active document; preserve other document state."""

    def __init__(self, settings_path=None):
        super().__init__()
        self.resize(1280, 850)
        self.setWindowTitle("Porydraw")
        self.settings = Settings(settings_path)
        self._closing_approved = False
        self.clipboard = None
        self._last_active = None
        self.current_tool = "brush"
        self.actions = {}
        self.tabs = QTabWidget()
        self.mdi = QMdiArea()
        self.mdi.setBackground(QColor("#171a23"))
        self.tabs.addTab(self.mdi, "Editor")
        self.setCentralWidget(self.tabs)
        self.build_actions()
        self.build_bars()
        self.build_palette()
        self.preferences = Preferences(
            self.settings, {k: a.text() for k, a in self.actions.items()}
        )
        self.preferences.applied.connect(self.apply_settings)
        self.tabs.addTab(self.preferences, "Einstellungen")
        self.tabs.currentChanged.connect(self.refresh)
        self.mdi.subWindowActivated.connect(self.remember_active)
        self.apply_settings()
        self.add_document(EditorDocument.new(bpp=self.settings.default_bpp))
        if self.settings.error:
            self.statusBar().showMessage(
                "Konfiguration ungültig; Vorgaben geladen: " + self.settings.error
            )

    def remember_active(self, window):
        if isinstance(window, DocumentWindow):
            self._last_active = window
        self.refresh()

    def active(self):
        window = self.mdi.activeSubWindow()
        if isinstance(window, DocumentWindow):
            return window
        windows = self.mdi.subWindowList()
        return self._last_active if self._last_active in windows else None

    @property
    def canvas(self):
        window = self.active()
        return window.view.canvas if window else None

    def action(self, key, label, callback, menu, check=False):
        action = QAction(label, self)
        action.setCheckable(check)
        action.triggered.connect(lambda checked=False: callback())
        self.actions[key] = action
        menu.addAction(action)
        return action

    def build_actions(self):
        # The operating system owns window decoration; this is always an in-app menu.
        self.menuBar().setNativeMenuBar(False)
        self.menuBar().setObjectName("applicationMenu")
        file = self.menuBar().addMenu("&Datei")
        for key, label, fn in [
            ("new", "Neu …", self.new_document),
            ("open", "Öffnen …", self.open_document),
            ("save", "Speichern", self.save),
            ("save_as", "Speichern unter …", self.save_as),
            ("save_all", "Alle speichern", self.save_all),
            ("close", "Dokument schließen", self.close_document),
        ]:
            self.action(key, label, fn, file)
        edit = self.menuBar().addMenu("&Bearbeiten")
        for key, label, fn in [
            ("undo", "Rückgängig", self.undo),
            ("redo", "Wiederholen", self.redo),
            ("cut", "Ausschneiden", self.cut),
            ("copy", "Kopieren", self.copy),
            ("paste", "Einfügen", self.paste),
            ("select_all", "Alles auswählen", self.select_all),
            ("deselect", "Auswahl aufheben", self.deselect),
            ("flip_h", "Horizontal spiegeln", lambda: self.flip(True)),
            ("flip_v", "Vertikal spiegeln", lambda: self.flip(False)),
        ]:
            self.action(key, label, fn, edit)
        image = self.menuBar().addMenu("B&ild")
        image.addAction("Gesamtes Bild horizontal spiegeln", lambda: self.flip(True, True))
        image.addAction("Gesamtes Bild vertikal spiegeln", lambda: self.flip(False, True))
        tools = self.menuBar().addMenu("&Werkzeuge")
        self.tool_group = QActionGroup(self)
        for key, label in TOOLS.items():
            action = self.action(key, label, lambda k=key: self.set_tool(k), tools, True)
            self.tool_group.addAction(action)
        self.actions["brush"].setChecked(True)
        palette = self.menuBar().addMenu("&Palette")
        self.action("load_pal", "Palette laden …", self.load_palette, palette)
        self.action("export_pal", "Palette exportieren …", self.export_palette, palette)
        view = self.menuBar().addMenu("&Ansicht")
        self.action("pixel_grid", "Pixelgrid", lambda: self.toggle_grid("pixel_grid"), view, True)
        self.action("tile_grid", "Tilegrid", lambda: self.toggle_grid("tile_grid"), view, True)
        view.addAction("Fenster nebeneinander", self.mdi.tileSubWindows)
        view.addAction("Fenster überlappend", self.mdi.cascadeSubWindows)
        view.addAction("Einstellungen", lambda: self.tabs.setCurrentIndex(1))
        self._editor_menus = [edit, image, tools, palette]

    @staticmethod
    def toolbar_label(bar, text):
        label = QLabel(text)
        label.setObjectName("toolbarSection")
        bar.addWidget(label)
        return label

    def build_bars(self):
        bar = QToolBar("Dokument und Ansicht")
        bar.setObjectName("documentToolbar")
        bar.setMovable(False)
        bar.setFloatable(False)
        bar.setIconSize(QSize(24, 24))
        bar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.addToolBar(bar)
        self.file_bar = bar
        for label, names in (
            ("Dokument", ("new", "open", "save", "save_all")),
            ("Bearbeiten", ("undo", "redo", "flip_h", "flip_v")),
        ):
            self.toolbar_label(bar, label)
            for name in names:
                action = self.actions[name]
                action.setIcon(action_icon(name))
                action.setToolTip(action.text())
                action.setStatusTip(action.text())
                bar.addAction(action)
            bar.addSeparator()
        self.toolbar_label(bar, "Farbmodus")
        self.mode = QComboBox()
        for bpp, label in ((24, "24bpp · RGB"), (8, "8bpp · 256 Farben"), (4, "4bpp · 16 Farben")):
            self.mode.addItem(label, bpp)
        self.mode.currentIndexChanged.connect(self.change_mode)
        bar.addWidget(self.mode)
        self.toolbar_label(bar, "Zoom")
        self.zoom = QSpinBox()
        self.zoom.setRange(1, 64)
        self.zoom.setSuffix(" ×")
        self.zoom.valueChanged.connect(self.set_zoom)
        bar.addWidget(self.zoom)
        self.addToolBarBreak()
        tools = QToolBar("Zeichenwerkzeuge")
        tools.setObjectName("drawingToolbar")
        tools.setMovable(False)
        tools.setFloatable(False)
        tools.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.addToolBar(tools)
        self.tool_bar = tools
        self.toolbar_label(tools, "Werkzeuge")
        for key in TOOLS:
            tools.addAction(self.actions[key])
        tools.addSeparator()
        self.toolbar_label(tools, "Raster")
        tools.addAction(self.actions["pixel_grid"])
        tools.addAction(self.actions["tile_grid"])

    def build_palette(self):
        self.palette_dock = QDockWidget("Palette / Zeichenfarbe", self)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.palette_dock)
        self.palette_panel = QWidget()
        self.palette_layout = QVBoxLayout(self.palette_panel)
        self.color_label = QLabel()
        self.palette_layout.addWidget(self.color_label)
        self.rgb = QLineEdit()
        self.rgb.setPlaceholderText("RGB: 255, 120, 64 oder #ff7840")
        self.rgb.returnPressed.connect(self.edit_rgb_text)
        self.palette_layout.addWidget(self.rgb)
        edit = QPushButton("Farbe bearbeiten …")
        edit.clicked.connect(self.edit_color)
        self.palette_layout.addWidget(edit)
        copy_rgb = QPushButton("RGB kopieren")
        copy_rgb.clicked.connect(self.copy_rgb)
        self.palette_layout.addWidget(copy_rgb)
        add = QPushButton("Palettenfarbe hinzufügen …")
        add.clicked.connect(self.add_color)
        self.palette_layout.addWidget(add)
        self._add_color_button = add
        self.swatch_scroll = QScrollArea()
        self.swatch_scroll.setWidgetResizable(True)
        self.swatch_scroll.setMinimumWidth(240)
        self.palette_layout.addWidget(self.swatch_scroll)
        for key in ("load_pal", "export_pal"):
            button = QPushButton(self.actions[key].text())
            button.clicked.connect(lambda checked=False, k=key: self.actions[k].trigger())
            self.actions[key].changed.connect(
                lambda b=button, k=key: b.setEnabled(self.actions[k].isEnabled())
            )
            self.palette_layout.addWidget(button)
        note = QLabel(
            "PAL: RGB ohne Alpha. 24bpp nutzt freie Farben.\n"
            "Auswahl: ziehen, Enter bestätigt, Esc bricht ab.\n"
            "Rechtsklick / Radierer: transparent, sonst Index 0."
        )
        note.setWordWrap(True)
        self.palette_layout.addWidget(note)
        self.palette_dock.setWidget(self.palette_panel)
        self._palette_key = None

    def add_document(self, document):
        window = DocumentWindow(self, document)
        canvas = window.view.canvas
        canvas.tool = self.current_tool
        canvas.changed.connect(self.refresh)
        canvas.position.connect(lambda x, y, w=window: self.show_position(w, x, y))
        canvas.picked.connect(lambda value: self.refresh())
        canvas.error.connect(self.report)
        self.mdi.addSubWindow(window)
        window.show()
        self.mdi.setActiveSubWindow(window)
        self.tabs.setCurrentIndex(0)
        self.refresh()
        return window

    def report(self, message):
        QMessageBox.warning(self, "Porydraw", message)

    def show_position(self, window, x, y):
        if self.active() is window:
            doc = window.doc
            self.statusBar().showMessage(
                f"{doc.name} · {doc.image.width} × {doc.image.height} · "
                f"{doc.bpp}bpp · Pixel {x}, {y}"
            )

    def refresh(self, *args):
        if not hasattr(self, "mode"):
            return
        window = self.active()
        editing = self.tabs.currentIndex() == 0
        self.palette_dock.setVisible(editing)
        self.file_bar.setVisible(editing)
        self.tool_bar.setVisible(editing)
        for name, action in self.actions.items():
            action.setEnabled(editing and (window is not None or name in ("new", "open")))
        for menu in self._editor_menus:
            menu.setEnabled(editing and window is not None)
        self.mode.setEnabled(editing and window is not None)
        self.zoom.setEnabled(editing and window is not None)
        self.palette_panel.setEnabled(editing and window is not None)
        for sub in self.mdi.subWindowList():
            if isinstance(sub, DocumentWindow):
                pending = sub.view.canvas.floating is not None
                sub.setWindowTitle(
                    f"{sub.doc.name}{' *' if sub.doc.dirty or pending else ''} · {sub.doc.bpp}bpp"
                )
        if window:
            doc, canvas = window.doc, window.view.canvas
            self.mode.blockSignals(True)
            self.mode.setCurrentIndex(self.mode.findData(doc.bpp))
            self.mode.blockSignals(False)
            self.zoom.blockSignals(True)
            self.zoom.setValue(canvas.zoom)
            self.zoom.blockSignals(False)
            self.actions["undo"].setEnabled(
                editing and (bool(doc.undo) or canvas.floating is not None)
            )
            self.actions["redo"].setEnabled(editing and bool(doc.redo) and canvas.floating is None)
            self.actions["load_pal"].setEnabled(editing and doc.bpp != 24)
            self.actions["export_pal"].setEnabled(editing and doc.bpp != 24)
            self._add_color_button.setEnabled(doc.bpp != 24 and len(doc.colors) < 2**doc.bpp)
            self.refresh_palette()
        else:
            self.color_label.setText("Kein Dokument geöffnet")

    def refresh_palette(self):
        canvas, doc = self.canvas, self.active().doc
        if not canvas:
            return
        colors = doc.colors if doc.bpp != 24 else [(*Palette.default()[i], 255) for i in range(16)]
        selected = canvas.active_index if doc.bpp != 24 else -1
        key = (tuple(colors), selected, doc.bpp, id(canvas))
        if key != self._palette_key:
            panel = QWidget()
            grid = QGridLayout(panel)
            grid.setAlignment(Qt.AlignmentFlag.AlignTop)
            for index, color in enumerate(colors):
                button = QPushButton(str(index))
                button.setFixedSize(42, 32)
                r, g, b, a = color
                foreground = "#111" if r * 0.299 + g * 0.587 + b * 0.114 > 140 else "#fff"
                border = "#62d6bd" if index == selected else "#586071"
                button.setStyleSheet(
                    f"background:rgb({r},{g},{b});color:{foreground};border:2px solid {border}"
                )
                button.setToolTip(f"{index}: RGB {r}, {g}, {b} · Alpha {a}")
                button.clicked.connect(
                    lambda checked=False, i=index, c=color: self.choose_color(i, c)
                )
                grid.addWidget(button, index // 4, index % 4)
            self.swatch_scroll.setWidget(panel)
            self._palette_key = key
        color = colors[selected] if doc.bpp != 24 else canvas.fg
        self.color_label.setText(
            f"{doc.bpp}bpp · "
            + (f"Index {selected} / {len(colors)} Farben" if doc.bpp != 24 else "freie RGB-Farbe")
            + f"\nRGB {color[:3]} · Alpha {color[3]}"
        )
        if not self.rgb.hasFocus():
            self.rgb.setText(", ".join(str(c) for c in color[:3]))

    def choose_color(self, index, color):
        if self.canvas:
            if self.active().doc.bpp == 24:
                self.canvas.fg = color
            else:
                self.canvas.active_index = index
            self.refresh_palette()
            self.canvas.setFocus()

    def current_color(self):
        return (
            self.canvas.fg
            if self.active().doc.bpp == 24
            else self.active().doc.colors[self.canvas.active_index]
        )

    def set_color(self, color):
        doc, canvas = self.active().doc, self.canvas
        if not canvas.finish_float():
            return
        if doc.bpp == 24:
            canvas.fg = color
        else:
            before = doc.begin()
            colors = doc.colors
            colors[canvas.active_index] = color
            set_palette(doc.image, colors)
            doc.commit(before, "Palettenfarbe")
        canvas.notify()

    def edit_color(self):
        if not self.canvas:
            return
        color = QColorDialog.getColor(
            QColor(*self.current_color()),
            self,
            "Zeichenfarbe",
            QColorDialog.ColorDialogOption.ShowAlphaChannel,
        )
        if color.isValid():
            self.set_color((color.red(), color.green(), color.blue(), color.alpha()))

    def edit_rgb_text(self):
        if not self.canvas:
            return
        value = self.rgb.text().strip()
        try:
            if value.startswith("#"):
                color = QColor(value)
                if not color.isValid():
                    raise ValueError("Ungültige Hexfarbe.")
                rgb = color.red(), color.green(), color.blue()
            else:
                rgb = tuple(int(c.strip()) for c in value.split(","))
                if len(rgb) != 3 or any(not 0 <= c <= 255 for c in rgb):
                    raise ValueError("RGB benötigt drei Werte von 0 bis 255.")
            self.set_color((*rgb, self.current_color()[3]))
        except ValueError as error:
            self.report(str(error))

    def copy_rgb(self):
        if self.canvas:
            QApplication.clipboard().setText(", ".join(str(c) for c in self.current_color()[:3]))

    def add_color(self):
        if not self.canvas or self.active().doc.bpp == 24:
            return
        doc = self.active().doc
        if not self.canvas.finish_float():
            return
        if len(doc.colors) >= 2**doc.bpp:
            return
        color = QColorDialog.getColor(
            QColor("#ffffff"),
            self,
            "Palettenfarbe hinzufügen",
            QColorDialog.ColorDialogOption.ShowAlphaChannel,
        )
        if color.isValid():
            before = doc.begin()
            colors = doc.colors + [(color.red(), color.green(), color.blue(), color.alpha())]
            set_palette(doc.image, colors)
            doc.commit(before, "Palettenfarbe hinzufügen")
            self.canvas.active_index = len(colors) - 1
            self.canvas.notify()

    def apply_settings(self):
        for key, action in self.actions.items():
            action.setShortcut(QKeySequence(self.settings.keys.get(key, "")))
        for name in ("pixel_grid", "tile_grid"):
            self.actions[name].setChecked(getattr(self.settings, name))
        for window in self.mdi.subWindowList():
            window.view.canvas.update()
        self.refresh()

    def toggle_grid(self, name):
        setattr(self.settings, name, self.actions[name].isChecked())
        for window in self.mdi.subWindowList():
            window.view.canvas.update()
        self.preferences.populate(self.settings)

    def set_tool(self, name):
        if self.canvas and not self.canvas.finish_float():
            return
        self.current_tool = name
        for window in self.mdi.subWindowList():
            window.view.canvas.tool = name
        self.actions[name].setChecked(True)
        if self.canvas:
            self.canvas.setFocus()

    def set_zoom(self, value):
        if self.canvas:
            self.canvas.set_zoom(value)

    def new_document(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Neues Bild")
        layout = QFormLayout(dialog)
        width, height = QSpinBox(), QSpinBox()
        for field in (width, height):
            field.setRange(1, 4096)
            field.setValue(32)
        mode = QComboBox()
        for bpp in (24, 8, 4):
            mode.addItem(f"{bpp} bpp", bpp)
        mode.setCurrentIndex(mode.findData(self.settings.default_bpp))
        transparent = QCheckBox("Transparenter Hintergrund (Alpha zusätzlich zu RGB)")
        transparent.setChecked(True)
        layout.addRow("Breite", width)
        layout.addRow("Höhe", height)
        layout.addRow("Farbmodus", mode)
        layout.addRow(transparent)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addRow(buttons)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                self.add_document(
                    EditorDocument.new(
                        width.value(), height.value(), mode.currentData(), transparent.isChecked()
                    )
                )
            except ValueError as error:
                self.report(str(error))

    def open_document(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "PNG-Dateien öffnen", "", "PNG (*.png)")
        for filename in paths:
            path = Path(filename)
            existing = next(
                (
                    w
                    for w in self.mdi.subWindowList()
                    if w.doc.path and w.doc.path.resolve() == path.resolve()
                ),
                None,
            )
            if existing:
                self.mdi.setActiveSubWindow(existing)
                self.tabs.setCurrentIndex(0)
                continue
            try:
                self.add_document(EditorDocument.open(path))
            except (OSError, ValueError, SyntaxError) as error:
                self.report(f"{path.name}: {error}")

    def choose_save_path(self, window, suffix=".png"):
        suggested = window.doc.path or Path("Unbenannt.png")
        filename, _ = QFileDialog.getSaveFileName(
            self, "Speichern unter", str(suggested), "PNG (*.png)"
        )
        if not filename:
            return None
        path = Path(filename)
        if path.suffix.lower() != suffix:
            path = Path(str(path) + suffix)
            if (
                path.exists()
                and QMessageBox.question(
                    self,
                    "Ersetzen?",
                    f"{path.name} ersetzen?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                != QMessageBox.StandardButton.Yes
            ):
                return None
        if any(
            w is not window and w.doc.path and w.doc.path.resolve() == path.resolve()
            for w in self.mdi.subWindowList()
        ):
            self.report("Diese Datei ist bereits in einem anderen Dokumentfenster geöffnet.")
            return None
        return path

    def save_window(self, window, save_as=False):
        if not window or not window.view.canvas.finish_float():
            return False
        path = self.choose_save_path(window) if save_as or not window.doc.path else window.doc.path
        if not path:
            return False
        try:
            window.doc.save(path)
        except (OSError, ValueError) as error:
            self.report(str(error))
            return False
        self.refresh()
        return True

    def save(self):
        return self.save_window(self.active())

    def save_as(self):
        return self.save_window(self.active(), True)

    def save_all(self):
        for window in self.mdi.subWindowList():
            if (
                window.doc.dirty or window.view.canvas.floating is not None
            ) and not self.save_window(window):
                return False
        return True

    def confirm_close(self, window):
        pending = window.view.canvas.floating is not None
        if not window.doc.dirty and not pending:
            return True
        answer = QMessageBox.warning(
            self,
            "Ungespeicherte Änderungen",
            f"Änderungen an {window.doc.name} speichern?",
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Save,
        )
        if answer == QMessageBox.StandardButton.Save:
            return self.save_window(window)
        return answer == QMessageBox.StandardButton.Discard

    def close_document(self):
        if self.active():
            self.active().close()

    def closeEvent(self, event):
        if self._closing_approved:
            event.accept()
            return
        # Ask all documents first. Cancel does not close any of the other windows.
        if all(self.confirm_close(w) for w in self.mdi.subWindowList()):
            self._closing_approved = True
            self.mdi.closeAllSubWindows()
            event.accept()
        else:
            event.ignore()

    def undo(self):
        if self.canvas:
            if self.canvas.floating is not None:
                self.canvas.cancel_float()
            else:
                self.active().doc.undo_edit()
                self.canvas.selection = None
                self.canvas.notify()

    def redo(self):
        if self.canvas and self.canvas.floating is None:
            self.active().doc.redo_edit()
            self.canvas.selection = None
            self.canvas.notify()

    def copy(self):
        if self.canvas:
            block = self.canvas.copy_block()
            if block is not None:
                self.clipboard = block

    def cut(self):
        if self.canvas:
            block = self.canvas.cut()
            if block is not None:
                self.clipboard = block

    def paste(self):
        if self.canvas and self.clipboard is not None:
            try:
                self.canvas.start_paste(self.clipboard)
                self.canvas.setFocus()
                self.refresh()
            except ValueError as error:
                self.report(str(error))

    def select_all(self):
        if self.canvas and self.canvas.finish_float():
            self.set_tool("select")
            self.canvas.selection = (
                0,
                0,
                self.active().doc.image.width,
                self.active().doc.image.height,
            )
            self.canvas.update()

    def deselect(self):
        if self.canvas and self.canvas.finish_float():
            self.canvas.selection = None
            self.canvas.update()

    def flip(self, horizontal, whole=False):
        if self.canvas:
            self.canvas.flip(horizontal, whole)

    def change_mode(self, *args):
        if not self.canvas:
            return
        doc = self.active().doc
        bpp = self.mode.currentData()
        if bpp == doc.bpp:
            return
        if not self.canvas.finish_float():
            self.refresh()
            return
        if (
            bpp < doc.bpp
            and QMessageBox.question(
                self,
                "Farben reduzieren?",
                f"Auf {bpp}bpp reduzieren? Farben und Teiltransparenz können "
                "verloren gehen. Der Wechsel ist rückgängig machbar.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            != QMessageBox.StandardButton.Yes
        ):
            self.refresh()
            return
        doc.convert(bpp)
        self.canvas.notify()

    def load_palette(self):
        if not self.canvas or self.active().doc.bpp == 24:
            return
        filename, _ = QFileDialog.getOpenFileName(
            self, "JASC-PAL laden (RGB, Alpha bleibt)", "", "PAL (*.pal)"
        )
        if filename and self.canvas.finish_float():
            try:
                self.active().doc.import_palette(Path(filename))
                self.canvas.notify()
            except (OSError, ValueError) as error:
                self.report(str(error))

    def export_palette(self):
        if not self.canvas or self.active().doc.bpp == 24:
            return
        path = self.active().doc.path
        filename, _ = QFileDialog.getSaveFileName(
            self,
            "JASC-PAL exportieren (ohne Alpha)",
            str(path.with_suffix(".pal") if path else "Palette.pal"),
            "PAL (*.pal)",
        )
        if not filename:
            return
        destination = Path(filename)
        if destination.suffix.lower() != ".pal":
            destination = Path(str(destination) + ".pal")
            if (
                destination.exists()
                and QMessageBox.question(
                    self,
                    "Ersetzen?",
                    f"{destination.name} ersetzen?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                != QMessageBox.StandardButton.Yes
            ):
                return
        if any(
            w.doc.path and w.doc.path.resolve() == destination.resolve()
            for w in self.mdi.subWindowList()
        ):
            self.report("Die Palette darf keine geöffnete Bilddatei überschreiben.")
            return
        try:
            self.active().doc.export_palette(destination)
        except (OSError, ValueError) as error:
            self.report(str(error))
