"""Seleccionar y copiar datos de tablas (QTableView / QTableWidget) al
portapapeles en formato TSV (tabulado), listo para pegar en Excel.

`enable_table_copy(view)` habilita en cualquier vista de tabla:
  - Ctrl+C: copia la seleccion (o toda la tabla si no hay seleccion).
  - Ctrl+A: selecciona todo.
  - Menu contextual (clic derecho): Copiar / Copiar todo (con encabezados) /
    Seleccionar todo.
"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication, QAbstractItemView, QMenu


def _cell_text(index):
    v = index.data(Qt.DisplayRole)
    return "" if v is None else str(v)


def _selection_tsv(view, include_headers=False):
    model = view.model()
    sel = view.selectionModel()
    if model is None or sel is None:
        return ""
    indexes = sel.selectedIndexes()
    if not indexes:
        return ""
    rows = sorted({ix.row() for ix in indexes})
    cols = sorted({ix.column() for ix in indexes})
    data = {(ix.row(), ix.column()): _cell_text(ix) for ix in indexes}
    lines = []
    if include_headers:
        lines.append("\t".join(str(model.headerData(c, Qt.Horizontal) or "") for c in cols))
    for r in rows:
        lines.append("\t".join(data.get((r, c), "") for c in cols))
    return "\n".join(lines)


def _all_tsv(view, include_headers=True):
    model = view.model()
    if model is None:
        return ""
    n_rows, n_cols = model.rowCount(), model.columnCount()
    lines = []
    if include_headers:
        lines.append("\t".join(str(model.headerData(c, Qt.Horizontal) or "") for c in range(n_cols)))
    for r in range(n_rows):
        lines.append("\t".join(_cell_text(model.index(r, c)) for c in range(n_cols)))
    return "\n".join(lines)


def copy_selection(view):
    """Copia la seleccion actual; si no hay nada seleccionado, copia toda la tabla."""
    text = _selection_tsv(view) or _all_tsv(view, include_headers=False)
    if text:
        QApplication.clipboard().setText(text)


def copy_all(view):
    """Copia toda la tabla incluyendo los encabezados de columna."""
    text = _all_tsv(view, include_headers=True)
    if text:
        QApplication.clipboard().setText(text)


def enable_table_copy(view):
    view.setSelectionMode(QAbstractItemView.ExtendedSelection)

    sc_copy = QShortcut(QKeySequence.Copy, view)
    sc_copy.setContext(Qt.WidgetShortcut)   # solo cuando la tabla (no un editor de celda) tiene foco
    sc_copy.activated.connect(lambda: copy_selection(view))

    sc_all = QShortcut(QKeySequence.SelectAll, view)
    sc_all.setContext(Qt.WidgetShortcut)
    sc_all.activated.connect(view.selectAll)

    view.setContextMenuPolicy(Qt.CustomContextMenu)

    def _show_menu(pos):
        menu = QMenu(view)
        menu.addAction("Copiar").triggered.connect(lambda: copy_selection(view))
        menu.addAction("Copiar todo (con encabezados)").triggered.connect(lambda: copy_all(view))
        menu.addAction("Seleccionar todo").triggered.connect(view.selectAll)
        menu.exec(view.viewport().mapToGlobal(pos))

    view.customContextMenuRequested.connect(_show_menu)
