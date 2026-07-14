"""Punto de entrada del Generador de Descripciones Pro (interfaz PySide6).

Es el unico ejecutable de la app. Las versiones anteriores (CustomTkinter y la
web Flask) quedaron archivadas en `legacy/`.
"""

import sys

from PySide6.QtWidgets import QApplication

from app.ui_qt.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
