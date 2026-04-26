from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from docpipe.core.config import EntityConfig
from docpipe.core.utils import compact_text, parse_number_like


@dataclass(slots=True)
class UsabilityAssessment:
    classification: str
    has_description: bool
    has_economic_value: bool
    auto_accepted: bool
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "classification": self.classification,
            "has_description": self.has_description,
            "has_economic_value": self.has_economic_value,
            "auto_accepted": self.auto_accepted,
            "reasons": self.reasons,
        }


def assess_region_usability(entity_config: EntityConfig, available_fields: set[str]) -> UsabilityAssessment:
    description_fields = _field_names_by_role(entity_config, "description")
    economic_fields = _field_names_by_role(entity_config, "economic")
    has_description = any(field_name in available_fields for field_name in description_fields)
    has_economic_value = any(field_name in available_fields for field_name in economic_fields)
    reasons: list[str] = []
    if has_description and has_economic_value:
        classification = "usable_full"
    elif has_description:
        classification = "usable_partial"
        reasons.append("Description detected but no economic value column was identified")
    else:
        classification = "not_usable"
        reasons.append("No description column was identified")
    if not has_economic_value:
        reasons.append("At least one economic column is recommended for usable analysis")
    return UsabilityAssessment(
        classification=classification,
        has_description=has_description,
        has_economic_value=has_economic_value,
        auto_accepted=classification == "usable_full",
        reasons=reasons,
    )


def assess_entity_usability(entity_config: EntityConfig, normalized_data: dict[str, Any]) -> UsabilityAssessment:
    description_fields = _field_names_by_role(entity_config, "description")
    economic_fields = _field_names_by_role(entity_config, "economic")
    has_description = any(compact_text(normalized_data.get(field_name)) for field_name in description_fields)
    has_economic_value = any(_is_identifiable_economic_value(normalized_data.get(field_name)) for field_name in economic_fields)
    reasons: list[str] = []
    if has_description and has_economic_value:
        classification = "usable_full"
    elif has_description:
        classification = "usable_partial"
        reasons.append("Description found but no identifiable economic value was extracted")
    else:
        classification = "not_usable"
        reasons.append("Row does not contain a usable description")
    return UsabilityAssessment(
        classification=classification,
        has_description=has_description,
        has_economic_value=has_economic_value,
        auto_accepted=classification == "usable_full",
        reasons=reasons,
    )


def summarize_acceptance(entities: list[Any], sheets: list[Any]) -> dict[str, Any]:
    entity_counts = {
        "usable_full": 0,
        "usable_partial": 0,
        "not_usable": 0,
    }
    for entity in entities:
        entity_counts[entity.usability.classification] = entity_counts.get(entity.usability.classification, 0) + 1

    region_counts = {
        "usable_full": 0,
        "usable_partial": 0,
        "not_usable": 0,
    }
    for sheet in sheets:
        for region in sheet.detected_regions:
            classification = region.get("classification", "not_usable")
            region_counts[classification] = region_counts.get(classification, 0) + 1

    if entity_counts["usable_full"] > 0:
        overall_status = "accepted"
    elif entity_counts["usable_partial"] > 0:
        overall_status = "partial_review"
    else:
        overall_status = "rejected"

    return {
        "overall_status": overall_status,
        "entity_counts": entity_counts,
        "region_counts": region_counts,
        "criteria": {
            "requires_description": entity_counts["usable_full"] + entity_counts["usable_partial"] > 0,
            "requires_economic_value_for_full": entity_counts["usable_full"] > 0,
            "allows_partial_without_value": entity_counts["usable_partial"] > 0,
        },
    }


def _field_names_by_role(entity_config: EntityConfig, role: str) -> tuple[str, ...]:
    return tuple(field_name for field_name, field in entity_config.fields.items() if field.role == role)


def _is_identifiable_economic_value(value: Any) -> bool:
    return parse_number_like(value) is not None
