from docpipe.application.result_serializer import serialize_pipeline_result
from docpipe.core.models import (
    ExtractedEntity,
    PipelineArtifacts,
    ResolutionMetadata,
    SheetSummary,
    SourceTrace,
    StructuredRow,
    ValidationOutcome,
    WorkbookData,
)
from docpipe.core.usability import assess_entity_usability


def test_serializer_shapes_raw_payload():
    workbook = WorkbookData(
        file_name="archivo.xlsx",
        file_path="C:/tmp/archivo.xlsx",
        extension=".xlsx",
        size_bytes=100,
        sheets=[],
    )
    entity = ExtractedEntity(
        entity_type="item",
        entity_index=1,
        source=SourceTrace(
            sheet_name="Hoja1",
            sheet_index=0,
            header_row=4,
            row=5,
            columns={"descripcion": "B"},
            headers={"descripcion": "Descripcion tecnica"},
            cells=["B5", "C5"],
            range="B5:C5",
        ),
        raw_data={"descripcion": "Mouse", "cantidad": "2"},
        applied_rules=["descripcion:uppercase", "cantidad:parse_number"],
        validation=ValidationOutcome(),
        resolution_metadata=ResolutionMetadata(confidence=0.95),
        usability=assess_entity_usability(
            type(
                "EntityConfigStub",
                (),
                {
                    "fields": {
                        "descripcion": type("Field", (), {"role": "description"})(),
                        "cantidad": type("Field", (), {"role": "quantity"})(),
                        "precio_unitario": type("Field", (), {"role": "economic"})(),
                    }
                },
            )(),
            {"descripcion": "MOUSE", "cantidad": 2, "precio_unitario": 10},
        ),
    )
    payload = serialize_pipeline_result(
        PipelineArtifacts(
            workbook=workbook,
            sheet_summaries=[SheetSummary(sheet_name="Hoja1", sheet_index=0, status="processed")],
            extracted_entities=[entity],
            structured_rows=[
                StructuredRow(
                    row_index=4,
                    row_role="group_header",
                    source=SourceTrace(
                        sheet_name="Hoja1",
                        sheet_index=0,
                        header_row=4,
                        row=4,
                        columns={"descripcion": "B"},
                        headers={"descripcion": "Descripcion tecnica"},
                        cells=["B4"],
                        range="B4",
                    ),
                    raw_data={"descripcion": "Perifericos"},
                    notes=["Detected as structural title/group row"],
                )
            ],
            global_warnings=[],
            processing_log=[],
        )
    )

    assert payload["document_type"] == "excel"
    assert payload["processing_summary"]["entities_extracted"] == 1
    assert payload["processing_summary"]["structured_rows_detected"] == 1
    assert payload["extracted_entities"][0]["mapped_data"]["cantidad"] == "2"
    assert payload["extracted_entities"][0]["raw_original_columns"]["Descripcion tecnica"] == "Mouse"
    assert payload["extracted_entities"][0]["source"]["cells"] == ["B5", "C5"]
    assert payload["extracted_entities"][0]["source"]["headers"]["descripcion"] == "Descripcion tecnica"
    assert payload["extracted_entities"][0]["classification"] == "usable_full"
    assert payload["structured_rows"][0]["row_role"] == "group_header"
    assert payload["structured_rows"][0]["raw_data"]["descripcion"] == "Perifericos"
    assert payload["ai_trace"]["used"] is False
    assert "lab_metrics" not in payload


def test_serializer_exposes_controlled_ai_trace():
    workbook = WorkbookData(
        file_name="archivo_ai.xlsx",
        file_path="C:/tmp/archivo_ai.xlsx",
        extension=".xlsx",
        size_bytes=100,
        sheets=[],
    )
    payload = serialize_pipeline_result(
        PipelineArtifacts(
            workbook=workbook,
            sheet_summaries=[
                SheetSummary(
                    sheet_name="Hoja2",
                    sheet_index=1,
                    status="processed",
                    detected_regions=[
                        {
                            "range": "A1:H20",
                            "header_row": 2,
                            "ai_assist": {
                                "used": True,
                                "provider": "deepseek",
                                "mode": "auto",
                                "notes": ["Resolved only by choosing among provided columns."],
                                "decisions": [
                                    {
                                        "task": "resolve_header_ambiguity",
                                        "field_name": "valor_total",
                                        "column_index": 8,
                                        "column_letter": "H",
                                        "header_text": "VALOR TOTAL CON IVA (PROMEDIO)",
                                        "confidence": 0.91,
                                        "rationale": "Chosen because it is the final total reference column.",
                                    }
                                ],
                            },
                        }
                    ],
                )
            ],
            extracted_entities=[],
            structured_rows=[],
            global_warnings=[],
            processing_log=[],
        )
    )

    assert payload["ai_trace"]["used"] is True
    assert payload["ai_trace"]["providers"] == ["deepseek"]
    assert payload["ai_trace"]["decisions"][0]["sheet_name"] == "Hoja2"
    assert payload["ai_trace"]["decisions"][0]["decisions"][0]["field_name"] == "valor_total"
