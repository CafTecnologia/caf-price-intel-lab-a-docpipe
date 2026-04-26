from __future__ import annotations

from typing import Any

from docpipe.odoo.contracts import OdooProcessingRecord


def build_processing_record(raw_result: dict[str, Any], attachment_id: int | None = None) -> OdooProcessingRecord:
    return OdooProcessingRecord(
        model="document.extraction.run",
        values={
            "name": raw_result["file_name"],
            "document_type": raw_result["document_type"],
            "raw_payload": raw_result,
            "warnings_count": raw_result["processing_summary"]["warnings_count"],
            "entities_extracted": raw_result["processing_summary"]["entities_extracted"],
            "attachment_id": attachment_id,
        },
    )
