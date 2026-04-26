from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


DEFAULT_BUSINESS_FIELDS = ("numero_item", "descripcion", "unidad", "cantidad", "valor_total")


@dataclass(slots=True)
class Difference:
    severity: str
    category: str
    message: str
    context: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "severity": self.severity,
            "category": self.category,
            "message": self.message,
            "context": self.context,
        }


@dataclass(slots=True)
class ComparisonReport:
    passed: bool
    differences: list[Difference]

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "differences": [difference.to_dict() for difference in self.differences],
        }


def build_canonical_entities(result: dict[str, Any], fields: tuple[str, ...] = DEFAULT_BUSINESS_FIELDS) -> list[dict[str, Any]]:
    entities = []
    for entity in result.get("extracted_entities", []):
        row = {field: entity.get("mapped_data", {}).get(field) for field in fields}
        row["source_headers"] = entity.get("source", {}).get("headers", {})
        row["classification"] = entity.get("classification")
        entities.append(row)
    return entities


def build_case_snapshot(result: dict[str, Any], fields: tuple[str, ...] = DEFAULT_BUSINESS_FIELDS) -> dict[str, Any]:
    return {
        "processing_summary": result.get("processing_summary", {}),
        "acceptance_summary": result.get("acceptance_summary", {}),
        "sheets": [
            {
                "sheet_name": sheet.get("sheet_name"),
                "status": sheet.get("status"),
                "region_ranges": [region.get("range") for region in sheet.get("detected_regions", [])],
                "region_classifications": [region.get("classification") for region in sheet.get("detected_regions", [])],
                "warnings": sheet.get("warnings", []),
            }
            for sheet in result.get("sheets", [])
        ],
        "entities": build_canonical_entities(result, fields=fields),
    }


def compare_case_to_golden(
    *,
    actual_result: dict[str, Any],
    expected_case: dict[str, Any],
    expected_entities: list[dict[str, Any]],
    business_fields: tuple[str, ...] = DEFAULT_BUSINESS_FIELDS,
) -> ComparisonReport:
    differences: list[Difference] = []

    actual_snapshot = build_case_snapshot(actual_result, fields=business_fields)
    actual_entities = actual_snapshot["entities"]
    actual_entity_projection = [{field: row.get(field) for field in business_fields} for row in actual_entities]
    expected_entity_projection = [{field: row.get(field) for field in business_fields} for row in expected_entities]

    if actual_result.get("processing_summary", {}).get("entities_extracted") != expected_case["expected"]["entities_extracted"]:
        differences.append(
            Difference(
                severity="critical",
                category="entity_count",
                message="Entity count does not match expected golden count",
                context={
                    "actual": actual_result.get("processing_summary", {}).get("entities_extracted"),
                    "expected": expected_case["expected"]["entities_extracted"],
                },
            )
        )

    if actual_result.get("acceptance_summary", {}).get("overall_status") != expected_case["expected"]["acceptance_status"]:
        differences.append(
            Difference(
                severity="critical",
                category="acceptance_status",
                message="Acceptance status differs from expected case",
                context={
                    "actual": actual_result.get("acceptance_summary", {}).get("overall_status"),
                    "expected": expected_case["expected"]["acceptance_status"],
                },
            )
        )

    actual_processed_sheets = sorted(
        sheet["sheet_name"] for sheet in actual_snapshot["sheets"] if sheet["status"] == "processed"
    )
    expected_processed_sheets = sorted(expected_case["expected"].get("processed_sheets", []))
    if actual_processed_sheets != expected_processed_sheets:
        differences.append(
            Difference(
                severity="critical",
                category="processed_sheets",
                message="Processed sheet list differs from expected case",
                context={"actual": actual_processed_sheets, "expected": expected_processed_sheets},
            )
        )

    actual_headers = set()
    for entity in actual_entities[:1]:
        actual_headers.update(entity.get("source_headers", {}).values())
    expected_headers = set(expected_case["expected"].get("required_headers", []))
    missing_headers = sorted(expected_headers - actual_headers)
    if missing_headers:
        differences.append(
            Difference(
                severity="critical",
                category="headers",
                message="Required original headers were not preserved",
                context={"missing_headers": missing_headers},
            )
        )

    entity_differences = _compare_entity_sets(
        actual_entity_projection=actual_entity_projection,
        expected_entity_projection=expected_entity_projection,
        key_fields=business_fields,
    )
    differences.extend(entity_differences)

    return ComparisonReport(
        passed=not any(difference.severity == "critical" for difference in differences),
        differences=differences,
    )


def _compare_entity_sets(
    *,
    actual_entity_projection: list[dict[str, Any]],
    expected_entity_projection: list[dict[str, Any]],
    key_fields: tuple[str, ...],
) -> list[Difference]:
    differences: list[Difference] = []
    actual_counter = {}
    expected_counter = {}

    for row in actual_entity_projection:
        key = tuple(row.get(field) for field in key_fields)
        actual_counter[key] = actual_counter.get(key, 0) + 1

    for row in expected_entity_projection:
        key = tuple(row.get(field) for field in key_fields)
        expected_counter[key] = expected_counter.get(key, 0) + 1

    for key, count in expected_counter.items():
        actual_count = actual_counter.get(key, 0)
        if actual_count < count:
            differences.append(
                Difference(
                    severity="critical",
                    category="missing_entity",
                    message="Expected entity is missing from extractor output",
                    context={"entity_key": key, "expected_count": count, "actual_count": actual_count},
                )
            )

    for key, count in actual_counter.items():
        expected_count = expected_counter.get(key, 0)
        if count > expected_count:
            differences.append(
                Difference(
                    severity="critical",
                    category="false_positive",
                    message="Extractor produced an unexpected entity",
                    context={"entity_key": key, "expected_count": expected_count, "actual_count": count},
                )
            )

    if [tuple(row.get(field) for field in key_fields) for row in actual_entity_projection] != [
        tuple(row.get(field) for field in key_fields) for row in expected_entity_projection
    ]:
        differences.append(
            Difference(
                severity="tolerable",
                category="order",
                message="Entity order differs from expected order",
            )
        )

    return differences
