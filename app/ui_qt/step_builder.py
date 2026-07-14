"""Panel constructor de bloques (COL / SEP / COND / SWITCH) para la UI Qt.

Reutiliza la logica de dominio: build_step_display, IF_OP_MAP y commit_step.
Mantiene self.steps (lista de tuplas (tipo, display, "", data)) y emite
`stepsChanged` cada vez que cambia, para que la ventana re-procese la vista previa.
"""

import copy

from PySide6.QtCore import Qt, Signal, QItemSelectionModel
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QTabWidget, QLabel,
    QLineEdit, QComboBox, QSpinBox, QCheckBox, QPushButton, QListWidget,
    QListWidgetItem, QTableWidget, QTableWidgetItem, QHeaderView, QFrame,
    QAbstractItemView, QPlainTextEdit, QMessageBox,
)

from app.domain import steps as steps_domain
from app.services.step_editor import commit_step
from app.ui_qt.style import palette
from app.ui_qt.icons import make_icon
from app.ui_qt.table_copy import enable_table_copy


class _StepList(QListWidget):
    """QListWidget con reordenamiento por arrastre. Al soltar emite
    `orderChanged` para que el panel sincronice la lista real de bloques."""

    orderChanged = Signal()

    def dropEvent(self, event):
        super().dropEvent(event)
        self.orderChanged.emit()


def _editable_combo(values=None):
    combo = QComboBox()
    combo.setEditable(True)
    combo.addItems(list(values or []))
    combo.setCurrentText("")
    return combo


class StepBuilderPanel(QWidget):
    stepsChanged = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.steps = []
        self.material_columns = []
        self._edit_index = None
        self._loading = False  # True mientras se cargan campos al editar (evita autolimpieza)
        self._syncing_cols = False  # evita recursion al sincronizar la columna entre tabs
        self._col_combos = []  # combos que hay que repoblar al cargar material
        self._undo_stack = []
        self._redo_stack = []
        self._build_ui()
        for combo in self._col_combos:
            # Al escribir/elegir una columna se limpia la marca de campo invalido.
            combo.editTextChanged.connect(lambda _t, c=combo: self._set_invalid(c, False))
            # La columna elegida se comparte entre las pestañas Columna/Condicion/Switch.
            combo.currentTextChanged.connect(lambda t, c=combo: self._sync_columns(t, c))
        # Atajos deshacer/rehacer (Ctrl+Z / Ctrl+Y).
        QShortcut(QKeySequence.Undo, self).activated.connect(self.undo)
        QShortcut(QKeySequence.Redo, self).activated.connect(self.redo)
        self._update_history_buttons()

    # ------------------------------------------------------------------ UI
    def _build_ui(self):
        # Split horizontal: a la izquierda se CREAN bloques (pestañas), a la
        # derecha viven los bloques que se USARAN en la descripcion (lista),
        # que son el foco de edicion/verificacion.
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(14)

        # --- Izquierda: prefijo/sufijo + creacion de bloques ---
        left = QVBoxLayout()
        left.setSpacing(8)

        # Prefijo/sufijo (fila compacta): al vivir en la columna izquierda, la
        # lista de la derecha puede subir y usar todo el alto disponible.
        wrap = QHBoxLayout()
        wrap.setSpacing(8)
        lbl_pre = QLabel("Prefijo")
        lbl_pre.setObjectName("Muted")
        self.txt_prefix = QLineEdit()
        self.txt_prefix.setPlaceholderText('Ej: "TORNILLO "')
        self.txt_prefix.setMaximumWidth(200)
        self.txt_prefix.textChanged.connect(lambda _t: self.stepsChanged.emit())
        lbl_suf = QLabel("Sufijo")
        lbl_suf.setObjectName("Muted")
        self.txt_suffix = QLineEdit()
        self.txt_suffix.setPlaceholderText('Ej: " - NACIONAL"')
        self.txt_suffix.setMaximumWidth(200)
        self.txt_suffix.textChanged.connect(lambda _t: self.stepsChanged.emit())
        wrap.addWidget(lbl_pre)
        wrap.addWidget(self.txt_prefix)
        wrap.addSpacing(12)
        wrap.addWidget(lbl_suf)
        wrap.addWidget(self.txt_suffix)
        wrap.addStretch(1)
        left.addLayout(wrap)

        lbl_new = QLabel("Crear bloque")
        lbl_new.setObjectName("Section")
        left.addWidget(lbl_new)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._tab_column(), "Columna")
        self.tabs.addTab(self._tab_text(), "Texto")
        self.tabs.addTab(self._tab_condition(), "Condición")
        self.tabs.addTab(self._tab_switch(), "Switch")
        # Las 4 pestañas reparten el ancho; sin flechas de scroll.
        self.tabs.tabBar().setExpanding(True)
        self.tabs.tabBar().setUsesScrollButtons(False)
        self.tabs.setElideMode(Qt.ElideNone)
        # Cambiar de pestaña limpia los campos y cancela cualquier edicion en curso
        # (se conecta ya construidas las 4 pestañas para no tocar widgets inexistentes).
        self.tabs.currentChanged.connect(self._on_tab_changed)
        left.addWidget(self.tabs, 1)

        # --- Derecha: bloques que se usaran (foco) ---
        right = QVBoxLayout()
        right.setSpacing(8)
        list_head = QHBoxLayout()
        lbl = QLabel("Bloques de la descripcion")
        lbl.setObjectName("Section")
        list_head.addWidget(lbl)
        list_head.addStretch(1)
        # Deshacer / rehacer (solo icono).
        self.btn_undo = QPushButton()
        self.btn_undo.setToolTip("Deshacer (Ctrl+Z)")
        self.btn_undo.setFixedWidth(34)
        self.btn_undo.clicked.connect(self.undo)
        self.btn_redo = QPushButton()
        self.btn_redo.setToolTip("Rehacer (Ctrl+Y)")
        self.btn_redo.setFixedWidth(34)
        self.btn_redo.clicked.connect(self.redo)
        list_head.addWidget(self.btn_undo)
        list_head.addWidget(self.btn_redo)
        # Accion rapida siempre a la mano, encima de la lista de bloques.
        self.btn_space = QPushButton("+ Espacio")
        self.btn_space.setObjectName("Accent")
        self.btn_space.setToolTip("Agregar un bloque de espacio entre bloques")
        self.btn_space.clicked.connect(lambda: self._commit_sep(" "))
        list_head.addWidget(self.btn_space)
        right.addLayout(list_head)

        self.list = _StepList()
        # Seleccion multiple: Ctrl/Shift para elegir varios y subir/bajar/eliminar en lote.
        self.list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        # Reordenar arrastrando (alternativa a los botones Subir/Bajar).
        self.list.setDragEnabled(True)
        self.list.setDragDropMode(QAbstractItemView.InternalMove)
        self.list.setDefaultDropAction(Qt.MoveAction)
        self.list.itemDoubleClicked.connect(lambda _i: self.edit_selected())
        self.list.orderChanged.connect(self._on_list_reordered)
        right.addWidget(self.list, 1)

        controls = QHBoxLayout()
        self.btn_edit = QPushButton("Editar")
        self.btn_edit.clicked.connect(self.edit_selected)
        self.btn_dup = QPushButton("Duplicar")
        self.btn_dup.setToolTip("Duplicar los bloques seleccionados")
        self.btn_dup.clicked.connect(self.duplicate_selected)
        self.btn_del = QPushButton("Eliminar")
        self.btn_del.setObjectName("Danger")
        self.btn_del.clicked.connect(self.delete_selected)
        self.btn_up = QPushButton("Subir")
        self.btn_up.clicked.connect(lambda: self.move_selected(-1))
        self.btn_down = QPushButton("Bajar")
        self.btn_down.clicked.connect(lambda: self.move_selected(1))
        for b in (self.btn_edit, self.btn_dup, self.btn_del, self.btn_up, self.btn_down):
            controls.addWidget(b)
        controls.addStretch(1)
        right.addLayout(controls)

        root.addLayout(left, 5)
        root.addLayout(right, 6)

    def _tab_column(self):
        w = QWidget()
        form = QFormLayout(w)
        form.setContentsMargins(16, 16, 16, 16)
        form.setSpacing(10)
        self.col_combo = _editable_combo()
        self._col_combos.append(self.col_combo)
        form.addRow("Columna:", self.col_combo)

        self.col_is_num = QCheckBox("Formatear como numero")
        self.col_is_num.toggled.connect(lambda v: self.col_decimals.setEnabled(v))
        form.addRow("", self.col_is_num)

        self.col_decimals = QSpinBox()
        self.col_decimals.setRange(0, 10)
        self.col_decimals.setValue(4)
        self.col_decimals.setEnabled(False)
        form.addRow("Decimales:", self.col_decimals)

        self.btn_col = QPushButton("Agregar bloque")
        self.btn_col.setObjectName("Primary")
        self.btn_col.clicked.connect(self._add_column)
        form.addRow("", self.btn_col)
        return w

    def _tab_text(self):
        w = QWidget()
        form = QFormLayout(w)
        form.setContentsMargins(16, 16, 16, 16)
        form.setSpacing(10)
        self.txt_sep = QLineEdit()
        self.txt_sep.setPlaceholderText('Ej: " - " o "/"')
        form.addRow("Texto:", self.txt_sep)

        self.btn_txt = QPushButton("Agregar texto")
        self.btn_txt.setObjectName("Primary")
        self.btn_txt.clicked.connect(self._add_text)
        form.addRow("", self.btn_txt)
        return w

    def _tab_condition(self):
        w = QWidget()
        form = QFormLayout(w)
        form.setContentsMargins(16, 16, 16, 16)
        form.setSpacing(10)
        self.cond_col = _editable_combo()
        self._col_combos.append(self.cond_col)
        form.addRow("Columna:", self.cond_col)

        self.cond_op = QComboBox()
        self.cond_op.addItems(list(steps_domain.IF_OP_MAP.keys()))
        form.addRow("Operador:", self.cond_op)

        self.cond_val = QLineEdit()
        form.addRow("Valor a comparar:", self.cond_val)
        self.cond_true = QLineEdit()
        self.cond_true.setPlaceholderText('texto, [Columna] o valor(Columna)')
        form.addRow("Si se cumple:", self.cond_true)
        self.cond_false = QLineEdit()
        self.cond_false.setPlaceholderText('texto, [Columna] o valor(Columna)')
        form.addRow("Si no se cumple:", self.cond_false)

        self.btn_cond = QPushButton("Agregar condicion")
        self.btn_cond.setObjectName("Primary")
        self.btn_cond.clicked.connect(self._add_condition)
        form.addRow("", self.btn_cond)
        return w

    def _tab_switch(self):
        w = QWidget()
        outer = QVBoxLayout(w)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(10)
        form = QFormLayout()
        form.setSpacing(10)
        self.sw_col = _editable_combo()
        self._col_combos.append(self.sw_col)
        form.addRow("Columna:", self.sw_col)
        outer.addLayout(form)

        self.sw_cases = QTableWidget(0, 2)
        self.sw_cases.setHorizontalHeaderLabels(["Valor", "Resultado"])
        self.sw_cases.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.sw_cases.setEditTriggers(QAbstractItemView.AllEditTriggers)
        # Seleccionar y copiar (Ctrl+C / Ctrl+A / menu contextual) en formato Excel.
        enable_table_copy(self.sw_cases)
        outer.addWidget(self.sw_cases)

        case_btns = QHBoxLayout()
        btn_add_case = QPushButton("+ Caso")
        btn_add_case.clicked.connect(lambda: self.sw_cases.insertRow(self.sw_cases.rowCount()))
        btn_del_case = QPushButton("- Caso")
        btn_del_case.clicked.connect(self._remove_switch_case)
        case_btns.addWidget(btn_add_case)
        case_btns.addWidget(btn_del_case)
        case_btns.addStretch(1)
        outer.addLayout(case_btns)

        # Pegar varios casos de golpe (uno por linea). Ideal para copiar de Excel.
        bulk_lbl = QLabel("Pegar varios casos (uno por línea · admite  =>  ->  tab  |  ;  ,  : ):")
        bulk_lbl.setObjectName("Muted")
        bulk_lbl.setWordWrap(True)
        outer.addWidget(bulk_lbl)
        self.sw_bulk = QPlainTextEdit()
        self.sw_bulk.setPlaceholderText("Ej:\nA => Caliente\nB => Frío\nC,Templado")
        self.sw_bulk.setMaximumHeight(80)
        outer.addWidget(self.sw_bulk)
        self.btn_bulk = QPushButton("Agregar casos pegados")
        self.btn_bulk.setObjectName("Accent")
        self.btn_bulk.clicked.connect(self._add_bulk_cases)
        outer.addWidget(self.btn_bulk)

        form2 = QFormLayout()
        self.sw_default = QLineEdit()
        self.sw_default.setPlaceholderText("Valor por defecto (si ningun caso coincide)")
        form2.addRow("Por defecto:", self.sw_default)
        outer.addLayout(form2)

        self.btn_switch = QPushButton("Agregar switch")
        self.btn_switch.setObjectName("Primary")
        self.btn_switch.clicked.connect(self._add_switch)
        outer.addWidget(self.btn_switch)
        return w

    # ---------------------------------------------------------- validacion
    def _set_invalid(self, widget, invalid):
        """Marca/desmarca un campo como invalido (borde rojo via QSS)."""
        if widget.property("invalid") == bool(invalid):
            return
        widget.setProperty("invalid", bool(invalid))
        widget.style().unpolish(widget)
        widget.style().polish(widget)

    def _on_tab_changed(self, _index):
        """Cambiar de pestaña limpia los campos del tipo pero CONSERVA la columna
        (se comparte via _sync_columns). Si se esta EDITANDO un bloque, se conserva
        `_edit_index`: cambiar de pestaña cambia el TIPO del mismo bloque (al
        guardar se reemplaza en su lugar, no se crea uno nuevo)."""
        if self._loading:
            return   # el cambio lo provoco la carga de un bloque a editar
        self._clear_type_fields()
        self._sync_edit_labels()

    def _sync_columns(self, text, source):
        """Refleja la columna elegida en las tres pestañas (Columna/Condicion/
        Switch), para no tener que volver a escogerla al cambiar de pestaña."""
        if self._syncing_cols:
            return
        self._syncing_cols = True
        try:
            for combo in self._col_combos:
                if combo is not source and combo.currentText() != text:
                    combo.setCurrentText(text)
        finally:
            self._syncing_cols = False

    def apply_icons(self, theme):
        """(Re)tine los iconos de los botones y pestañas del constructor."""
        p = palette(theme)
        self.btn_space.setIcon(make_icon("plus", p["accent"]))
        self.btn_edit.setIcon(make_icon("edit", p["text"]))
        self.btn_dup.setIcon(make_icon("copy", p["text"]))
        self.btn_del.setIcon(make_icon("trash", "#ffffff"))
        self.btn_up.setIcon(make_icon("arrow-up", p["text"]))
        self.btn_down.setIcon(make_icon("arrow-down", p["text"]))
        self.btn_undo.setIcon(make_icon("undo", p["text"]))
        self.btn_redo.setIcon(make_icon("redo", p["text"]))
        for b in (self.btn_col, self.btn_txt, self.btn_cond, self.btn_switch):
            b.setIcon(make_icon("plus", p["accent_text"]))

    # -------------------------------------------------------------- estado
    def set_columns(self, columns):
        self.material_columns = list(columns or [])
        for combo in self._col_combos:
            current = combo.currentText()
            combo.blockSignals(True)
            combo.clear()
            combo.addItems(self.material_columns)
            combo.setCurrentText(current)
            combo.blockSignals(False)

    def set_steps(self, steps):
        self._record()
        self.steps = list(steps or [])
        self._edit_index = None
        self._refresh_list()
        self.stepsChanged.emit()

    def reset(self):
        """Vacia por completo el constructor: bloques, prefijo/sufijo, historial
        de deshacer/rehacer y estado de edicion. Usado por "Nueva descripcion"."""
        self.steps = []
        self._edit_index = None
        self._undo_stack.clear()
        self._redo_stack.clear()
        for txt in (self.txt_prefix, self.txt_suffix):
            txt.blockSignals(True)
            txt.clear()
            txt.blockSignals(False)
        self._clear_tab_fields()
        self._refresh_list()
        self._update_history_buttons()
        self.stepsChanged.emit()

    def _clear_type_fields(self):
        """Limpia los campos ESPECIFICOS del tipo de bloque (casos del switch,
        valores de la condicion, texto, decimales...) SIN tocar la columna
        elegida, que se comparte entre pestañas. Asi cada bloque nuevo parte
        limpio y no arrastra lo del anterior."""
        self.col_is_num.setChecked(False)
        self.col_decimals.setValue(4)
        self.col_decimals.setEnabled(False)
        self.txt_sep.clear()
        self.cond_op.setCurrentIndex(0)
        self.cond_val.clear()
        self.cond_true.clear()
        self.cond_false.clear()
        self.sw_cases.setRowCount(0)
        self.sw_default.clear()
        self.sw_bulk.clear()

    def _clear_tab_fields(self):
        """Reset total de las pestañas, incluida la columna. Usado solo por
        `reset()` ("Nueva descripcion")."""
        self._clear_type_fields()
        for combo in self._col_combos:
            combo.setCurrentText("")
            self._set_invalid(combo, False)

    def _refresh_list(self):
        self.list.clear()
        for i, (st, disp, _f, _d) in enumerate(self.steps):
            item = QListWidgetItem(disp)
            item.setData(Qt.UserRole, i)   # indice original, para reordenar por arrastre
            self.list.addItem(item)
        self._sync_edit_labels()

    def _on_list_reordered(self):
        """Sincroniza self.steps con el nuevo orden visual tras arrastrar un bloque."""
        order = [self.list.item(r).data(Qt.UserRole) for r in range(self.list.count())]
        if sorted(o for o in order if o is not None) != list(range(len(self.steps))):
            # Estado inconsistente (p.ej. drop raro): reconstruir desde el modelo.
            self._refresh_list()
            return
        self._record()
        self.steps = [self.steps[i] for i in order]
        self._edit_index = None
        self._refresh_list()
        self.stepsChanged.emit()

    def _sync_edit_labels(self):
        editing = self._edit_index is not None
        label = "Guardar cambios" if editing else None
        for btn, default in (
            (self.btn_col, "Agregar bloque"),
            (self.btn_txt, "Agregar texto"),
            (self.btn_cond, "Agregar condicion"),
            (self.btn_switch, "Agregar switch"),
        ):
            btn.setText(label or default)

    # ------------------------------------------------------------- commits
    def _commit(self, step):
        self._record()
        selected = self.list.currentRow()
        selected = selected if selected >= 0 else None
        idx, edit = commit_step(self.steps, step, selected_index=selected, edit_index=self._edit_index)
        self._edit_index = edit
        self._refresh_list()
        self.list.setCurrentRow(idx)
        # Tras agregar/guardar un bloque, dejar los campos del tipo limpios para
        # el siguiente (la columna elegida se conserva por comodidad).
        self._clear_type_fields()
        self.stepsChanged.emit()

    def _make_step(self, step_type, data):
        display = steps_domain.build_step_display(step_type, data)
        return (step_type, display, "", data)

    def _add_column(self):
        col = self.col_combo.currentText().strip()
        if not col:
            self._set_invalid(self.col_combo, True)
            return
        self._set_invalid(self.col_combo, False)
        data = {
            "col": col,
            "is_num": self.col_is_num.isChecked(),
            "decimals": self.col_decimals.value(),
        }
        self._commit(self._make_step("COL", data))

    def _add_text(self):
        self._commit_sep(self.txt_sep.text())

    def _commit_sep(self, text):
        self._commit(self._make_step("SEP", {"text": str(text)}))

    def _add_condition(self):
        col = self.cond_col.currentText().strip()
        if not col:
            self._set_invalid(self.cond_col, True)
            return
        self._set_invalid(self.cond_col, False)
        op_label = self.cond_op.currentText()
        op = steps_domain.IF_OP_MAP.get(op_label, "=")
        data = {
            "col": col,
            "op": op,
            "op_label": op_label,
            "val": self.cond_val.text(),
            "true": self.cond_true.text(),
            "false": self.cond_false.text(),
        }
        self._commit(self._make_step("COND", data))

    def _add_switch(self):
        col = self.sw_col.currentText().strip()
        if not col:
            self._set_invalid(self.sw_col, True)
            return
        self._set_invalid(self.sw_col, False)
        data = {"col": col, "cases": self._read_switch_cases(), "default": self.sw_default.text()}
        self._commit(self._make_step("SWITCH", data))

    def _read_switch_cases(self):
        """Lee la tabla de casos del Switch como lista de pares (valor, resultado)."""
        cases = []
        for r in range(self.sw_cases.rowCount()):
            v_item = self.sw_cases.item(r, 0)
            res_item = self.sw_cases.item(r, 1)
            v = v_item.text().strip() if v_item else ""
            res = res_item.text().strip() if res_item else ""
            if v:
                cases.append((v, res))
        return cases

    def _fill_switch_cases(self, cases):
        self.sw_cases.setRowCount(0)
        for v, res in cases:
            r = self.sw_cases.rowCount()
            self.sw_cases.insertRow(r)
            self.sw_cases.setItem(r, 0, QTableWidgetItem(str(v)))
            self.sw_cases.setItem(r, 1, QTableWidgetItem(str(res)))

    def _add_bulk_cases(self):
        """Agrega/actualiza varios casos desde el textbox multilinea (pegado)."""
        raw = self.sw_bulk.toPlainText().strip()
        if not raw:
            return
        pairs, bad = steps_domain.parse_switch_cases_text(raw)
        if pairs:
            merged = steps_domain.merge_switch_cases(self._read_switch_cases(), pairs)
            self._fill_switch_cases(merged)
        self.sw_bulk.clear()
        if bad:
            QMessageBox.warning(
                self, "Casos no interpretados",
                "Estas líneas no se pudieron leer (valor vacío):\n\n" + "\n".join(bad[:20])
                + ("\n..." if len(bad) > 20 else ""),
            )
        elif pairs:
            QMessageBox.information(self, "Switch", f"Se agregaron/actualizaron {len(pairs)} casos.")

    def _remove_switch_case(self):
        r = self.sw_cases.currentRow()
        if r >= 0:
            self.sw_cases.removeRow(r)

    # -------------------------------------------------------- editar/mover
    def _selected_rows(self):
        """Filas seleccionadas (soporta multi-seleccion), ordenadas ascendente."""
        return sorted(ix.row() for ix in self.list.selectedIndexes())

    def _reselect(self, rows):
        """Restaura la seleccion de un grupo de filas tras un refresco."""
        self.list.clearSelection()
        for r in rows:
            item = self.list.item(r)
            if item is not None:
                item.setSelected(True)
        if rows:
            # deja el foco en la ultima sin alterar la seleccion multiple
            self.list.setCurrentRow(rows[-1], QItemSelectionModel.NoUpdate)

    def edit_selected(self):
        rows = self._selected_rows()
        if len(rows) != 1:
            return   # editar aplica a un solo bloque
        idx = rows[0]
        step_type, _disp, _f, data = self.steps[idx]
        self._edit_index = idx
        self._load_into_tab(step_type, data or {})
        self._sync_edit_labels()

    def _load_into_tab(self, step_type, data):
        # _loading evita que _on_tab_changed limpie lo que estamos cargando.
        self._loading = True
        try:
            if step_type == "COL":
                self.tabs.setCurrentIndex(0)
                self.col_combo.setCurrentText(data.get("col", ""))
                self.col_is_num.setChecked(bool(data.get("is_num", False)))
                self.col_decimals.setValue(int(data.get("decimals", 4) or 0))
            elif step_type == "SEP":
                self.tabs.setCurrentIndex(1)
                self.txt_sep.setText(data.get("text", ""))
            elif step_type == "COND":
                self.tabs.setCurrentIndex(2)
                self.cond_col.setCurrentText(data.get("col", ""))
                self.cond_op.setCurrentText(data.get("op_label", "Igual a"))
                self.cond_val.setText(data.get("val", ""))
                self.cond_true.setText(data.get("true", ""))
                self.cond_false.setText(data.get("false", ""))
            elif step_type == "SWITCH":
                self.tabs.setCurrentIndex(3)
                self.sw_col.setCurrentText(data.get("col", ""))
                cases = list(data.get("cases", []) or [])
                self.sw_cases.setRowCount(0)
                for v, res in cases:
                    r = self.sw_cases.rowCount()
                    self.sw_cases.insertRow(r)
                    self.sw_cases.setItem(r, 0, QTableWidgetItem(str(v)))
                    self.sw_cases.setItem(r, 1, QTableWidgetItem(str(res)))
                self.sw_default.setText(data.get("default", ""))
        finally:
            self._loading = False

    def delete_selected(self):
        rows = self._selected_rows()
        if not rows:
            return
        self._record()
        for r in reversed(rows):           # de mayor a menor para no correr indices
            del self.steps[r]
        self._edit_index = None
        self._refresh_list()
        self.stepsChanged.emit()

    def duplicate_selected(self):
        """Duplica los bloques seleccionados, insertando las copias tras el ultimo."""
        rows = self._selected_rows()
        if not rows:
            return
        self._record()
        clones = [copy.deepcopy(self.steps[r]) for r in rows]
        insert_at = rows[-1] + 1
        for offset, clone in enumerate(clones):
            self.steps.insert(insert_at + offset, clone)
        self._edit_index = None
        self._refresh_list()
        self._reselect(list(range(insert_at, insert_at + len(clones))))
        self.stepsChanged.emit()

    def move_selected(self, delta):
        rows = self._selected_rows()
        if not rows:
            return
        if delta < 0:
            if rows[0] <= 0:               # ya hay un seleccionado arriba del todo
                return
            self._record()
            for r in rows:
                self.steps[r - 1], self.steps[r] = self.steps[r], self.steps[r - 1]
            new_rows = [r - 1 for r in rows]
        else:
            if rows[-1] >= len(self.steps) - 1:   # ya hay uno hasta abajo
                return
            self._record()
            for r in reversed(rows):
                self.steps[r + 1], self.steps[r] = self.steps[r], self.steps[r + 1]
            new_rows = [r + 1 for r in rows]
        self._edit_index = None
        self._refresh_list()
        self._reselect(new_rows)
        self.stepsChanged.emit()

    # ------------------------------------------------------ deshacer/rehacer
    def _record(self):
        """Guarda el estado actual de los bloques en la pila de deshacer."""
        self._undo_stack.append(copy.deepcopy(self.steps))
        if len(self._undo_stack) > 50:
            self._undo_stack.pop(0)
        self._redo_stack.clear()
        self._update_history_buttons()

    def undo(self):
        if not self._undo_stack:
            return
        self._redo_stack.append(copy.deepcopy(self.steps))
        self.steps = self._undo_stack.pop()
        self._edit_index = None
        self._refresh_list()
        self._update_history_buttons()
        self.stepsChanged.emit()

    def redo(self):
        if not self._redo_stack:
            return
        self._undo_stack.append(copy.deepcopy(self.steps))
        self.steps = self._redo_stack.pop()
        self._edit_index = None
        self._refresh_list()
        self._update_history_buttons()
        self.stepsChanged.emit()

    def _update_history_buttons(self):
        if hasattr(self, "btn_undo"):
            self.btn_undo.setEnabled(bool(self._undo_stack))
            self.btn_redo.setEnabled(bool(self._redo_stack))
