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
        QToolBar { spacing: 10px; padding: 8px; border: 0; }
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
