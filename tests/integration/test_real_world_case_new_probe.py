from __future__ import annotations

from pathlib import Path

import pytest

from docpipe.application.excel_pipeline import ExcelDocumentPipeline
from docpipe.core.config import load_pipeline_config
from docpipe.testing.golden import build_canonical_entities, compare_case_to_golden


ROOT = Path(__file__).resolve().parents[2]
SOURCE_FILE = Path(r"C:\Users\Cande\Downloads\Pruebas app\6.1 analisis de cotizaciones  BSPB 19 03 2026 (2).xlsx")
EXPECTED_FILE = Path(r"C:\Users\Cande\Downloads\Pruebas app\resultado esperado nueva prueba 1.xlsx")


@pytest.mark.skipif(not SOURCE_FILE.exists() or not EXPECTED_FILE.exists(), reason="Real-world comparison files not available")
def test_real_world_workbook_matches_expected_reference():
    config = load_pipeline_config(ROOT / "config" / "excel_items.rules.json")
    pipeline = ExcelDocumentPipeline(config=config)

    actual = pipeline.process(SOURCE_FILE)
    expected = pipeline.process(EXPECTED_FILE)

    report = compare_case_to_golden(
        actual_result=actual,
        expected_case={
            "file_name": SOURCE_FILE.name,
            "expected": {
                "entities_extracted": expected["processing_summary"]["entities_extracted"],
                "acceptance_status": expected["acceptance_summary"]["overall_status"],
                "processed_sheets": [sheet["sheet_name"] for sheet in actual["sheets"] if sheet["status"] == "processed"],
                "required_headers": [],
            },
        },
        expected_entities=build_canonical_entities(expected),
        business_fields=("numero_item", "descripcion", "unidad", "cantidad", "valor_total"),
    )

    assert report.passed, report.to_dict()
