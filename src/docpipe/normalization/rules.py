from __future__ import annotations

import re
from typing import Any, Callable

from docpipe.core.config import FieldConfig


RuleHandler = Callable[[Any, dict[str, Any]], Any]
NUMBER_CLEAN_RE = re.compile(r"[^0-9,.\-]")


def trim_rule(value: Any, params: dict[str, Any]) -> Any:
    return str(value).strip() if value is not None else value


def collapse_whitespace_rule(value: Any, params: dict[str, Any]) -> Any:
    if value is None:
        return value
    return " ".join(str(value).split())


def uppercase_rule(value: Any, params: dict[str, Any]) -> Any:
    return str(value).upper() if value is not None else value


def lowercase_rule(value: Any, params: dict[str, Any]) -> Any:
    return str(value).lower() if value is not None else value


def map_value_rule(value: Any, params: dict[str, Any]) -> Any:
    if value is None:
        return value
    mapping = {str(key).upper(): mapped for key, mapped in params.get("mapping", {}).items()}
    return mapping.get(str(value).upper(), value)


def parse_number_rule(value: Any, params: dict[str, Any]) -> Any:
    if value is None or value == "":
        return value
    if isinstance(value, (int, float)):
        return value
    cleaned = NUMBER_CLEAN_RE.sub("", str(value)).replace(" ", "")
    if cleaned.count(",") > 0 and cleaned.count(".") > 0:
        if cleaned.rfind(",") > cleaned.rfind("."):
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    elif cleaned.count(".") > 1 and cleaned.count(",") == 0:
        cleaned = cleaned.replace(".", "")
    elif cleaned.count(",") > 0:
        cleaned = cleaned.replace(".", "").replace(",", ".")
    try:
        number = float(cleaned)
    except ValueError:
        return value
    return int(number) if number.is_integer() else number


RULE_REGISTRY: dict[str, RuleHandler] = {
    "trim": trim_rule,
    "collapse_whitespace": collapse_whitespace_rule,
    "uppercase": uppercase_rule,
    "lowercase": lowercase_rule,
    "map_value": map_value_rule,
    "parse_number": parse_number_rule,
}


class NormalizationEngine:
    def normalize_field(self, field_config: FieldConfig, raw_value: Any) -> tuple[Any, list[str]]:
        return raw_value, []
