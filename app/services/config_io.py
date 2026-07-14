import json
from collections import namedtuple
from typing import Any, Dict

from app.domain import steps as steps_domain


CONFIG_SCHEMA_VERSION = 1


# Resultado de parsear una config: anchor + prefix/suffix + pasos ya normalizados.
ParsedConfig = namedtuple("ParsedConfig", ["anchor_column", "prefix", "suffix", "steps"])


def save_description_config(path: str, payload: Dict[str, Any]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def load_description_config(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError("El archivo de configuracion no es un objeto JSON valido.")
    return data


def build_config_payload(anchor_column: str, prefix: str, suffix: str, steps) -> Dict[str, Any]:
    """Arma el dict serializable a partir del estado de la app."""
    return {
        "schema_version": CONFIG_SCHEMA_VERSION,
        "anchor_column": anchor_column,
        "prefix": prefix,
        "suffix": suffix,
        "steps": [{"type": st, "data": data} for st, _disp, _formula, data in steps],
    }


def parse_config_payload(payload: Dict[str, Any], fallback_anchor: str = "", op_map: dict = None) -> ParsedConfig:
    """Valida y normaliza un payload de config.

    Lanza ValueError (con mensaje apto para mostrar) si el formato es invalido o
    no hay bloques utilizables.
    """
    raw_steps = payload.get("steps", [])
    if not isinstance(raw_steps, list):
        raise ValueError("Formato invalido: 'steps' debe ser una lista.")

    imported_steps = []
    for item in raw_steps:
        normalized = steps_domain.normalize_step_for_import(item, op_map=op_map)
        if normalized:
            imported_steps.append(normalized)

    if not imported_steps:
        raise ValueError("No se encontraron bloques validos en la configuracion.")

    anchor = str(payload.get("anchor_column", fallback_anchor) or fallback_anchor)
    prefix = str(payload.get("prefix", "") or "")
    suffix = str(payload.get("suffix", "") or "")
    return ParsedConfig(anchor_column=anchor, prefix=prefix, suffix=suffix, steps=imported_steps)
