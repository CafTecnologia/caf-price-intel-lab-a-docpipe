from __future__ import annotations

from collections import defaultdict
from typing import Any

from docpipe.core.config import EntityConfig, FieldConfig, ValidatorConfig
from docpipe.core.models import ExtractedEntity, ValidationMessage, ValidationOutcome
from docpipe.core.utils import compact_text, parse_number_like


class ValidationEngine:
    def validate_entity(
        self,
        entity_config: EntityConfig,
        normalized_data: dict[str, Any],
    ) -> ValidationOutcome:
        outcome = ValidationOutcome()
        for field_name, field_config in entity_config.fields.items():
            value = normalized_data.get(field_name)
            if field_config.required and _is_missing(value):
                outcome.errors.append(
                    ValidationMessage(
                        level="error",
                        code="required_field_missing",
                        message="Required field is missing",
                        field_name=field_name,
                    )
                )
            for validator in field_config.validators:
                message = _run_validator(field_config, value, validator)
                if message is None:
                    continue
                collection = outcome.errors if message.level == "error" else outcome.warnings
                collection.append(message)
        return outcome

    def annotate_duplicates(self, entities: list[ExtractedEntity], entity_configs: dict[str, EntityConfig]) -> None:
        grouped: dict[tuple[str, tuple[Any, ...]], list[ExtractedEntity]] = defaultdict(list)
        for entity in entities:
            entity_config = entity_configs[entity.entity_type]
            if not entity_config.dedupe_key:
                continue
            key = tuple(entity.raw_data.get(field_name) for field_name in entity_config.dedupe_key)
            grouped[(entity.entity_type, key)].append(entity)
        for _, duplicates in grouped.items():
            if len(duplicates) < 2:
                continue
            for duplicate in duplicates:
                duplicate.validation.warnings.append(
                    ValidationMessage(
                        level="warning",
                        code="possible_duplicate",
                        message="Entity shares the configured duplicate key with another row",
                    )
                )


def _run_validator(field_config: FieldConfig, value: Any, validator: ValidatorConfig) -> ValidationMessage | None:
    if validator.name == "required" and _is_missing(value):
        return ValidationMessage(
            level="error",
            code="required_field_missing",
            message="Required field is missing",
            field_name=field_config.name,
        )
    if validator.name == "non_empty" and compact_text(value) == "":
        return ValidationMessage(
            level="error",
            code="empty_value",
            message="Value is empty after normalization",
            field_name=field_config.name,
        )
    if validator.name == "numeric" and not _is_missing(value) and not isinstance(value, (int, float)):
        if parse_number_like(value) is None:
            return ValidationMessage(
                level="error",
                code="invalid_numeric",
                message="Value is not numeric",
                field_name=field_config.name,
            )
    if validator.name == "allowed_values" and not _is_missing(value):
        allowed = set(validator.params.get("values", []))
        if value not in allowed:
            return ValidationMessage(
                level="warning",
                code="value_outside_catalog",
                message=f"Value {value!r} is outside the configured catalog",
                field_name=field_config.name,
            )
    return None


def _is_missing(value: Any) -> bool:
    return value is None or compact_text(value) == ""
