from __future__ import annotations

from pathlib import Path

import pytest

from docpipe.application.excel_pipeline import ExcelDocumentPipeline
from docpipe.core.config import load_pipeline_config


ROOT = Path(__file__).resolve().parents[2]
SOURCE_FILE = Path(r"C:\Users\Cande\Downloads\Pruebas app\FORMULARIO No 4. VALORACION PROPUESTA ECONOMICA-TONER.xlsx")


@pytest.mark.skipif(not SOURCE_FILE.exists(), reason="Real-world toner workbook not available")
def test_real_world_toner_case_keeps_structural_rows_but_extracts_only_item_rows():
    config = load_pipeline_config(ROOT / "config" / "excel_items.rules.json")
    pipeline = ExcelDocumentPipeline(config=config)

    result = pipeline.process(SOURCE_FILE)

    assert result["processing_summary"]["entities_extracted"] == 26
    assert result["processing_summary"]["structured_rows_detected"] >= 30
    assert result["processing_summary"]["usable_partial_entities"] == 0

    first = result["extracted_entities"][0]
    assert first["mapped_data"]["numero_item"] == "2.1"
    assert "Tn414 Tn-414 - ORIGINAL" in first["mapped_data"]["descripcion"]

    structured_rows = result["structured_rows"]
    assert structured_rows
    assert structured_rows[0]["row_role"] == "group_header"
    assert "KONICA MINOLTA BITZUB 363" in structured_rows[0]["raw_data"]["descripcion"]

    continuation_rows = [row for row in structured_rows if row["row_role"] == "continuation_row"]
    assert continuation_rows
    assert continuation_rows[0]["linked_entity_index"] == 2

    item_rows = [row for row in structured_rows if row["row_role"] == "item_row"]
    assert len(item_rows) == result["processing_summary"]["entities_extracted"]
    assert item_rows[0]["linked_entity_index"] == first["entity_index"]
