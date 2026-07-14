from app.services import excel_formula_importer as imp


# ---------- helpers de bajo nivel ----------

def test_split_top_level_respects_parens():
    assert imp.split_top_level("a,SI(x,y,z),b", ",") == ["a", "SI(x,y,z)", "b"]


def test_split_top_level_ignores_sep_inside_string():
    assert imp.split_top_level('"a,b",c', ",") == ['"a,b"', "c"]


def test_split_top_level_handles_escaped_quotes():
    # "" es una comilla escapada dentro de la cadena, no cierra el literal
    assert imp.split_top_level('"a""b",c', ",") == ['"a""b"', "c"]


def test_split_concat_parts():
    assert imp.split_concat_parts('[A] & "-" & [B]') == ["[A]", '"-"', "[B]"]


def test_choose_args_sep_prefers_semicolon():
    assert imp.choose_args_sep('[A];"x";"y"') == ";"


def test_choose_args_sep_defaults_comma():
    assert imp.choose_args_sep('[A],"x","y"') == ","


def test_unescape_excel_text():
    assert imp.unescape_excel_text('"a""b"') == 'a"b'


def test_parse_column_ref():
    assert imp.parse_column_ref("[Ancho]") == "Ancho"
    assert imp.parse_column_ref('"Ancho"') is None


def test_parse_output_expr_variants():
    assert imp.parse_output_expr("[A]") == "[A]"
    assert imp.parse_output_expr('"hola"') == "hola"
    assert imp.parse_output_expr("otro") == "otro"


# ---------- TEXTO / TEXT ----------

def test_parse_text_function_decimals_from_mask():
    step = imp.parse_text_function('TEXTO([Peso],"0.00")')
    assert step == ("COL", {"col": "Peso", "is_num": True, "decimals": 2})


def test_parse_text_function_requires_column():
    assert imp.parse_text_function('TEXTO("x","0.00")') is None


# ---------- SI / IF ----------

def test_parse_if_basic():
    step = imp.parse_if('SI([A]="X","si","no")')
    assert step[0] == "COND"
    d = step[1]
    assert d["col"] == "A"
    assert d["op"] == "="
    assert d["op_label"] == "Igual a"
    assert d["val"] == "X"
    assert d["true"] == "si"
    assert d["false"] == "no"


def test_parse_if_numeric_operator():
    step = imp.parse_if('SI([A]>=10,"alto","bajo")')
    assert step[1]["op"] == ">="
    assert step[1]["op_label"] == "Mayor o igual a"


def test_parse_if_output_column_ref():
    step = imp.parse_if('SI([A]="X",[B],"no")')
    assert step[1]["true"] == "[B]"


def test_parse_if_rejects_missing_args():
    assert imp.parse_if('SI([A]="X","si")') is None


# ---------- CAMBIAR / SWITCH ----------

def test_parse_switch_pairs_and_default():
    step = imp.parse_switch('CAMBIAR([A],"x","1","y","2","def")')
    assert step[0] == "SWITCH"
    d = step[1]
    assert d["col"] == "A"
    assert d["cases"] == [("x", "1"), ("y", "2")]
    assert d["default"] == "def"


def test_parse_switch_requires_column():
    assert imp.parse_switch('CAMBIAR("x","1","2","def")') is None


# ---------- parse_formula_to_steps (integracion) ----------

def test_full_formula_concatenation():
    formula = '=[Marca] & " " & TEXTO([Peso],"0.0") & SI([Tipo]="A","-A","-B")'
    steps, warnings = imp.parse_formula_to_steps(formula)
    assert warnings == []
    types = [s[0] for s in steps]
    assert types == ["COL", "SEP", "COL", "COND"]
    assert steps[0][1] == {"col": "Marca", "is_num": False, "decimals": 0}
    assert steps[1][1] == {"text": " "}
    assert steps[2][1]["decimals"] == 1


def test_empty_formula_warns():
    steps, warnings = imp.parse_formula_to_steps("")
    assert steps == []
    assert warnings == ["Formula vacia."]


def test_unparseable_part_produces_warning():
    steps, warnings = imp.parse_formula_to_steps('[A] & FUNCIONRARA(1,2)')
    assert steps[0][0] == "COL"
    assert any("No se pudo interpretar" in w for w in warnings)


def test_string_literal_becomes_sep():
    steps, _ = imp.parse_formula_to_steps('"solo texto"')
    assert steps == [("SEP", {"text": "solo texto"})]
