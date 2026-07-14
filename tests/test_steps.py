from app.domain import steps


# ---------- build_step_display ----------

def test_display_col_plain():
    assert steps.build_step_display("COL", {"col": "A"}) == "[Columna] A"


def test_display_col_numeric():
    assert steps.build_step_display("COL", {"col": "A", "is_num": True, "decimals": 2}) == "[Columna] A (Num: 2 dec)"


def test_display_sep_space():
    assert steps.build_step_display("SEP", {"text": " "}) == "[Espacio]"


def test_display_switch():
    data = {"col": "C", "cases": [("x", "1"), ("y", "2")], "default": "z"}
    assert steps.build_step_display("SWITCH", data) == "[Switch] C / x->1; y->2 / Def='z'"


def test_display_unknown_type():
    assert steps.build_step_display("???", {}) == "[Bloque]"


# ---------- normalize_step_for_import ----------

def test_normalize_dict_col():
    result = steps.normalize_step_for_import({"type": "col", "data": {"col": "A"}})
    assert result[0] == "COL"
    assert result[3] == {"col": "A", "is_num": False, "decimals": 4}


def test_normalize_col_without_name_is_rejected():
    assert steps.normalize_step_for_import({"type": "COL", "data": {}}) is None


def test_normalize_invalid_type_is_rejected():
    assert steps.normalize_step_for_import({"type": "FOO", "data": {}}) is None


def test_normalize_cond_infers_label_from_op():
    result = steps.normalize_step_for_import({"type": "COND", "data": {"col": "A", "op": ">"}})
    assert result[3]["op"] == ">"
    assert result[3]["op_label"] == "Mayor que"


def test_normalize_cond_bad_op_defaults_to_equal():
    result = steps.normalize_step_for_import({"type": "COND", "data": {"col": "A", "op": "??"}})
    assert result[3]["op"] == "="


def test_normalize_switch_cases_from_dicts():
    raw = {"type": "SWITCH", "data": {"col": "C", "cases": [{"value": "x", "result": "1"}], "default": "z"}}
    result = steps.normalize_step_for_import(raw)
    assert result[3]["cases"] == [("x", "1")]


def test_normalize_tuple_form():
    result = steps.normalize_step_for_import(("SEP", "disp", "", {"text": "-"}))
    assert result[0] == "SEP"
    assert result[3] == {"text": "-"}


# ---------- referenced / missing columns ----------

def test_referenced_columns_cond_with_value_ref():
    step = ("COND", "", "", {"col": "A", "op": "=", "val": "x", "true": "valor(B)", "false": "no"})
    assert steps.step_referenced_columns(step) == {"A", "B"}


def test_missing_columns_detects_absent():
    cfg = [("COL", "", "", {"col": "A"}), ("COL", "", "", {"col": "Z"})]
    rows = [{"A": "1", "B": "2"}]
    assert steps.missing_columns(cfg, rows) == ["Z"]


def test_missing_columns_no_rows_returns_empty():
    cfg = [("COL", "", "", {"col": "A"})]
    assert steps.missing_columns(cfg, []) == []


# ---------- parse_switch_cases_text / merge_switch_cases ----------

def test_parse_switch_cases_separators_and_priority():
    raw = "A => Caliente\nB -> Frio\nC\tTemplado\nD|Otro\nE;X\nF,Y\nG:Z"
    pairs, bad = steps.parse_switch_cases_text(raw)
    assert bad == []
    assert pairs == [
        ("A", "Caliente"), ("B", "Frio"), ("C", "Templado"),
        ("D", "Otro"), ("E", "X"), ("F", "Y"), ("G", "Z"),
    ]


def test_parse_switch_cases_value_only_and_bad_lines():
    raw = "SoloValor\n  \n=> resultado sin valor\nX=>hecho"
    pairs, bad = steps.parse_switch_cases_text(raw)
    assert ("SoloValor", "") in pairs
    assert ("X", "hecho") in pairs
    assert bad == ["=> resultado sin valor"]   # valor vacio -> no interpretable


def test_merge_switch_cases_dedup_last_wins_keeps_position():
    existing = [("A", "uno"), ("B", "dos")]
    new = [("B", "DOS-NUEVO"), ("C", "tres")]
    assert steps.merge_switch_cases(existing, new) == [
        ("A", "uno"), ("B", "DOS-NUEVO"), ("C", "tres"),
    ]
