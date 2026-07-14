from app.services import excel_formula_importer as imp


def _tuple(step_type, data):
    # forma 4-tupla usada por la app: (tipo, display, formula, data)
    return (step_type, "", "", data)


# ---------- fragmentos individuales ----------

def test_col_plain():
    part, w = imp.step_to_formula_part(_tuple("COL", {"col": "Marca"}))
    assert part == "[Marca]"
    assert w == []


def test_col_numeric_mask():
    part, _ = imp.step_to_formula_part(_tuple("COL", {"col": "Peso", "is_num": True, "decimals": 2}))
    assert part == 'TEXTO([Peso],"0.00")'


def test_col_numeric_zero_decimals():
    part, _ = imp.step_to_formula_part(_tuple("COL", {"col": "N", "is_num": True, "decimals": 0}))
    assert part == 'TEXTO([N],"0")'


def test_sep_escapes_quotes():
    part, _ = imp.step_to_formula_part(_tuple("SEP", {"text": 'a"b'}))
    assert part == '"a""b"'


def test_cond_equal_quotes_value():
    part, _ = imp.step_to_formula_part(_tuple("COND", {"col": "T", "op": "=", "val": "A", "true": "si", "false": "no"}))
    assert part == 'SI([T]="A","si","no")'


def test_cond_numeric_bare_value():
    part, _ = imp.step_to_formula_part(_tuple("COND", {"col": "N", "op": ">=", "val": "10", "true": "alto", "false": "bajo"}))
    assert part == 'SI([N]>=10,"alto","bajo")'


def test_cond_output_column_ref():
    part, _ = imp.step_to_formula_part(_tuple("COND", {"col": "T", "op": "=", "val": "A", "true": "[Modelo]", "false": "x"}))
    assert part == 'SI([T]="A",[Modelo],"x")'


def test_cond_unsupported_op_warns():
    part, w = imp.step_to_formula_part(_tuple("COND", {"col": "T", "op": "contains", "val": "A", "true": "s", "false": "n"}))
    assert part == 'SI([T]="A","s","n")'
    assert any("no tiene equivalente" in x for x in w)


def test_switch():
    data = {"col": "C", "cases": [("x", "1"), ("y", "[B]")], "default": "z"}
    part, _ = imp.step_to_formula_part(_tuple("SWITCH", data))
    assert part == 'CAMBIAR([C],"x","1","y",[B],"z")'


def test_col_without_name_omitted_with_warning():
    part, w = imp.step_to_formula_part(_tuple("COL", {"col": ""}))
    assert part is None
    assert w


# ---------- steps_to_formula ----------

def test_steps_to_formula_joins_with_equals():
    steps = [_tuple("COL", {"col": "A"}), _tuple("SEP", {"text": " "}), _tuple("COL", {"col": "B"})]
    formula, w = imp.steps_to_formula(steps)
    assert formula == '=[A] & " " & [B]'
    assert w == []


def test_steps_to_formula_without_equals():
    formula, _ = imp.steps_to_formula([_tuple("COL", {"col": "A"})], with_equals=False)
    assert formula == "[A]"


# ---------- ROUND-TRIP formula -> steps -> formula -> steps ----------

def _norm(steps):
    # compara solo (tipo, data) ignorando el display
    out = []
    for s in steps:
        if len(s) >= 4:
            out.append((s[0], s[3]))
        else:
            out.append((s[0], s[1]))
    return out


def test_roundtrip_full_formula():
    original = '=[Marca] & " " & TEXTO([Peso],"0.0") & SI([Tipo]="A",[Modelo],"-B") & CAMBIAR([Cat],"x","1","def")'
    steps1, w1 = imp.parse_formula_to_steps(original)
    assert w1 == []
    formula2, w2 = imp.steps_to_formula(steps1)
    assert w2 == []
    steps2, w3 = imp.parse_formula_to_steps(formula2)
    assert w3 == []
    # los pasos tras el segundo parse deben coincidir con los del primero
    assert _norm(steps1) == _norm(steps2)


def test_roundtrip_stable_formula_string():
    # una formula ya en forma canonica debe regenerarse identica
    canonical = '=[A] & " - " & SI([N]>=10,"alto","bajo")'
    steps, _ = imp.parse_formula_to_steps(canonical)
    regenerated, _ = imp.steps_to_formula(steps)
    assert regenerated == canonical
