import re
from typing import List, Tuple

from app.domain import processor


COL_RE = re.compile(r'^\s*\[([^\]]+)\]\s*$')
IF_RE = re.compile(r'^\s*(SI|IF)\s*\((.*)\)\s*$', re.IGNORECASE | re.DOTALL)
SW_RE = re.compile(r'^\s*(CAMBIAR|SWITCH)\s*\((.*)\)\s*$', re.IGNORECASE | re.DOTALL)
TXT_RE = re.compile(r'^\s*(TEXTO|TEXT)\s*\((.*)\)\s*$', re.IGNORECASE | re.DOTALL)


IF_OP_LABEL = {
    "=": "Igual a",
    ">": "Mayor que",
    "<": "Menor que",
    ">=": "Mayor o igual a",
    "<=": "Menor o igual a",
}

# Operadores que SI/IF de Excel puede expresar. startswith/endswith/contains no
# tienen equivalente directo, por eso se listan aparte al exportar.
EXPORTABLE_OPS = {"=", ">", "<", ">=", "<="}
NUMERIC_OPS = {">", "<", ">=", "<="}


def unescape_excel_text(s: str) -> str:
    s = (s or "").strip()
    if len(s) >= 2 and s.startswith('"') and s.endswith('"'):
        s = s[1:-1]
    return s.replace('""', '"')


def is_string_literal(expr: str) -> bool:
    e = (expr or "").strip()
    return len(e) >= 2 and e.startswith('"') and e.endswith('"')


def parse_column_ref(expr: str):
    m = COL_RE.match((expr or "").strip())
    if not m:
        return None
    col = (m.group(1) or "").strip()
    return col or None


def split_top_level(expr: str, sep_char: str) -> List[str]:
    parts = []
    buf = []
    depth = 0
    in_str = False
    i = 0

    while i < len(expr):
        ch = expr[i]

        if ch == '"':
            if in_str and i + 1 < len(expr) and expr[i + 1] == '"':
                buf.append('""')
                i += 2
                continue
            in_str = not in_str
            buf.append(ch)
            i += 1
            continue

        if not in_str:
            if ch == '(':
                depth += 1
            elif ch == ')':
                if depth > 0:
                    depth -= 1
            elif ch == sep_char and depth == 0:
                parts.append("".join(buf).strip())
                buf = []
                i += 1
                continue

        buf.append(ch)
        i += 1

    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def split_concat_parts(formula: str) -> List[str]:
    return split_top_level(formula, "&")


def choose_args_sep(inner: str) -> str:
    comma = split_top_level(inner, ",")
    semi = split_top_level(inner, ";")
    return ";" if len(semi) > len(comma) else ","


def parse_output_expr(expr: str) -> str:
    e = (expr or "").strip()
    col = parse_column_ref(e)
    if col:
        return f"[{col}]"
    if is_string_literal(e):
        return unescape_excel_text(e)
    return e


def parse_text_function(expr: str):
    m = TXT_RE.match(expr or "")
    if not m:
        return None
    inner = (m.group(2) or "").strip()
    sep = choose_args_sep(inner)
    args = split_top_level(inner, sep)
    if len(args) < 2:
        return None

    col = parse_column_ref(args[0])
    if not col:
        return None

    mask = unescape_excel_text(args[1])
    decimals = 0
    if "." in mask:
        decimals = len(mask.split(".", 1)[1])
    elif "," in mask:
        decimals = len(mask.split(",", 1)[1])
    if decimals < 0:
        decimals = 0

    data = {"col": col, "is_num": True, "decimals": decimals}
    return ("COL", data)


def parse_condition_expr(cond_expr: str):
    e = (cond_expr or "").strip()
    m = re.match(r'^\s*\[([^\]]+)\]\s*(>=|<=|=|>|<)\s*(.+?)\s*$', e, re.DOTALL)
    if not m:
        return None
    col = (m.group(1) or "").strip()
    op = (m.group(2) or "=").strip()
    rhs = (m.group(3) or "").strip()
    val = unescape_excel_text(rhs) if is_string_literal(rhs) else rhs
    if op not in IF_OP_LABEL:
        return None
    return {
        "col": col,
        "op": op,
        "op_label": IF_OP_LABEL[op],
        "val": val,
    }


def parse_if(expr: str):
    m = IF_RE.match(expr or "")
    if not m:
        return None
    inner = (m.group(2) or "").strip()
    sep = choose_args_sep(inner)
    args = split_top_level(inner, sep)
    if len(args) < 3:
        return None

    cond = parse_condition_expr(args[0])
    if not cond:
        return None

    data = {
        "col": cond["col"],
        "op": cond["op"],
        "op_label": cond["op_label"],
        "val": cond["val"],
        "true": parse_output_expr(args[1]),
        "false": parse_output_expr(args[2]),
    }
    return ("COND", data)


def parse_switch(expr: str):
    m = SW_RE.match(expr or "")
    if not m:
        return None
    inner = (m.group(2) or "").strip()
    sep = choose_args_sep(inner)
    args = split_top_level(inner, sep)
    if len(args) < 3:
        return None

    col = parse_column_ref(args[0])
    if not col:
        return None

    rest = args[1:]
    default = parse_output_expr(rest[-1])
    pair_args = rest[:-1]

    cases = []
    for i in range(0, len(pair_args), 2):
        if i + 1 >= len(pair_args):
            break
        raw_val = pair_args[i]
        raw_res = pair_args[i + 1]
        v = unescape_excel_text(raw_val) if is_string_literal(raw_val) else raw_val.strip()
        r = parse_output_expr(raw_res)
        cases.append((v, r))

    data = {"col": col, "cases": cases, "default": default}
    return ("SWITCH", data)


def parse_formula_to_steps(raw_formula: str):
    formula = (raw_formula or "").strip()
    if not formula:
        return [], ["Formula vacia."]

    if formula.startswith("="):
        formula = formula[1:].strip()

    parts = split_concat_parts(formula)
    steps = []
    warnings = []

    for part in parts:
        p = (part or "").strip()
        if not p:
            continue

        sw = parse_switch(p)
        if sw:
            steps.append(sw)
            continue

        cond = parse_if(p)
        if cond:
            steps.append(cond)
            continue

        txt = parse_text_function(p)
        if txt:
            steps.append(txt)
            continue

        col = parse_column_ref(p)
        if col:
            steps.append(("COL", {"col": col, "is_num": False, "decimals": 0}))
            continue

        if is_string_literal(p):
            steps.append(("SEP", {"text": unescape_excel_text(p)}))
            continue

        warnings.append(f"No se pudo interpretar: {p[:80]}")

    return steps, warnings


# ==========================================
# GENERACION: pasos -> formula de Excel
# (inverso de parse_formula_to_steps; el resultado debe re-importarse igual)
# ==========================================

def escape_excel_text(s: str) -> str:
    return '"' + str(s or "").replace('"', '""') + '"'


def num_mask(decimals: int) -> str:
    try:
        dec = int(decimals)
    except Exception:
        dec = 0
    if dec <= 0:
        return "0"
    return "0." + ("0" * dec)


def format_output_expr(value: str) -> str:
    """Inverso de parse_output_expr: refs de columna como [col], resto como texto."""
    s = str(value or "")
    col = processor.parse_value_ref(s)
    if col:
        return f"[{col}]"
    return escape_excel_text(s)


def _step_type_and_data(step):
    if isinstance(step, (list, tuple)):
        if len(step) >= 4 and isinstance(step[3], dict):
            return str(step[0] or "").upper().strip(), step[3]
        if len(step) >= 2 and isinstance(step[1], dict):
            return str(step[0] or "").upper().strip(), step[1]
    return None, {}


def step_to_formula_part(step):
    """Devuelve (fragmento_formula | None, advertencias)."""
    warnings = []
    stype, data = _step_type_and_data(step)
    data = data or {}

    if stype == "COL":
        col = (data.get("col") or "").strip()
        if not col:
            return None, ["Bloque COL sin columna; omitido."]
        if data.get("is_num", False):
            return f'TEXTO([{col}],"{num_mask(data.get("decimals", 0))}")', warnings
        return f"[{col}]", warnings

    if stype == "SEP":
        return escape_excel_text(data.get("text", "")), warnings

    if stype == "COND":
        col = (data.get("col") or "").strip()
        if not col:
            return None, ["Bloque SI sin columna; omitido."]
        op = str(data.get("op", "=") or "=").strip()
        val = str(data.get("val", "") or "")
        if op not in EXPORTABLE_OPS:
            warnings.append(
                f"Operador '{op}' no tiene equivalente en formula Excel; se exporto como '='."
            )
            op = "="
        rhs = val if op in NUMERIC_OPS else escape_excel_text(val)
        t = format_output_expr(data.get("true", ""))
        f = format_output_expr(data.get("false", ""))
        return f"SI([{col}]{op}{rhs},{t},{f})", warnings

    if stype == "SWITCH":
        col = (data.get("col") or "").strip()
        if not col:
            return None, ["Bloque CAMBIAR sin columna; omitido."]
        parts = [f"[{col}]"]
        for v, r in (data.get("cases") or []):
            parts.append(escape_excel_text(v))
            parts.append(format_output_expr(r))
        parts.append(format_output_expr(data.get("default", "")))
        return f"CAMBIAR({','.join(parts)})", warnings

    return None, [f"Tipo de bloque desconocido: {stype}"]


def steps_to_formula(steps, with_equals: bool = True):
    """Convierte una lista de pasos en una formula de Excel. Devuelve (formula, advertencias)."""
    parts = []
    warnings = []
    for step in steps or []:
        part, w = step_to_formula_part(step)
        warnings.extend(w)
        if part is not None:
            parts.append(part)
    formula = " & ".join(parts)
    if with_equals and formula:
        formula = "=" + formula
    return formula, warnings

