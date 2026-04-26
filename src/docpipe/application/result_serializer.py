from __future__ import annotations

from typing import Any

from docpipe.core.models import ExtractedEntity, PipelineArtifacts, SheetSummary, StructuredRow
from docpipe.core.usability import summarize_acceptance
from docpipe.core.utils import safe_json_value


def serialize_pipeline_result(artifacts: PipelineArtifacts) -> dict[str, Any]:
    workbook = artifacts.workbook
    warnings_count = len(artifacts.global_warnings) + sum(
        len(entity.validation.warnings) for entity in artifacts.extracted_entities
    )
    return {
        "document_type": "excel",
        "file_name": workbook.file_name,
        "file_metadata": {
            "extension": workbook.extension,
            "path": workbook.file_path,
            "size_bytes": workbook.size_bytes,
        },
        "processing_summary": {
            "sheets_total": len(workbook.sheets),
            "sheets_processed": sum(1 for summary in artifacts.sheet_summaries if summary.status == "processed"),
            "entities_extracted": len(artifacts.extracted_entities),
            "structured_rows_detected": len(artifacts.structured_rows),
            "warnings_count": warnings_count,
            "usable_full_entities": sum(
                1 for entity in artifacts.extracted_entities if entity.usability.classification == "usable_full"
            ),
            "usable_partial_entities": sum(
                1 for entity in artifacts.extracted_entities if entity.usability.classification == "usable_partial"
            ),
        },
        "acceptance_summary": summarize_acceptance(artifacts.extracted_entities, artifacts.sheet_summaries),
        "sheets": [serialize_sheet_summary(summary) for summary in artifacts.sheet_summaries],
        "structured_rows": [serialize_structured_row(row) for row in artifacts.structured_rows],
        "extracted_entities": [serialize_entity(entity) for entity in artifacts.extracted_entities],
        "ai_trace": serialize_ai_trace_from_sheet_summaries(artifacts.sheet_summaries),
        "global_warnings": artifacts.global_warnings,
        "processing_log": [event.to_dict() for event in artifacts.processing_log],
    }


def serialize_sheet_summary(summary: SheetSummary) -> dict[str, Any]:
    return {
        "sheet_name": summary.sheet_name,
        "sheet_index": summary.sheet_index,
        "status": summary.status,
        "detected_regions": summary.detected_regions,
        "candidate_regions": summary.candidate_regions,
        "warnings": summary.warnings,
    }


def serialize_entity(entity: ExtractedEntity) -> dict[str, Any]:
    original_columns = {
        header: safe_json_value(entity.raw_data[field_name])
        for field_name, header in entity.source.headers.items()
    }
    return {
        "entity_type": entity.entity_type,
        "entity_index": entity.entity_index,
        "source": {
            "sheet_name": entity.source.sheet_name,
            "sheet_index": entity.source.sheet_index,
            "header_row": entity.source.header_row,
            "row": entity.source.row,
            "columns": entity.source.columns,
            "headers": entity.source.headers,
            "cells": entity.source.cells,
            "range": entity.source.range,
            "metadata": {key: safe_json_value(value) for key, value in entity.source.metadata.items()},
        },
        "raw_data": {key: safe_json_value(value) for key, value in entity.raw_data.items()},
        "raw_original_columns": original_columns,
        "mapped_data": {key: safe_json_value(value) for key, value in entity.raw_data.items()},
        "applied_rules": entity.applied_rules,
        "classification": entity.usability.classification,
        "acceptance": entity.usability.to_dict(),
        "validation": entity.validation.to_dict(),
        "resolution_metadata": entity.resolution_metadata.to_dict(),
    }


def serialize_structured_row(row: StructuredRow) -> dict[str, Any]:
    return {
        "row_index": row.row_index,
        "row_role": row.row_role,
        "linked_entity_index": row.linked_entity_index,
        "source": {
            "sheet_name": row.source.sheet_name,
            "sheet_index": row.source.sheet_index,
            "header_row": row.source.header_row,
            "row": row.source.row,
            "columns": row.source.columns,
            "headers": row.source.headers,
            "cells": row.source.cells,
            "range": row.source.range,
            "metadata": {key: safe_json_value(value) for key, value in row.source.metadata.items()},
        },
        "raw_data": {key: safe_json_value(value) for key, value in row.raw_data.items()},
        "notes": row.notes,
    }


def serialize_ai_trace_from_sheet_summaries(sheet_summaries: list[SheetSummary]) -> dict[str, Any]:
    decisions: list[dict[str, Any]] = []
    for summary in sheet_summaries:
        for region in summary.detected_regions:
            ai_assist = region.get("ai_assist", {}) if isinstance(region, dict) else {}
            if not ai_assist.get("used"):
                continue
            decision_columns = []
            for item in ai_assist.get("decisions", []) or []:
                decision_columns.append(
                    {
                        "task": item.get("task"),
                        "field_name": item.get("field_name"),
                        "column_letter": item.get("column_letter"),
                        "column_index": item.get("column_index"),
                        "header_text": item.get("header_text"),
                        "confidence": item.get("confidence"),
                        "rationale": item.get("rationale"),
                    }
                )
            decisions.append(
                {
                    "sheet_name": summary.sheet_name,
                    "sheet_index": summary.sheet_index,
                    "range": region.get("range"),
                    "header_row": region.get("header_row"),
                    "provider": ai_assist.get("provider"),
                    "mode": ai_assist.get("mode"),
                    "notes": list(ai_assist.get("notes", []) or []),
                    "decisions": decision_columns,
                }
            )

    providers = sorted({decision["provider"] for decision in decisions if decision.get("provider")})
    if not decisions:
        return {
            "used": False,
            "providers": [],
            "message": "No se usó IA en este archivo.",
            "decisions": [],
        }
    return {
        "used": True,
        "providers": providers,
        "message": f"IA usada en {len(decisions)} región(es) para resolver ambigüedad o headers dudosos.",
        "decisions": decisions,
    }
