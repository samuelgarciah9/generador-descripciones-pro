"""Ventana principal de la migracion a PySide6.

Reescribe solo la capa visual: toda la logica proviene de los servicios y el
dominio ya existentes (processor, steps, config_io, excel_formula_importer,
material_loader, excel_exporter, step_editor).
"""

from pathlib import Path

from PySide6.QtCore import Qt, QThread, QSize
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QSizePolicy,
    QLabel, QLineEdit, QComboBox, QPushButton, QTableView, QFileDialog,
    QMessageBox, QHeaderView, QFrame, QDialog, QPlainTextEdit, QProgressBar,
    QCheckBox,
)

from app.services.material_loader import read_material_file
from app.services.excel_exporter import export_rows_to_excel
from app.services.config_io import (
    save_description_config, load_description_config,
    build_config_payload, parse_config_payload,
)
from app.services.excel_formula_importer import parse_formula_to_steps, steps_to_formula
from app.domain import steps as steps_domain

from app.ui_qt.style import apply_shadow, apply_hybrid_theme, palette, TABLE_ROW_H
from app.ui_qt.models import RowsModel, ProcessWorker, LenFilterProxy
from app.ui_qt.step_builder import StepBuilderPanel
from app.ui_qt.icons import make_icon
from app.ui_qt.table_copy import enable_table_copy


DEFAULT_ANCHOR = "Numero_Producto_Antiguo"
OUTPUT_COL = "Descripcion_Generada"
LEN_COL = "Longitud"
DESC_LIMIT = 40   # longitud maxima deseada para la descripcion generada


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Generador de Descripciones Pro")
        self.resize(1320, 960)
        self.setMinimumSize(1080, 720)
        self.theme = "light"

        self.headers = []
        self.rows = []
        self.material_source_path = ""
        self._thread = None
        self._worker = None
        self._pending = False

        self._build_menu()
        self._build_ui()
        self._update_actions()
        apply_hybrid_theme(self, self.theme)
        self._apply_icons()
        self._apply_highlight_colors()

    # ----------------------------------------------------------------- menu
    def _build_menu(self):
        m = self.menuBar().addMenu("&Archivo")

        act_new = QAction("Nueva descripcion", self)
        act_new.setShortcut("Ctrl+N")
        act_new.triggered.connect(self.new_description)
        m.addAction(act_new)
        m.addSeparator()

        act_load = QAction("Cargar material...", self)
        act_load.setShortcut("Ctrl+O")
        act_load.triggered.connect(self.load_material)
        m.addAction(act_load)
        m.addSeparator()

        act_imp_cfg = QAction("Cargar configuracion...", self)
        act_imp_cfg.triggered.connect(self.import_config)
        act_exp_cfg = QAction("Guardar configuracion...", self)
        act_exp_cfg.triggered.connect(self.export_config)
        m.addAction(act_imp_cfg)
        m.addAction(act_exp_cfg)
        m.addSeparator()

        act_imp_f = QAction("Cargar formula Excel...", self)
        act_imp_f.triggered.connect(self.import_formula)
        act_exp_f = QAction("Guardar formula Excel...", self)
        act_exp_f.triggered.connect(self.export_formula)
        m.addAction(act_imp_f)
        m.addAction(act_exp_f)
        m.addSeparator()

        act_xlsx = QAction("Guardar resultados en Excel...", self)
        act_xlsx.triggered.connect(self.export_excel)
        m.addAction(act_xlsx)
        m.addSeparator()

        act_quit = QAction("Salir", self)
        act_quit.setShortcut("Ctrl+Q")
        act_quit.triggered.connect(self.close)
        m.addAction(act_quit)

    # ------------------------------------------------------------------- ui
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(16)

        root.addLayout(self._build_header())
        root.addWidget(self._build_toolbar())

        # Cuerpo: el constructor de bloques es el area principal (izquierda);
        # los resultados son un cajon plegable a la derecha, OCULTO de inicio.
        # El boton-flecha lo despliega para consultar y lo oculta para seguir
        # armando la descripcion.
        body = QHBoxLayout()
        body.setSpacing(12)
        body.addWidget(self._build_blocks(), 3)

        self.btn_toggle_results = QPushButton()
        self.btn_toggle_results.setObjectName("Handle")
        self.btn_toggle_results.setToolTip("Mostrar resultados")
        self.btn_toggle_results.setCursor(Qt.PointingHandCursor)
        self.btn_toggle_results.setFixedWidth(28)
        self.btn_toggle_results.setIconSize(QSize(18, 18))
        self.btn_toggle_results.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)
        self.btn_toggle_results.clicked.connect(self.toggle_results)
        body.addWidget(self.btn_toggle_results)

        self.results_card = self._build_results()
        self.results_card.setVisible(False)   # oculto de primera instancia
        body.addWidget(self.results_card, 2)

        root.addLayout(body, 1)

    def _set_results_visible(self, show):
        self.results_card.setVisible(show)
        self.btn_toggle_results.setToolTip("Ocultar resultados" if show else "Mostrar resultados")
        self._refresh_handle_icon()

    def _refresh_handle_icon(self):
        show = self.results_card.isVisible()
        name = "chevron-right" if show else "chevron-left"
        self.btn_toggle_results.setIcon(make_icon(name, palette(self.theme)["accent"]))

    def toggle_results(self):
        self._set_results_visible(not self.results_card.isVisible())

    def _build_header(self):
        row = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(2)
        title = QLabel("Generador de Descripciones Pro")
        title.setObjectName("Title")
        subtitle = QLabel("Arma descripciones de materiales a partir de columnas, condiciones y reglas.")
        subtitle.setObjectName("Subtitle")
        titles.addWidget(title)
        titles.addWidget(subtitle)
        row.addLayout(titles)
        row.addStretch(1)

        self.btn_new = QPushButton("Nueva descripcion")
        self.btn_new.setObjectName("Ghost")
        self.btn_new.setToolTip("Empezar una descripcion desde cero (Ctrl+N)")
        self.btn_new.setCursor(Qt.PointingHandCursor)
        self.btn_new.clicked.connect(self.new_description)
        row.addWidget(self.btn_new, 0, Qt.AlignTop)

        self.btn_theme = QPushButton("Modo oscuro")
        self.btn_theme.setObjectName("Ghost")
        self.btn_theme.setCursor(Qt.PointingHandCursor)
        self.btn_theme.clicked.connect(self.toggle_theme)
        row.addWidget(self.btn_theme, 0, Qt.AlignTop)
        return row

    def toggle_theme(self):
        self.theme = "dark" if self.theme == "light" else "light"
        apply_hybrid_theme(self, self.theme)
        self.btn_theme.setText("Modo claro" if self.theme == "dark" else "Modo oscuro")
        self._apply_icons()
        self._apply_highlight_colors()

    def _apply_icons(self):
        """(Re)tine los iconos SVG segun el tema activo. Los CTA con fondo de
        color llevan el mismo tinte que su texto para contrastar."""
        p = palette(self.theme)
        self.btn_new.setIcon(make_icon("plus", p["muted"]))
        self.btn_load.setIcon(make_icon("folder", p["text"]))
        self.btn_process.setIcon(make_icon("play", p["accent_text"]))
        self.btn_export.setIcon(make_icon("download", "#ffffff"))
        self.btn_theme.setIcon(make_icon("sun" if self.theme == "dark" else "moon", p["muted"]))
        self._refresh_handle_icon()
        self.builder.apply_icons(self.theme)

    def _build_toolbar(self):
        # Acciones "de una sola vez" (cargar, ancla, procesar) + filtro.
        # Suben a una barra para no competir en protagonismo con los bloques.
        bar = QFrame()
        bar.setObjectName("Card")
        row = QHBoxLayout(bar)
        row.setContentsMargins(14, 10, 14, 10)
        row.setSpacing(10)

        self.btn_load = QPushButton("Cargar material...")
        self.btn_load.clicked.connect(self.load_material)
        row.addWidget(self.btn_load)

        self.lbl_status = QLabel("Sin material cargado")
        self.lbl_status.setObjectName("Muted")
        row.addWidget(self.lbl_status)

        row.addSpacing(12)
        lbl_anchor = QLabel("Ancla:")
        lbl_anchor.setObjectName("Muted")
        row.addWidget(lbl_anchor)
        self.cmb_anchor = QComboBox()
        self.cmb_anchor.setEditable(True)
        self.cmb_anchor.addItem(DEFAULT_ANCHOR)
        self.cmb_anchor.setMinimumWidth(240)
        self.cmb_anchor.currentTextChanged.connect(lambda _t: self._request_process(False))
        row.addWidget(self.cmb_anchor)

        self.btn_process = QPushButton("Procesar materiales")
        self.btn_process.setObjectName("Primary")
        self.btn_process.clicked.connect(lambda: self._request_process(True))
        row.addWidget(self.btn_process)

        # Barra de progreso real del procesamiento (oculta cuando no hay trabajo).
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedWidth(160)
        self.progress.setVisible(False)
        row.addWidget(self.progress)

        row.addStretch(1)

        # CTA final siempre visible (aunque el cajon de resultados este oculto).
        self.btn_export = QPushButton("Guardar en Excel")
        self.btn_export.setObjectName("Success")
        self.btn_export.clicked.connect(self.export_excel)
        row.addWidget(self.btn_export)
        return bar

    def _build_blocks(self):
        # Panel protagonista (derecha): donde el usuario construye y edita.
        card = QFrame()
        card.setObjectName("Card")
        apply_shadow(card, self.theme)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(18, 18, 18, 18)
        lay.setSpacing(12)

        header = QLabel("Constructor de bloques")
        header.setObjectName("Section")
        lay.addWidget(header)

        self.builder = StepBuilderPanel()
        self.builder.stepsChanged.connect(lambda: self._request_process(False))
        # Prefijo/sufijo viven ahora dentro del builder (columna izquierda);
        # apuntamos las referencias para procesar/exportar/importar sin cambios.
        self.txt_prefix = self.builder.txt_prefix
        self.txt_suffix = self.builder.txt_suffix
        lay.addWidget(self.builder, 1)
        return card

    def _build_results(self):
        # Panel izquierdo: verificacion de la salida generada.
        card = QFrame()
        card.setObjectName("Card")
        apply_shadow(card, self.theme)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(18, 18, 18, 18)
        lay.setSpacing(12)

        # Encabezado del cajon: titulo + indicador de excedidos + filtros.
        head_row = QHBoxLayout()
        header = QLabel("Resultados")
        header.setObjectName("Section")
        head_row.addWidget(header)
        self.lbl_over = QLabel("")
        self.lbl_over.setObjectName("Warning")
        self.lbl_over.setToolTip(
            f"Descripciones que superan {DESC_LIMIT} caracteres o que estan duplicadas"
        )
        head_row.addWidget(self.lbl_over)
        head_row.addStretch(1)
        self.chk_only_over = QCheckBox("Solo con problemas")
        self.chk_only_over.setToolTip(f"Mostrar solo descripciones > {DESC_LIMIT} o duplicadas")
        self.chk_only_over.toggled.connect(self._on_only_over_toggled)
        head_row.addWidget(self.chk_only_over)
        self.txt_filter = QLineEdit()
        self.txt_filter.setPlaceholderText("Filtrar en la tabla...")
        self.txt_filter.setMinimumWidth(180)
        self.txt_filter.textChanged.connect(self._on_filter_changed)
        head_row.addWidget(self.txt_filter)
        lay.addLayout(head_row)

        self.model = RowsModel()
        self.model.set_limit(OUTPUT_COL, DESC_LIMIT)
        self.model.set_length_col(LEN_COL)
        self.proxy = LenFilterProxy()
        self.proxy.setSourceModel(self.model)
        self.proxy.setFilterKeyColumn(-1)
        self.proxy.setFilterCaseSensitivity(Qt.CaseInsensitive)
        self.proxy.setSortRole(Qt.UserRole)   # ordena la columna Longitud de forma numerica

        self.table = QTableView()
        self.table.setModel(self.proxy)
        self.table.setSortingEnabled(True)
        self.table.setAlternatingRowColors(False)   # sin gris alterno; solo el resaltado de problemas
        self.table.setSelectionBehavior(QTableView.SelectRows)
        self.table.horizontalHeader().setStretchLastSection(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.table.horizontalHeader().setHighlightSections(False)
        self.table.verticalHeader().setDefaultSectionSize(TABLE_ROW_H)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(True)
        # Seleccionar y copiar (Ctrl+C / Ctrl+A / menu contextual) en formato Excel.
        enable_table_copy(self.table)
        lay.addWidget(self.table, 1)
        return card

    # --------------------------------------------------------- ancla/pasos
    def _resolve_anchor_index(self, anchor):
        for i, h in enumerate(self.headers):
            if h.strip().lower() == (anchor or "").strip().lower():
                return i
        return -1

    def _build_default_steps(self, anchor):
        idx = self._resolve_anchor_index(anchor)
        start = idx + 1 if idx >= 0 else 0
        features = [h.strip() for h in self.headers[start:] if h.strip()]
        return [
            steps_domain.normalize_step_for_import({"type": "COL", "data": {"col": c}})
            for c in features
        ]

    # ------------------------------------------------------- nueva descripcion
    def _ask_save_before(self, title):
        """Dialogo Guardar / No guardar / Cancelar (etiquetas en español).
        Devuelve QMessageBox.Save, .Discard o .Cancel."""
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setIcon(QMessageBox.Question)
        box.setText("¿Quieres guardar la configuración actual antes de continuar?")
        box.setInformativeText(
            "Si no la guardas en un archivo .json, perderas los bloques, "
            "el prefijo/sufijo y el ancla."
        )
        btn_save = box.addButton("Guardar...", QMessageBox.AcceptRole)
        box.addButton("No guardar", QMessageBox.DestructiveRole)
        btn_cancel = box.addButton("Cancelar", QMessageBox.RejectRole)
        box.setDefaultButton(btn_save)
        box.exec()
        clicked = box.clickedButton()
        if clicked is None or clicked is btn_cancel:
            return QMessageBox.Cancel
        if clicked is btn_save:
            return QMessageBox.Save
        return QMessageBox.Discard

    def _confirm_discard(self, title):
        """Antes de descartar el trabajo actual ofrece guardarlo. Devuelve True
        si se puede continuar (guardo o eligio no guardar), False si cancelo."""
        if not self.builder.steps:
            return True   # no hay nada que perder
        choice = self._ask_save_before(title)
        if choice == QMessageBox.Cancel:
            return False
        if choice == QMessageBox.Save:
            return self.export_config()   # False si cancela el dialogo de archivo
        return True   # "No guardar"

    def new_description(self):
        """Reinicia la app para empezar una descripcion desde cero, ofreciendo
        guardar la configuracion actual para no perder el trabajo."""
        if not self._confirm_discard("Nueva descripcion"):
            return
        self._reset_all()

    def closeEvent(self, event):
        """Al cerrar la app ofrece guardar la configuracion para no perderla."""
        if self._confirm_discard("Salir"):
            event.accept()
        else:
            event.ignore()

    def _reset_all(self):
        # Material y salida
        self.headers = []
        self.rows = []
        self.material_source_path = ""
        self.processed_rows = None

        # Ancla de vuelta al valor por defecto
        self.cmb_anchor.blockSignals(True)
        self.cmb_anchor.clear()
        self.cmb_anchor.addItem(DEFAULT_ANCHOR)
        self.cmb_anchor.setCurrentIndex(0)
        self.cmb_anchor.blockSignals(False)

        # Constructor de bloques vacio (sin columnas, sin historial)
        self.builder.set_columns([])
        self.builder.reset()

        # Tabla de resultados vacia y cajon cerrado
        self.model.set_data([], [])
        self._update_quality_label()
        self.txt_filter.clear()
        self.chk_only_over.setChecked(False)
        self._set_results_visible(False)

        # Estado visible
        self.lbl_status.setText("Sin material cargado")
        self._update_actions()

    # ------------------------------------------------------------ material
    def load_material(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Selecciona archivo de materiales", "",
            "Materiales (*.xlsx *.xlsm *.csv);;Todos (*.*)",
        )
        if not path:
            return
        headers, rows, err = read_material_file(path)
        if err:
            QMessageBox.critical(self, "Carga de material", err)
            return

        self.headers = headers or []
        self.rows = rows or []
        self.material_source_path = path

        self.cmb_anchor.blockSignals(True)
        self.cmb_anchor.clear()
        self.cmb_anchor.addItems(self.headers)
        i = self.cmb_anchor.findText(DEFAULT_ANCHOR, Qt.MatchFixedString)
        self.cmb_anchor.setCurrentIndex(i if i >= 0 else 0)
        self.cmb_anchor.blockSignals(False)
        anchor = self.cmb_anchor.currentText()

        self.builder.set_columns(self.headers)
        # Solo genera bloques por defecto si aun no hay una configuracion cargada.
        if not self.builder.steps:
            self.builder.set_steps(self._build_default_steps(anchor))

        self.lbl_status.setText(f"{Path(path).name} - {len(self.rows)} filas, {len(self.headers)} columnas")
        self._update_actions()
        self._request_process(False)

    # ------------------------------------------------------- procesamiento
    def _request_process(self, notify):
        if not self.rows or not self.builder.steps:
            if notify:
                QMessageBox.warning(self, "Procesar", "Carga material y define al menos un bloque.")
            return
        if self._thread is not None:
            self._pending = True
            return

        if notify:
            missing = steps_domain.missing_columns(self.builder.steps, self.rows)
            if missing:
                QMessageBox.warning(
                    self, "Columnas no encontradas",
                    "Estos bloques referencian columnas ausentes (produciran texto vacio):\n\n  - "
                    + "\n  - ".join(missing),
                )

        anchor = self.cmb_anchor.currentText().strip()
        self._current_anchor = anchor
        self._notify = notify   # ¿fue proceso explícito? -> abrir el cajón al terminar
        self._set_busy(True)

        self._thread = QThread(self)
        self._worker = ProcessWorker(
            self.rows, list(self.builder.steps), anchor,
            self.txt_prefix.text(), self.txt_suffix.text(),
        )
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(self._on_process_done)
        self._worker.failed.connect(self._on_process_failed)
        self._worker.progress.connect(self._on_progress)
        self._thread.start()

    def _on_progress(self, done, total):
        self.progress.setMaximum(total or 0)
        self.progress.setValue(done)

    def _on_process_done(self, processed):
        self.processed_rows = processed
        # En la tabla solo interesan el numero antiguo (columna ancla) y la
        # descripcion generada; el resto de caracteristicas no se muestran.
        anchor = self._current_anchor
        columns = ([anchor] if anchor and anchor in self.headers else []) + [OUTPUT_COL, LEN_COL]
        self.model.set_data(processed, columns)
        self._configure_result_columns(columns)
        self._update_quality_label()
        self.lbl_status.setText(f"{len(processed)} materiales procesados - ancla: {self._current_anchor}")
        self._update_actions()
        # Al procesar explícitamente, desplegar el cajón para consultar la salida.
        if getattr(self, "_notify", False):
            self._set_results_visible(True)
        self._teardown_thread()
        self._set_busy(False)
        if self._pending:
            self._pending = False
            self._request_process(False)

    def _on_process_failed(self, msg):
        QMessageBox.critical(self, "Procesar", f"No se pudo procesar.\n\n{msg}")
        self._teardown_thread()
        self._set_busy(False)

    def _teardown_thread(self):
        if self._thread is not None:
            self._thread.quit()
            self._thread.wait()
        self._worker = None
        self._thread = None

    def _set_busy(self, busy):
        self.btn_process.setEnabled(not busy)
        self.btn_load.setEnabled(not busy)
        self.btn_process.setText("Procesando..." if busy else "Procesar materiales")
        self.setCursor(Qt.WaitCursor if busy else Qt.ArrowCursor)
        if busy:
            self.progress.setMaximum(0)   # indeterminada hasta el primer aviso
            self.progress.setValue(0)
        self.progress.setVisible(busy)

    def _on_filter_changed(self, text):
        self.proxy.setFilterFixedString(text)

    def _on_only_over_toggled(self, checked):
        self.proxy.set_only_problems(checked)

    def _configure_result_columns(self, columns):
        """La descripcion ocupa el ancho sobrante; ancla y longitud se ajustan al contenido."""
        hh = self.table.horizontalHeader()
        for i, name in enumerate(columns):
            mode = QHeaderView.Stretch if name == OUTPUT_COL else QHeaderView.ResizeToContents
            hh.setSectionResizeMode(i, mode)

    def _apply_highlight_colors(self):
        """Fondos OPACOS de resaltado: rojo si excede el limite, ambar si esta
        duplicada. Opacos (no translucidos) y re-aplicados al cambiar de tema."""
        if self.theme == "dark":
            self.model.set_over_bg(QColor("#6e2b2b"))
            self.model.set_dup_bg(QColor("#5a4a22"))
        else:
            self.model.set_over_bg(QColor("#f4a9a9"))
            self.model.set_dup_bg(QColor("#ffdd8a"))
        if self.model.rowCount():
            self.table.viewport().update()   # repintar celdas visibles

    def _update_quality_label(self):
        n_over = self.model.over_count()
        n_dup = self.model.dup_count()
        parts = []
        if n_over:
            parts.append(f"⚠ {n_over} exceden {DESC_LIMIT}")
        if n_dup:
            parts.append(f"{n_dup} duplicadas")
        self.lbl_over.setText("   ·   ".join(parts))

    def _update_actions(self):
        has_rows = bool(self.rows)
        self.btn_process.setEnabled(has_rows)
        self.btn_export.setEnabled(bool(getattr(self, "processed_rows", None)))

    # ---------------------------------------------------------- config I/O
    def export_config(self):
        """Exporta la configuracion a un .json. Devuelve True si se guardo,
        False si el usuario cancelo o hubo error (lo usa el flujo "guardar
        antes de descartar")."""
        if not self.builder.steps:
            QMessageBox.warning(self, "Guardar config", "No hay configuracion para guardar.")
            return False
        path, _ = QFileDialog.getSaveFileName(self, "Guardar configuracion", "", "JSON (*.json)")
        if not path:
            return False
        payload = build_config_payload(
            self.cmb_anchor.currentText().strip(),
            self.txt_prefix.text(), self.txt_suffix.text(), self.builder.steps,
        )
        try:
            save_description_config(path, payload)
            QMessageBox.information(self, "Guardar config", f"Configuracion guardada:\n{path}")
            return True
        except Exception as ex:
            QMessageBox.critical(self, "Guardar config", f"No se pudo guardar.\n\n{ex}")
            return False

    def import_config(self):
        path, _ = QFileDialog.getOpenFileName(self, "Cargar configuracion", "", "JSON (*.json)")
        if not path:
            return
        try:
            payload = load_description_config(path)
            parsed = parse_config_payload(
                payload, fallback_anchor=self.cmb_anchor.currentText().strip(),
                op_map=steps_domain.IF_OP_MAP,
            )
        except (ValueError, OSError) as ex:
            QMessageBox.critical(self, "Cargar config", str(ex))
            return

        self.cmb_anchor.setCurrentText(parsed.anchor_column)
        self.txt_prefix.setText(parsed.prefix)
        self.txt_suffix.setText(parsed.suffix)
        self.builder.set_steps(parsed.steps)
        QMessageBox.information(self, "Cargar config", f"Configuracion cargada con {len(parsed.steps)} bloques.")

    # --------------------------------------------------------- formula I/O
    def import_formula(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Cargar formula Excel")
        dlg.resize(760, 460)
        lay = QVBoxLayout(dlg)
        lay.addWidget(QLabel("Pega una formula de Excel (version legacy):"))
        editor = QPlainTextEdit()
        lay.addWidget(editor, 1)
        lay.addWidget(QLabel("Soporta: &, SI/IF, CAMBIAR/SWITCH, TEXTO/TEXT, [Columna], textos entre comillas."))
        row = QHBoxLayout()
        row.addStretch(1)
        btn = QPushButton("Cargar")
        btn.setObjectName("Primary")
        row.addWidget(btn)
        lay.addLayout(row)

        def run():
            raw = editor.toPlainText().strip()
            if not raw:
                QMessageBox.warning(dlg, "Cargar formula", "Pega una formula para continuar.")
                return
            parsed, warnings = parse_formula_to_steps(raw)
            steps = []
            for st, data in parsed:
                norm = steps_domain.normalize_step_for_import({"type": st, "data": data})
                if norm:
                    steps.append(norm)
            if not steps:
                detail = "\n".join(warnings[:8]) if warnings else "No se detectaron bloques validos."
                QMessageBox.critical(dlg, "Cargar formula", detail)
                return
            self.builder.set_steps(steps)
            dlg.accept()
            msg = f"Se cargaron {len(steps)} bloques desde la formula."
            if warnings:
                msg += f"\nAdvertencias: {len(warnings)} elemento(s) no interpretado(s)."
            QMessageBox.information(self, "Cargar formula", msg)

        btn.clicked.connect(run)
        dlg.exec()

    def export_formula(self):
        if not self.builder.steps:
            QMessageBox.warning(self, "Guardar formula", "No hay bloques para guardar.")
            return
        formula, warnings = steps_to_formula(self.builder.steps)

        dlg = QDialog(self)
        dlg.setWindowTitle("Guardar formula Excel")
        dlg.resize(760, 460)
        lay = QVBoxLayout(dlg)
        lay.addWidget(QLabel("Formula generada desde los bloques actuales:"))
        editor = QPlainTextEdit()
        editor.setPlainText(formula)
        editor.setReadOnly(True)
        lay.addWidget(editor, 1)
        if warnings:
            w = QLabel(f"{len(warnings)} advertencia(s): " + " ".join(warnings[:3]))
            w.setObjectName("Warning")
            w.setWordWrap(True)
            lay.addWidget(w)
        row = QHBoxLayout()
        row.addStretch(1)
        btn = QPushButton("Copiar al portapapeles")
        btn.setObjectName("Primary")

        def copy():
            from PySide6.QtWidgets import QApplication
            QApplication.clipboard().setText(formula)
            QMessageBox.information(dlg, "Guardar formula", "Formula copiada al portapapeles.")

        btn.clicked.connect(copy)
        row.addWidget(btn)
        lay.addLayout(row)
        dlg.exec()

    # ----------------------------------------------------------- export xlsx
    def export_excel(self):
        processed = getattr(self, "processed_rows", None)
        if not processed:
            QMessageBox.warning(self, "Guardar", "Primero procesa los materiales.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Guardar resultados", "", "Excel (*.xlsx)")
        if not path:
            return

        # La salida conserva el mismo orden de columnas que el archivo de entrada
        # y agrega al final la descripcion generada y su longitud.
        columns = list(self.headers) + [OUTPUT_COL, LEN_COL]
        export_rows = []
        for r in processed:
            out = {h: r.get(h, "") for h in self.headers}
            desc = r.get(OUTPUT_COL, "")
            out[OUTPUT_COL] = desc
            out[LEN_COL] = len(str(desc))
            export_rows.append(out)

        try:
            export_rows_to_excel(path, export_rows, columns=columns)
            QMessageBox.information(self, "Guardar", f"Resultados guardados:\n{path}")
        except Exception as ex:
            QMessageBox.critical(self, "Guardar", f"No se pudo guardar.\n\n{ex}")
