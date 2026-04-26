from __future__ import annotations

from typing import Any

from docpipe.application.result_serializer import (
    serialize_ai_trace_from_sheet_summaries,
    serialize_entity,
    serialize_structured_row,
)
from docpipe.core.models import ExtractedEntity, ProcessingEvent, SheetSummary, StructuredRow
from docpipe.core.usability import summarize_acceptance
from docpipe.pdf.models import PDFDocumentData, PDFSectionCandidate


def serialize_pdf_pipeline_result(
    *,
    document: PDFDocumentData,
    page_summaries: list[SheetSummary],
    sections: list[PDFSectionCandidate],
    extracted_entities: list[ExtractedEntity],
    structured_rows: list[StructuredRow],
    global_warnings: list[str],
    processing_log: list[ProcessingEvent],
    lab_metrics: dict[str, Any] | None = None,
) -> dict[str, Any]:
    warnings_count = len(global_warnings) + sum(
        len(entity.validation.warnings) for entity in extracted_entities
    )
    return {
        "document_type": "pdf",
        "file_name": document.file_name,
        "file_metadata": {
            "extension": document.extension,
            "path": document.file_path,
            "size_bytes": document.size_bytes,
            "page_count": document.page_count,
            "metadata": document.metadata,
        },
        "processing_summary": {
            "sheets_total": 0,
            "sheets_processed": 0,
            "pages_total": document.page_count,
            "pages_processed": sum(1 for summary in page_summaries if summary.status == "processed"),
            "entities_extracted": len(extracted_entities),
            "structured_rows_detected": len(structured_rows),
            "warnings_count": warnings_count,
            "usable_full_entities": sum(
                1 for entity in extracted_entities if entity.usability.classification == "usable_full"
            ),
            "usable_partial_entities": sum(
                1 for entity in extracted_entities if entity.usability.classification == "usable_partial"
            ),
        },
        "acceptance_summary": summarize_acceptance(extracted_entities, page_summaries),
        "sheets": [],
        "pages": [
            {
                "page_number": summary.sheet_index + 1,
                "page_label": summary.sheet_name,
                "status": summary.status,
                "detected_regions": summary.detected_regions,
                "warnings": summary.warnings,
            }
            for summary in page_summaries
        ],
        "sections": [
            {
                "section_id": section.section_id,
                "page_number": section.page_number,
                "title": section.title,
                "score": section.score,
                "matched_keywords": section.matched_keywords,
            }
            for section in sections
        ],
        "structured_rows": [serialize_structured_row(row) for row in structured_rows],
        "extracted_entities": [serialize_entity(entity) for entity in extracted_entities],
        "ai_trace": serialize_ai_trace_from_sheet_summaries(page_summaries),
        "global_warnings": global_warnings,
        "processing_log": [event.to_dict() for event in processing_log],
        "lab_metrics": lab_metrics or {},
    }
