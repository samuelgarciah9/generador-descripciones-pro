"""Smoke test de integracion de la UI Qt (headless con plataforma offscreen).

Se salta si PySide6 no esta instalado. Ejercita el flujo real: cargar material,
generar bloques por defecto, procesar en el QThread y volcar a la tabla.
"""

import os

import pytest

pytest.importorskip("PySide6")

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402
from PySide6.QtCore import Qt, QEventLoop, QTimer  # noqa: E402

from app.ui_qt.main_window import MainWindow, OUTPUT_COL, LEN_COL  # noqa: E402


@pytest.fixture(scope="module")
def app():
    instance = QApplication.instance() or QApplication([])
    yield instance


def _write_csv(tmp_path):
    p = tmp_path / "material.csv"
    p.write_text(
        "Numero_Producto_Antiguo;Marca;Medida\n"
        "A1;Acme;10\n"
        "A2;Globex;20\n",
        encoding="utf-8",
    )
    return str(p)


def _pump_until(app, predicate, timeout_ms=4000):
    loop = QEventLoop()
    timer = QTimer()
    timer.setInterval(20)
    timer.timeout.connect(lambda: loop.quit() if predicate() else None)
    timer.start()
    QTimer.singleShot(timeout_ms, loop.quit)
    loop.exec()
    timer.stop()


def test_load_and_process(app, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog

    csv_path = _write_csv(tmp_path)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (csv_path, "")))

    win = MainWindow()
    win.load_material()

    # ancla por defecto presente y bloques generados desde las columnas posteriores
    assert win.cmb_anchor.currentText() == "Numero_Producto_Antiguo"
    assert [s[0] for s in win.builder.steps] == ["COL", "COL"]  # Marca, Medida

    # esperar a que termine el procesamiento en segundo plano
    _pump_until(app, lambda: win._thread is None and getattr(win, "processed_rows", None))

    processed = win.processed_rows
    assert len(processed) == 2
    assert processed[0][OUTPUT_COL] == "Acme10"
    assert processed[1][OUTPUT_COL] == "Globex20"

    # la tabla refleja los resultados
    assert win.model.rowCount() == 2
    cols = [win.model.headerData(c, Qt.Horizontal) for c in range(win.model.columnCount())]
    assert OUTPUT_COL in cols


def test_new_description_resets_everything(app, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog, QMessageBox

    csv_path = _write_csv(tmp_path)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (csv_path, "")))

    win = MainWindow()
    win.load_material()
    _pump_until(app, lambda: win._thread is None and getattr(win, "processed_rows", None))
    win.txt_prefix.setText("PRE ")
    win.txt_suffix.setText(" POST")
    win.builder.col_combo.setCurrentText("Marca")

    assert win.rows and win.builder.steps and win.model.rowCount() > 0

    # "No guardar": procede a resetear sin exportar
    monkeypatch.setattr(MainWindow, "_ask_save_before", lambda self, title: QMessageBox.Discard)
    win.new_description()

    assert win.rows == []
    assert win.headers == []
    assert win.builder.steps == []
    assert win.builder.col_combo.currentText() == "" and win.builder.cond_col.currentText() == ""
    assert win.builder._undo_stack == [] and win.builder._redo_stack == []
    assert win.txt_prefix.text() == "" and win.txt_suffix.text() == ""
    assert win.model.rowCount() == 0
    assert win.processed_rows is None
    assert win.cmb_anchor.currentText() == "Numero_Producto_Antiguo"
    assert not win.results_card.isVisible()

    # "Cancelar" NO debe borrar nada
    win.load_material()
    _pump_until(app, lambda: win._thread is None and win.builder.steps)
    monkeypatch.setattr(MainWindow, "_ask_save_before", lambda self, title: QMessageBox.Cancel)
    win.new_description()
    assert win.rows and win.builder.steps


def test_new_description_offers_to_save_config(app, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog, QMessageBox
    from app.services.config_io import load_description_config

    csv_path = _write_csv(tmp_path)
    cfg_path = str(tmp_path / "config.json")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (csv_path, "")))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (cfg_path, "")))
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a, **k: None))

    win = MainWindow()
    win.load_material()
    _pump_until(app, lambda: win._thread is None and win.builder.steps)

    # "Guardar": exporta la config al .json y luego resetea
    monkeypatch.setattr(MainWindow, "_ask_save_before", lambda self, title: QMessageBox.Save)
    win.new_description()

    assert os.path.exists(cfg_path)           # se guardo el trabajo
    payload = load_description_config(cfg_path)
    assert payload.get("steps")               # con bloques dentro
    assert win.builder.steps == []            # y se reseteo


def test_close_offers_to_save_and_can_cancel(app, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog, QMessageBox
    from PySide6.QtGui import QCloseEvent

    csv_path = _write_csv(tmp_path)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (csv_path, "")))

    win = MainWindow()
    win.load_material()
    _pump_until(app, lambda: win._thread is None and win.builder.steps)

    # Cancelar el cierre: el evento se ignora (la app sigue abierta)
    monkeypatch.setattr(MainWindow, "_ask_save_before", lambda self, title: QMessageBox.Cancel)
    ev = QCloseEvent()
    win.closeEvent(ev)
    assert not ev.isAccepted()

    # No guardar: el cierre procede
    monkeypatch.setattr(MainWindow, "_ask_save_before", lambda self, title: QMessageBox.Discard)
    ev2 = QCloseEvent()
    win.closeEvent(ev2)
    assert ev2.isAccepted()


def test_formula_roundtrip_through_builder(app, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog

    csv_path = _write_csv(tmp_path)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (csv_path, "")))
    win = MainWindow()
    win.load_material()
    _pump_until(app, lambda: win._thread is None)

    from app.services.excel_formula_importer import steps_to_formula, parse_formula_to_steps
    formula, warnings = steps_to_formula(win.builder.steps)
    assert warnings == []
    reparsed, _ = parse_formula_to_steps(formula)
    assert [s[0] for s in reparsed] == ["COL", "COL"]


def test_rows_model_flags_over_limit(app):
    from app.ui_qt.models import RowsModel, LenFilterProxy

    model = RowsModel()
    model.set_limit("Descripcion_Generada", 40)
    rows = [
        {"A": "1", "Descripcion_Generada": "corta"},
        {"A": "2", "Descripcion_Generada": "D" * 45},   # excede
        {"A": "3", "Descripcion_Generada": "E" * 40},   # justo en el limite, NO excede
    ]
    model.set_data(rows, ["A", "Descripcion_Generada"])
    assert model.over_count() == 1
    assert model.is_over_row(1) and not model.is_over_row(0) and not model.is_over_row(2)

    proxy = LenFilterProxy()
    proxy.setSourceModel(model)
    proxy.setFilterKeyColumn(-1)
    assert proxy.rowCount() == 3
    proxy.set_only_problems(True)
    assert proxy.rowCount() == 1


def test_rows_model_length_column_and_duplicates(app):
    from app.ui_qt.models import RowsModel

    model = RowsModel()
    model.set_limit("Descripcion_Generada", 40)
    model.set_length_col("Longitud")
    rows = [
        {"A": "1", "Descripcion_Generada": "abc"},        # 3
        {"A": "2", "Descripcion_Generada": "abc"},        # 3, duplicada de la 1
        {"A": "3", "Descripcion_Generada": "unica"},      # 5
    ]
    model.set_data(rows, ["A", "Descripcion_Generada", "Longitud"])

    # columna virtual de longitud
    len_idx = model.index(0, 2)
    assert model.data(len_idx, Qt.DisplayRole) == "3"
    assert model.data(len_idx, Qt.UserRole) == 3          # entero para ordenar numerico

    # duplicados: filas 0 y 1 comparten descripcion
    assert model.dup_count() == 2
    assert model.is_dup_row(0) and model.is_dup_row(1) and not model.is_dup_row(2)


def test_builder_duplicate_and_undo_redo(app):
    from app.ui_qt.step_builder import StepBuilderPanel

    panel = StepBuilderPanel()
    mk = lambda t: (t, t, "", {"col": t})
    panel.set_steps([mk("A"), mk("B")])

    # duplicar B -> A, B, B
    panel.list.item(1).setSelected(True)
    panel.duplicate_selected()
    assert [s[0] for s in panel.steps] == ["A", "B", "B"]

    panel.undo()
    assert [s[0] for s in panel.steps] == ["A", "B"]
    panel.redo()
    assert [s[0] for s in panel.steps] == ["A", "B", "B"]


def test_builder_multiselect_move_and_delete(app):
    from app.ui_qt.step_builder import StepBuilderPanel

    panel = StepBuilderPanel()
    mk = lambda t: (t, t, "", {"col": t})
    panel.set_steps([mk("A"), mk("B"), mk("C"), mk("D")])

    # seleccionar B y C y subirlos en bloque
    panel.list.item(1).setSelected(True)
    panel.list.item(2).setSelected(True)
    panel.move_selected(-1)
    assert [s[0] for s in panel.steps] == ["B", "C", "A", "D"]
    assert panel._selected_rows() == [0, 1]   # se conserva la seleccion movida

    # seleccionar dos no contiguos y eliminarlos a la vez
    panel.list.clearSelection()
    panel.list.item(0).setSelected(True)
    panel.list.item(3).setSelected(True)
    panel.delete_selected()
    assert [s[0] for s in panel.steps] == ["C", "A"]


def test_builder_drag_reorder_syncs_steps(app):
    from app.ui_qt.step_builder import StepBuilderPanel

    panel = StepBuilderPanel()
    mk = lambda t: (t, t, "", {"col": t})
    panel.set_steps([mk("A"), mk("B"), mk("C")])

    # Simular el resultado de arrastrar el bloque C al inicio: el widget queda
    # con el nuevo orden visual pero cada item conserva su UserRole original.
    item = panel.list.takeItem(2)
    panel.list.insertItem(0, item)
    panel._on_list_reordered()

    assert [s[0] for s in panel.steps] == ["C", "A", "B"]
    # deshacer restaura el orden previo al arrastre
    panel.undo()
    assert [s[0] for s in panel.steps] == ["A", "B", "C"]


def test_builder_column_shared_across_tabs(app):
    from app.ui_qt.step_builder import StepBuilderPanel

    panel = StepBuilderPanel()
    panel.set_columns(["Marca", "Medida"])

    # elegir columna en la pestaña Columna se refleja en las demas
    panel.tabs.setCurrentIndex(0)
    panel.col_combo.setCurrentText("Medida")
    assert panel.cond_col.currentText() == "Medida"
    assert panel.sw_col.currentText() == "Medida"

    # y al navegar a otra pestaña la columna se conserva
    panel.tabs.setCurrentIndex(2)
    assert panel.cond_col.currentText() == "Medida"


def test_builder_type_fields_cleared_keeping_column(app):
    from app.ui_qt.step_builder import StepBuilderPanel

    panel = StepBuilderPanel()
    panel.set_columns(["Marca", "Medida"])

    # armar casos en Switch
    panel.tabs.setCurrentIndex(3)
    panel.sw_col.setCurrentText("Marca")
    panel._fill_switch_cases([("A", "X"), ("B", "Y")])
    panel.sw_default.setText("otro")
    assert panel._read_switch_cases() == [("A", "X"), ("B", "Y")]

    # cambiar de pestaña y volver: los casos se limpian, la columna se conserva
    panel.tabs.setCurrentIndex(0)
    panel.tabs.setCurrentIndex(3)
    assert panel._read_switch_cases() == []
    assert panel.sw_default.text() == ""
    assert panel.sw_col.currentText() == "Marca"   # columna compartida intacta


def test_builder_switch_cases_cleared_after_commit(app):
    from app.ui_qt.step_builder import StepBuilderPanel

    panel = StepBuilderPanel()
    panel.set_columns(["Marca"])
    panel.tabs.setCurrentIndex(3)
    panel.sw_col.setCurrentText("Marca")
    panel._fill_switch_cases([("A", "X")])

    panel._add_switch()
    # el bloque se agrego con sus casos, pero la tabla queda limpia para el siguiente
    switch_steps = [s for s in panel.steps if s[0] == "SWITCH"]
    assert switch_steps and switch_steps[0][3]["cases"] == [("A", "X")]
    assert panel._read_switch_cases() == []
    assert panel.sw_col.currentText() == "Marca"   # la columna sigue disponible


def test_builder_edit_loads_column_and_persists(app):
    from app.ui_qt.step_builder import StepBuilderPanel

    panel = StepBuilderPanel()
    panel.set_columns(["Marca", "Medida"])
    panel.set_steps([("COL", "[Marca]", "", {"col": "Marca"})])

    # editar el bloque: carga su columna real
    panel.list.item(0).setSelected(True)
    panel.edit_selected()
    assert panel.tabs.currentIndex() == 0
    assert panel.col_combo.currentText() == "Marca"
    assert panel._edit_index == 0

    # cambiar de pestaña durante la edicion CONSERVA la edicion (para cambiar de
    # tipo) y la columna compartida sigue disponible
    panel.tabs.setCurrentIndex(1)
    assert panel._edit_index == 0
    assert panel.cond_col.currentText() == "Marca"


def test_builder_edit_change_type_replaces_block(app):
    from app.ui_qt.step_builder import StepBuilderPanel

    panel = StepBuilderPanel()
    panel.set_columns(["Marca", "Medida"])
    panel.set_steps([
        ("SEP", " - ", "", {"text": " - "}),
        ("COL", "[Marca]", "", {"col": "Marca"}),
    ])

    # editar el segundo bloque (COL)
    panel.list.item(1).setSelected(True)
    panel.edit_selected()
    assert panel._edit_index == 1

    # cambiar a Switch para convertir ESE bloque (no crear uno nuevo)
    panel.tabs.setCurrentIndex(3)
    assert panel._edit_index == 1        # sigue editando el mismo bloque
    panel.sw_col.setCurrentText("Marca")
    panel._fill_switch_cases([("A", "X")])
    panel._add_switch()                  # boton "Guardar cambios"

    # siguen siendo 2 bloques; el segundo cambio de tipo COL -> SWITCH en su lugar
    assert len(panel.steps) == 2
    assert panel.steps[0][0] == "SEP"
    assert panel.steps[1][0] == "SWITCH"
    assert panel.steps[1][3]["col"] == "Marca"


def test_results_table_copy_all_and_selection(app):
    from PySide6.QtWidgets import QTableView, QApplication
    from app.ui_qt.models import RowsModel
    from app.ui_qt.table_copy import copy_all, copy_selection, enable_table_copy

    model = RowsModel()
    model.set_data([{"A": "1", "B": "x"}, {"A": "2", "B": "y"}], ["A", "B"])
    view = QTableView()
    view.setModel(model)
    enable_table_copy(view)

    # copiar todo incluye los encabezados
    copy_all(view)
    assert QApplication.clipboard().text() == "A\tB\n1\tx\n2\ty"

    # copiar la seleccion (sin encabezados)
    view.selectAll()
    copy_selection(view)
    assert QApplication.clipboard().text() == "1\tx\n2\ty"


def test_switch_table_copy(app):
    from PySide6.QtWidgets import QApplication
    from app.ui_qt.step_builder import StepBuilderPanel
    from app.ui_qt.table_copy import copy_all

    panel = StepBuilderPanel()
    panel._fill_switch_cases([("A", "Caliente"), ("B", "Frio")])
    copy_all(panel.sw_cases)
    assert QApplication.clipboard().text() == "Valor\tResultado\nA\tCaliente\nB\tFrio"


def test_switch_bulk_paste(app, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from app.ui_qt.step_builder import StepBuilderPanel

    # los dialogos de feedback no deben bloquear el test
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a, **k: None))
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: None))

    panel = StepBuilderPanel()
    panel.sw_col.setCurrentText("Marca")
    # una repetida (B) debe deduplicar quedandose con el ultimo resultado
    panel.sw_bulk.setPlainText("A => Caliente\nB => Frio\nB => Frio2\nC,Templado")
    panel._add_bulk_cases()
    assert panel._read_switch_cases() == [("A", "Caliente"), ("B", "Frio2"), ("C", "Templado")]
    assert panel.sw_bulk.toPlainText() == ""   # el textbox se limpia tras agregar

    # y el bloque SWITCH se arma con esos casos
    panel._add_switch()
    switch_steps = [s for s in panel.steps if s[0] == "SWITCH"]
    assert switch_steps and switch_steps[0][3]["cases"] == [("A", "Caliente"), ("B", "Frio2"), ("C", "Templado")]


def test_export_matches_input_plus_description_and_length(app, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog, QMessageBox
    from openpyxl import load_workbook

    csv_path = _write_csv(tmp_path)
    out_path = str(tmp_path / "salida.xlsx")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (csv_path, "")))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (out_path, "")))
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a, **k: None))

    win = MainWindow()
    win.load_material()
    _pump_until(app, lambda: win._thread is None and getattr(win, "processed_rows", None))
    win.export_excel()

    wb = load_workbook(out_path)
    ws = wb.active
    header = [c.value for c in ws[1]]
    # mismo orden que el archivo de entrada + descripcion + longitud al final
    assert header == win.headers + [OUTPUT_COL, LEN_COL]

    row2 = [c.value for c in ws[2]]
    desc = row2[header.index(OUTPUT_COL)]
    length = row2[header.index(LEN_COL)]
    assert length == len(str(desc))
