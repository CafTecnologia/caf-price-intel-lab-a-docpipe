from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .exceptions import ConfigurationError


@dataclass(frozen=True, slots=True)
class RuleConfig:
    name: str
    params: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ValidatorConfig:
    name: str
    params: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class FieldConfig:
    name: str
    aliases: tuple[str, ...]
    role: str = "auxiliary"
    required: bool = False
    default: Any = None
    rules: tuple[RuleConfig, ...] = ()
    validators: tuple[ValidatorConfig, ...] = ()


@dataclass(frozen=True, slots=True)
class RowFilterConfig:
    skip_if_any_field_contains: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class EntityConfig:
    entity_type: str
    fields: dict[str, FieldConfig]
    header_min_matches: int = 2
    max_blank_rows: int = 1
    dedupe_key: tuple[str, ...] = ()
    row_filters: RowFilterConfig = RowFilterConfig()


@dataclass(frozen=True, slots=True)
class SheetSelectionConfig:
    exclude_patterns: tuple[str, ...] = ()
    include_patterns: tuple[str, ...] = ()
    min_non_empty_rows: int = 1


@dataclass(frozen=True, slots=True)
class AIAssistConfig:
    enabled: bool = False
    enable_header_resolution: bool = False
    enable_auto_reliability_assist: bool = False
    minimum_confidence_for_manual_review: float = 0.7
    auto_reliability_warning_codes: tuple[str, ...] = (
        "missing_required_fields",
        "missing_economic_fields",
        "low_header_confidence",
        "ambiguous_candidates",
    )


@dataclass(frozen=True, slots=True)
class PipelineConfig:
    version: str
    sheet_selection: SheetSelectionConfig
    ai_assist: AIAssistConfig
    entities: tuple[EntityConfig, ...]


def load_pipeline_config(path: str | Path | None = None, data: dict[str, Any] | None = None) -> PipelineConfig:
    if path is None and data is None:
        raise ConfigurationError("Either path or data must be provided")
    raw = _load_raw_config(path) if path is not None else data
    assert raw is not None
    return _build_pipeline_config(raw)


def _load_raw_config(path: str | Path) -> dict[str, Any]:
    config_path = Path(path)
    text = config_path.read_text(encoding="utf-8")
    if config_path.suffix.lower() in {".yml", ".yaml"}:
        try:
            import yaml
        except ImportError as exc:
            raise ConfigurationError("YAML support requires installing PyYAML") from exc
        payload = yaml.safe_load(text)
    else:
        payload = json.loads(text)
    if not isinstance(payload, dict):
        raise ConfigurationError("Config root must be an object")
    return payload


def _build_pipeline_config(raw: dict[str, Any]) -> PipelineConfig:
    entity_entries = raw.get("entities", [])
    if not entity_entries:
        raise ConfigurationError("At least one entity configuration is required")
    entities = tuple(_build_entity_config(entry) for entry in entity_entries)
    sheet_selection = raw.get("sheet_selection", {})
    ai_assist = raw.get("ai_assist", {})
    return PipelineConfig(
        version=str(raw.get("version", "1.0")),
        sheet_selection=SheetSelectionConfig(
            exclude_patterns=tuple(sheet_selection.get("exclude_patterns", [])),
            include_patterns=tuple(sheet_selection.get("include_patterns", [])),
            min_non_empty_rows=int(sheet_selection.get("min_non_empty_rows", 1)),
        ),
        ai_assist=AIAssistConfig(
            enabled=bool(ai_assist.get("enabled", False)),
            enable_header_resolution=bool(ai_assist.get("enable_header_resolution", False)),
            enable_auto_reliability_assist=bool(ai_assist.get("enable_auto_reliability_assist", False)),
            minimum_confidence_for_manual_review=float(
                ai_assist.get("minimum_confidence_for_manual_review", 0.7)
            ),
            auto_reliability_warning_codes=tuple(
                str(code)
                for code in ai_assist.get(
                    "auto_reliability_warning_codes",
                    [
                        "missing_required_fields",
                        "missing_economic_fields",
                        "low_header_confidence",
                        "ambiguous_candidates",
                    ],
                )
            ),
        ),
        entities=entities,
    )


def _build_entity_config(raw: dict[str, Any]) -> EntityConfig:
    entity_type = raw.get("entity_type")
    if not entity_type:
        raise ConfigurationError("Each entity config requires entity_type")
    raw_fields = raw.get("fields", {})
    if not raw_fields:
        raise ConfigurationError(f"Entity {entity_type} must define fields")
    fields = {
        field_name: _build_field_config(field_name, field_payload)
        for field_name, field_payload in raw_fields.items()
    }
    row_filters = raw.get("row_filters", {})
    return EntityConfig(
        entity_type=str(entity_type),
        fields=fields,
        header_min_matches=int(raw.get("header_min_matches", max(1, min(2, len(fields))))),
        max_blank_rows=int(raw.get("max_blank_rows", 1)),
        dedupe_key=tuple(raw.get("dedupe_key", [])),
        row_filters=RowFilterConfig(
            skip_if_any_field_contains=tuple(row_filters.get("skip_if_any_field_contains", []))
        ),
    )


def _build_field_config(field_name: str, raw: dict[str, Any]) -> FieldConfig:
    aliases = raw.get("aliases", [])
    if not aliases:
        raise ConfigurationError(f"Field {field_name} requires aliases")
    return FieldConfig(
        name=field_name,
        aliases=tuple(str(alias) for alias in aliases),
        role=str(raw.get("role", "auxiliary")),
        required=bool(raw.get("required", False)),
        default=raw.get("default"),
        rules=tuple(
            RuleConfig(name=str(rule["name"]), params=dict(rule.get("params", {})))
            for rule in raw.get("rules", [])
        ),
        validators=tuple(
            ValidatorConfig(name=str(validator["name"]), params=dict(validator.get("params", {})))
            for validator in raw.get("validators", [])
        ),
    )
