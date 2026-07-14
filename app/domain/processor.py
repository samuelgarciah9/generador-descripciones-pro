import re
from typing import List, Dict, Tuple


VALOR_REF_RE = re.compile(r'^\s*valor\(\s*(?:(?:"([^"]+)")|([^)]+?))?\s*\)\s*$', re.IGNORECASE)
BRACKET_COL_RE = re.compile(r'^\s*\[([^\]]+)\]\s*$')
NUMERIC_OPS = {">", "<", ">=", "<="}


def normalize_number(s: str):
    if s is None:
        return None
    raw = str(s).strip()
    if not raw:
        return None
    raw = raw.replace(",", ".")
    if not re.match(r"^-?\d+(\.\d+)?$", raw):
        return None
    try:
        return float(raw)
    except Exception:
        return None


def parse_value_ref(raw: str, default_col: str = None):
    s = (raw or "").strip()
    if not s:
        return None

    m = BRACKET_COL_RE.match(s)
    if m:
        return m.group(1).strip() or None

    m = VALOR_REF_RE.match(s)
    if not m:
        return None

    col = m.group(1) or m.group(2) or default_col
    col = (col or "").strip()
    return col if col else None


def get_row_value(row: dict, col: str) -> str:
    if not row or not col:
        return ""
    return str(row.get(col, "") or "").strip()


def resolve_output_value(raw: str, row: dict, default_col: str = None) -> str:
    col = parse_value_ref(raw, default_col=default_col)
    if col:
        return get_row_value(row, col)
    return str(raw or "")


def condition_matches(left: str, op_code: str, right_raw: str) -> bool:
    left_s = str(left or "").strip()
    right_s = str(right_raw or "").strip()

    if op_code in NUMERIC_OPS:
        left_n = normalize_number(left_s)
        right_n = normalize_number(right_s)
        if left_n is None or right_n is None:
            return False
        if op_code == ">":
            return left_n > right_n
        if op_code == "<":
            return left_n < right_n
        if op_code == ">=":
            return left_n >= right_n
        if op_code == "<=":
            return left_n <= right_n
        return False

    l = left_s.lower()
    r = right_s.lower()
    if op_code == "=":
        return l == r
    if op_code == "startswith":
        return l.startswith(r)
    if op_code == "endswith":
        return l.endswith(r)
    if op_code == "contains":
        return r in l
    return False


def apply_step_to_row(row: dict, step):
    step_type, _, _, data = step

    if step_type == "COL":
        value = get_row_value(row, data.get("col"))
        if not data.get("is_num", False):
            return value

        num = normalize_number(value)
        if num is None:
            return value

        try:
            decimals = int(data.get("decimals", 4))
        except Exception:
            decimals = 4
        if decimals < 0:
            decimals = 0
        return f"{num:.{decimals}f}"

    if step_type == "SEP":
        return str(data.get("text", "") or "")

    if step_type == "COND":
        col = data.get("col", "")
        op = data.get("op", "=")
        val = data.get("val", "")
        left = get_row_value(row, col)
        matched = condition_matches(left, op, val)
        raw_out = data.get("true", "") if matched else data.get("false", "")
        return resolve_output_value(raw_out, row, default_col=col)

    if step_type == "SWITCH":
        col = data.get("col", "")
        current = get_row_value(row, col)
        out_raw = data.get("default", "")
        for case_val, case_res in data.get("cases", []):
            if str(current).strip().lower() == str(case_val).strip().lower():
                out_raw = case_res
                break
        return resolve_output_value(out_raw, row, default_col=col)

    return ""


def process_row_description(row: dict, steps, prefix: str = "", suffix: str = "") -> str:
    parts = []
    if prefix:
        parts.append(prefix)
    for step in steps:
        parts.append(apply_step_to_row(row, step))
    if suffix:
        parts.append(suffix)
    return "".join(parts)


def process_rows(rows, steps, anchor_column: str, prefix: str = "", suffix: str = "", progress=None):
    """Procesa las filas. `progress`, si se pasa, es un callable(done, total) que
    se invoca periodicamente para reportar avance (usado por la barra de la UI)."""
    rows = rows or []
    total = len(rows)
    step_report = max(1, total // 100)   # ~100 avisos como mucho
    processed = []
    for i, row in enumerate(rows, start=1):
        desc = process_row_description(row, steps, prefix=prefix, suffix=suffix)
        out = dict(row)
        out["Descripcion_Generada"] = desc
        processed.append(out)
        if progress is not None and (i % step_report == 0 or i == total):
            progress(i, total)
    return processed
