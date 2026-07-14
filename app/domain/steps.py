"""Logica pura de pasos (bloques) de descripcion.

Extraido de la UI para poder probarlo y reusarlo sin depender de tkinter.
Un paso se representa como la tupla (tipo, display, formula, data), igual que
en app_window; aqui vive la logica que no toca widgets:

- construir el texto de display de un paso
- normalizar un paso crudo (import de JSON/formula) a esa tupla
- calcular que columnas del material referencia una configuracion de pasos
"""

from app.domain import processor


IF_OP_MAP = {
    "Igual a": "=",
    "Mayor que": ">",
    "Menor que": "<",
    "Mayor o igual a": ">=",
    "Menor o igual a": "<=",
    "Inicia con": "startswith",
    "Termina con": "endswith",
    "Contiene (texto)": "contains",
}

NUMERIC_OPS = {">", "<", ">=", "<="}

VALID_STEP_TYPES = ("COL", "SEP", "COND", "SWITCH")

# Separadores aceptados al pegar casos de Switch en lote, por prioridad.
SWITCH_BULK_SEPARATORS = ("=>", "->", "\t", "|", ";", ",", ":")


def parse_switch_cases_text(raw: str):
    """Parsea texto multilinea de casos de Switch (uno por linea) a pares (valor, resultado).

    Cada linea se separa por el primer separador que aparezca de
    SWITCH_BULK_SEPARATORS; si no hay ninguno, la linea es solo-valor (resultado
    vacio). Las lineas con valor vacio se reportan como no interpretables.

    Devuelve (pares, lineas_malas). No hace deduplicacion (eso lo decide quien
    fusiona con los casos existentes).
    """
    pairs = []
    bad = []
    for ln in (raw or "").splitlines():
        ln = ln.strip()
        if not ln:
            continue
        value, result = ln, ""
        for sep in SWITCH_BULK_SEPARATORS:
            if sep in ln:
                value, result = ln.split(sep, 1)
                break
        value = value.strip()
        result = result.strip()
        if not value:
            bad.append(ln)
            continue
        pairs.append((value, result))
    return pairs, bad


def merge_switch_cases(existing, new_pairs):
    """Fusiona casos existentes con nuevos, deduplicando por valor.

    Conserva el orden de aparicion; si un valor se repite, se actualiza su
    resultado en su posicion original (el ultimo gana).
    """
    order = []
    index = {}
    for value, result in list(existing or []) + list(new_pairs or []):
        value = str(value)
        if value in index:
            order[index[value]] = (value, str(result))
        else:
            index[value] = len(order)
            order.append((value, str(result)))
    return order


def build_step_display(step_type: str, data: dict) -> str:
    data = data or {}
    if step_type == "COL":
        col = (data.get("col") or "").strip()
        if not col:
            return "[Columna]"
        if data.get("is_num", False):
            try:
                dec = int(data.get("decimals", 4))
            except Exception:
                dec = 4
            if dec < 0:
                dec = 0
            return f"[Columna] {col} (Num: {dec} dec)"
        return f"[Columna] {col}"

    if step_type == "SEP":
        txt = str(data.get("text", "") or "")
        if txt == " ":
            return "[Espacio]"
        return f"[Texto] '{txt}'"

    if step_type == "COND":
        col = str(data.get("col", "") or "")
        op_label = str(data.get("op_label", "Igual a") or "Igual a")
        val = str(data.get("val", "") or "")
        t = str(data.get("true", "") or "")
        f = str(data.get("false", "") or "")
        return f"[SI] {col} {op_label} '{val}' -> '{t}', sino '{f}'"

    if step_type == "SWITCH":
        col = str(data.get("col", "") or "")
        cases = list(data.get("cases", []) or [])
        d = str(data.get("default", "") or "")
        disp_parts = [f"{v}->{r}" for v, r in cases]
        base = f"[Switch] {col}" if col else "[Switch]"
        if disp_parts:
            base += " / " + "; ".join(disp_parts)
        if d:
            base += f" / Def='{d}'"
        return base

    return "[Bloque]"


def normalize_step_for_import(raw_step, op_map: dict = None):
    """Convierte un paso crudo (dict de JSON o tupla) a (tipo, display, "", data).

    Devuelve None si el paso no es interpretable o le faltan datos obligatorios.
    """
    op_map = op_map or IF_OP_MAP
    step_type = None
    data = {}

    if isinstance(raw_step, dict):
        step_type = str(raw_step.get("type", "") or "").upper().strip()
        data = raw_step.get("data", {}) or {}
        if not isinstance(data, dict):
            data = {}
    elif isinstance(raw_step, (list, tuple)) and len(raw_step) >= 1:
        step_type = str(raw_step[0] or "").upper().strip()
        if len(raw_step) >= 4 and isinstance(raw_step[3], dict):
            data = raw_step[3] or {}
        elif len(raw_step) >= 2 and isinstance(raw_step[1], dict):
            data = raw_step[1] or {}

    if step_type not in VALID_STEP_TYPES:
        return None

    if step_type == "COL":
        col = str(data.get("col", "") or "").strip()
        if not col:
            return None
        is_num = bool(data.get("is_num", False))
        try:
            decimals = int(data.get("decimals", 4))
        except Exception:
            decimals = 4
        if decimals < 0:
            decimals = 0
        data = {"col": col, "is_num": is_num, "decimals": decimals}

    elif step_type == "SEP":
        data = {"text": str(data.get("text", "") or "")}

    elif step_type == "COND":
        col = str(data.get("col", "") or "").strip()
        if not col:
            return None
        op_code = str(data.get("op", "=") or "=").strip()
        if op_code not in op_map.values():
            op_code = "="
        op_label = str(data.get("op_label", "") or "").strip()
        if not op_label:
            inv = {v: k for k, v in op_map.items()}
            op_label = inv.get(op_code, "Igual a")
        data = {
            "col": col,
            "op": op_code,
            "op_label": op_label,
            "val": str(data.get("val", "") or ""),
            "true": str(data.get("true", "") or ""),
            "false": str(data.get("false", "") or ""),
        }

    elif step_type == "SWITCH":
        col = str(data.get("col", "") or "").strip()
        if not col:
            return None
        raw_cases = list(data.get("cases", []) or [])
        cases = []
        for item in raw_cases:
            if isinstance(item, (list, tuple)) and len(item) >= 2:
                cases.append((str(item[0] or ""), str(item[1] or "")))
            elif isinstance(item, dict):
                cases.append((str(item.get("value", "") or ""), str(item.get("result", "") or "")))
        data = {"col": col, "cases": cases, "default": str(data.get("default", "") or "")}

    display = build_step_display(step_type, data)
    return (step_type, display, "", data)


def step_referenced_columns(step) -> set:
    """Columnas del material que referencia un paso (clave + value-refs)."""
    step_type, _, _, data = step
    data = data or {}
    cols = set()
    base = (data.get("col") or "").strip()
    if step_type in ("COL", "COND", "SWITCH") and base:
        cols.add(base)
    if step_type == "COND":
        for key in ("true", "false"):
            ref = processor.parse_value_ref(data.get(key, ""), default_col=base)
            if ref:
                cols.add(ref)
    elif step_type == "SWITCH":
        for _v, r in (data.get("cases") or []):
            ref = processor.parse_value_ref(r, default_col=base)
            if ref:
                cols.add(ref)
        ref = processor.parse_value_ref(data.get("default", ""), default_col=base)
        if ref:
            cols.add(ref)
    return cols


def referenced_columns(steps) -> set:
    cols = set()
    for step in steps or []:
        cols |= step_referenced_columns(step)
    return cols


def missing_columns(steps, rows) -> list:
    """Columnas referenciadas que no existen en las filas del material."""
    if not rows:
        return []
    available = set(rows[0].keys())
    return sorted(c for c in referenced_columns(steps) if c not in available)
