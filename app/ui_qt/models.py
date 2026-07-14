"""Modelo de tabla y worker de procesamiento en segundo plano (Qt)."""

from PySide6.QtCore import (
    Qt, QAbstractTableModel, QModelIndex, QObject, Signal, QSortFilterProxyModel,
)
from PySide6.QtGui import QFont

from app.domain import processor


class RowsModel(QAbstractTableModel):
    """Expone una lista de dicts a un QTableView.

    Resalta (fondo + negrita) las filas cuya descripcion excede un limite de
    longitud (rojo) o esta duplicada (ambar), y puede exponer una columna
    virtual 'Longitud' con el numero de caracteres de la descripcion.
    """

    def __init__(self, rows=None, columns=None):
        super().__init__()
        self._rows = rows or []
        self._columns = columns or []
        self._limit_col = None      # nombre de la columna vigilada (descripcion)
        self._limit = 0             # longitud maxima permitida
        self._length_col = None     # nombre de la columna virtual de longitud
        self._over_bg = None        # QColor de fondo para las que exceden
        self._dup_bg = None         # QColor de fondo para las duplicadas
        self._dup_rows = set()      # indices de filas con descripcion repetida
        self._bold = QFont()
        self._bold.setBold(True)

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._columns)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        col = self._columns[index.column()]
        is_len = self._length_col is not None and col == self._length_col
        if role == Qt.DisplayRole:
            return str(self._desc_len(index.row())) if is_len else str(self._rows[index.row()].get(col, ""))
        if role == Qt.UserRole:
            # valor para ordenar: numerico en la columna de longitud, texto en el resto
            return self._desc_len(index.row()) if is_len else str(self._rows[index.row()].get(col, ""))
        if role == Qt.ToolTipRole:
            if is_len or col == self._limit_col:
                n = self._desc_len(index.row())
                return f"{n} caracteres" + (f" (excede {self._limit})" if n > self._limit else "")
            return str(self._rows[index.row()].get(col, ""))
        over = self.is_over_row(index.row())
        dup = self.is_dup_row(index.row())
        if role == Qt.BackgroundRole:
            if over:
                return self._over_bg
            if dup:
                return self._dup_bg
            return None
        if role == Qt.FontRole and (over or dup):
            return self._bold
        return None

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role != Qt.DisplayRole:
            return None
        if orientation == Qt.Horizontal:
            return self._columns[section]
        return section + 1

    def set_data(self, rows, columns):
        self.beginResetModel()
        self._rows = rows or []
        self._columns = columns or []
        self._recompute_dups()
        self.endResetModel()

    # ------------------------------------------------------------ resaltado
    def set_limit(self, col, limit):
        self._limit_col = col
        self._limit = int(limit)

    def set_length_col(self, name):
        self._length_col = name

    def set_over_bg(self, color):
        self._over_bg = color

    def set_dup_bg(self, color):
        self._dup_bg = color

    def _desc_len(self, row):
        if not self._limit_col or not (0 <= row < len(self._rows)):
            return 0
        return len(str(self._rows[row].get(self._limit_col, "")))

    def is_over_row(self, row):
        """True si la descripcion de esa fila excede el limite de longitud."""
        return self._limit_col is not None and self._desc_len(row) > self._limit

    def is_dup_row(self, row):
        return row in self._dup_rows

    def _recompute_dups(self):
        """Marca como duplicadas las filas cuya descripcion (no vacia) se repite."""
        self._dup_rows = set()
        if not self._limit_col:
            return
        groups = {}
        for i, r in enumerate(self._rows):
            key = str(r.get(self._limit_col, "")).strip()
            if key:
                groups.setdefault(key, []).append(i)
        for idxs in groups.values():
            if len(idxs) > 1:
                self._dup_rows.update(idxs)

    def over_count(self):
        if not self._limit_col:
            return 0
        return sum(1 for r in range(len(self._rows)) if self.is_over_row(r))

    def dup_count(self):
        return len(self._dup_rows)


class LenFilterProxy(QSortFilterProxyModel):
    """Proxy que combina el filtro de texto con un filtro opcional de
    'solo filas con problemas' (exceden longitud o estan duplicadas)."""

    def __init__(self):
        super().__init__()
        self._only_problems = False

    def set_only_problems(self, value):
        self._only_problems = bool(value)
        self.invalidate()   # reevalua el filtro (metodo publico no deprecado)

    def filterAcceptsRow(self, source_row, source_parent):
        if not super().filterAcceptsRow(source_row, source_parent):
            return False
        if not self._only_problems:
            return True
        model = self.sourceModel()
        return bool(model) and (model.is_over_row(source_row) or model.is_dup_row(source_row))


class ProcessWorker(QObject):
    """Procesa las filas en un hilo aparte para no congelar la UI."""

    finished = Signal(list)
    failed = Signal(str)
    progress = Signal(int, int)   # (procesadas, total)

    def __init__(self, rows, steps, anchor, prefix, suffix):
        super().__init__()
        self.rows = rows
        self.steps = steps
        self.anchor = anchor
        self.prefix = prefix
        self.suffix = suffix

    def run(self):
        try:
            result = processor.process_rows(
                self.rows, self.steps, self.anchor,
                prefix=self.prefix, suffix=self.suffix,
                progress=lambda done, total: self.progress.emit(done, total),
            )
            self.finished.emit(result)
        except Exception as ex:  # noqa: BLE001 - reportar a la UI
            self.failed.emit(str(ex))
