"""Application entry point; create exactly one QApplication."""

import sys

from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication

from porydraw.ui.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Porydraw")
    app.setOrganizationName("Porydraw")
    app.setStyle("Fusion")
    icon = QPixmap(32, 32)
    icon.fill(QColor("#222633"))
    painter = QPainter(icon)
    for y, row in enumerate(("1110", "1001", "1110", "1000", "1000")):
        for x, cell in enumerate(row):
            if cell == "1":
                painter.fillRect(6 + x * 5, 3 + y * 5, 4, 4, QColor("#63d6bd"))
    painter.end()
    app.setWindowIcon(QIcon(icon))
    app.setStyleSheet("""
        QMainWindow, QWidget { background-color: #222633; color: #e4e8ef; }
        QMenuBar { background: #303646; padding: 5px 8px;
                   border-bottom: 2px solid #59677c; }
        QMenuBar::item { background: transparent; padding: 5px 14px; border-radius: 3px; }
        QMenuBar::item:selected { background: #49556c; color: #ffffff; }
        QMenu { background: #303646; border: 1px solid #59677c; padding: 5px; }
        QMenu::item { padding: 6px 24px; }
        QMenu::item:selected { background: #49556c; }
        QToolBar { background: #1b202c; spacing: 5px; padding: 6px 8px;
                   border: 0; border-bottom: 1px solid #3c4659; }
        QToolBar::separator { background: #4a556a; width: 1px; margin: 4px 8px; }
        QLabel#toolbarSection { background: transparent; color: #a7b6c9;
                               font-weight: bold; padding: 0 8px; }
        QToolButton { background: transparent; padding: 5px 8px;
                      border: 1px solid transparent; border-radius: 3px; }
        QToolButton:hover { background: #354156; border-color: #66778f; }
        QToolButton:checked { background: #294b4b; border-color: #83f0d7; color: #c1fff0; }
        QToolButton:pressed { background: #41656a; }
        QDockWidget { font-weight: bold; }
        QPushButton { padding: 6px; background: #343b4e; border-radius: 4px; }
        QPushButton:hover { background: #46516b; }
        QSpinBox { padding: 5px; background: #343b4e; }
        QScrollArea { background: #171a23; border: 0; }
        QStatusBar { background: #1b1f2a; }
        QWidget:disabled { color: #737d90; }
        QPushButton:disabled { background: #2a2f3b; color: #737d90; }
    """)
    window = MainWindow()
    window.show()
    return app.exec()
