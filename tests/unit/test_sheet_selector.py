from __future__ import annotations

from docpipe.core.config import load_pipeline_config
from docpipe.core.models import CellData, SheetData
from docpipe.excel.detection.sheet_selector import select_candidate_sheets


def test_select_candidate_sheets_prefers_presupuesto_over_support_sheets():
    config = load_pipeline_config(
        data={
            "version": "1.0",
            "sheet_selection": {"min_non_empty_rows": 1},
            "ai_assist": {"enabled": False},
            "entities": [
                {
                    "entity_type": "item",
                    "fields": {
                        "descripcion": {"aliases": ["descripcion"], "role": "description", "required": True},
                    },
                }
            ],
        }
    )
    sheets = [
        SheetData(
            name="Presupuesto",
            index=0,
            rows=[
                [CellData(1, 1, "Item"), CellData(1, 2, "Descripción")],
                [CellData(2, 1, "1"), CellData(2, 2, "Cable UTP")],
            ],
        ),
        SheetData(
            name="UTILIDADES",
            index=1,
            rows=[
                [CellData(1, 1, "Resumen")],
                [CellData(2, 1, "Presupuesto")],
            ],
        ),
        SheetData(
            name="OFERTA Economica a presentar",
            index=2,
            rows=[
                [CellData(1, 1, "Item"), CellData(1, 2, "Descripción")],
                [CellData(2, 1, "1"), CellData(2, 2, "Cable UTP")],
            ],
        ),
    ]

    selected, warnings = select_candidate_sheets(sheets, config)

    assert [sheet.name for sheet in selected] == ["Presupuesto"]
    assert any("stronger presupuesto sheet" in warning for warning in warnings[1])
    assert any("stronger presupuesto sheet" in warning for warning in warnings[2])
