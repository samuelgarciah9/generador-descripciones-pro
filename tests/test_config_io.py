import pytest

from app.services import config_io


def _steps():
    return [
        ("COL", "[Columna] A", "", {"col": "A", "is_num": False, "decimals": 4}),
        ("SEP", "[Texto] '-'", "", {"text": "-"}),
    ]


def test_build_payload_shape():
    payload = config_io.build_config_payload("Ancla", "P", "S", _steps())
    assert payload["schema_version"] == config_io.CONFIG_SCHEMA_VERSION
    assert payload["anchor_column"] == "Ancla"
    assert payload["prefix"] == "P"
    assert payload["suffix"] == "S"
    assert payload["steps"] == [
        {"type": "COL", "data": {"col": "A", "is_num": False, "decimals": 4}},
        {"type": "SEP", "data": {"text": "-"}},
    ]


def test_parse_payload_roundtrip():
    payload = config_io.build_config_payload("Ancla", "P", "S", _steps())
    parsed = config_io.parse_config_payload(payload)
    assert parsed.anchor_column == "Ancla"
    assert parsed.prefix == "P"
    assert parsed.suffix == "S"
    assert len(parsed.steps) == 2
    assert parsed.steps[0][0] == "COL"
    assert parsed.steps[1][3] == {"text": "-"}


def test_parse_steps_not_a_list_raises():
    with pytest.raises(ValueError, match="lista"):
        config_io.parse_config_payload({"steps": "nope"})


def test_parse_no_valid_steps_raises():
    with pytest.raises(ValueError, match="bloques validos"):
        config_io.parse_config_payload({"steps": [{"type": "FOO"}]})


def test_parse_uses_fallback_anchor_when_absent():
    payload = {"steps": [{"type": "COL", "data": {"col": "A"}}]}
    parsed = config_io.parse_config_payload(payload, fallback_anchor="Default")
    assert parsed.anchor_column == "Default"
