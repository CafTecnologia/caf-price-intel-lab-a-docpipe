from __future__ import annotations

from docpipe.core.config import load_pipeline_config
from docpipe.core.models import CellData, SheetData
from docpipe.excel.detection.table_detector import detect_regions, detect_regions_with_diagnostics


def test_detect_regions_supports_three_row_headers_for_pdf_style_tables():
    config = load_pipeline_config(
        data={
            "version": "1.0",
            "sheet_selection": {"min_non_empty_rows": 1},
            "ai_assist": {"enabled": False},
            "entities": [
                {
                    "entity_type": "item",
                    "header_min_matches": 2,
                    "fields": {
                        "descripcion": {
                            "aliases": ["descripcion", "actividades detalladas del proyecto"],
                            "role": "description",
                            "required": True,
                        },
                        "cantidad": {"aliases": ["cantidad", "cant"], "role": "quantity"},
                        "unidad": {"aliases": ["unidad", "unidad de medida"], "role": "auxiliary"},
                        "precio_unitario": {"aliases": ["precio unitario", "vr unitario"], "role": "economic"},
                        "valor_total": {"aliases": ["valor total", "vr total"], "role": "economic"},
                        "numero_item": {"aliases": ["item"], "role": "identifier"},
                    },
                }
            ],
        }
    )
    sheet = SheetData(
        name="PDF p29_t2",
        index=28,
        rows=[
            [CellData(1, 1, "ITEM"), CellData(1, 2, "ACTIVIDADES DETALLADAS DEL PROYECTO"), CellData(1, 3, "UNIDAD"), CellData(1, 4, "CANTI DAD"), CellData(1, 5, "VR. UNITARIO"), CellData(1, 6, "VR. TOTAL")],
            [CellData(2, 1, ""), CellData(2, 2, ""), CellData(2, 3, "DE"), CellData(2, 4, ""), CellData(2, 5, ""), CellData(2, 6, "")],
            [CellData(3, 1, ""), CellData(3, 2, ""), CellData(3, 3, "MEDIDA"), CellData(3, 4, ""), CellData(3, 5, ""), CellData(3, 6, "")],
            [CellData(4, 1, "1.1.9"), CellData(4, 2, "Adquisición de servidor de respaldo"), CellData(4, 3, "Unidad"), CellData(4, 4, "1"), CellData(4, 5, "$69.881.611"), CellData(4, 6, "$69.881.611")],
        ],
    )

    regions = detect_regions(sheet, config.entities)

    assert regions
    assert regions[0].usability.classification == "usable_full"
    bound_fields = {binding.field_name for binding in regions[0].columns}
    assert {"descripcion", "unidad", "cantidad", "precio_unitario", "valor_total"} <= bound_fields


def test_detect_regions_prefers_table_over_administrative_block():
    config = load_pipeline_config(
        data={
            "version": "1.0",
            "sheet_selection": {"min_non_empty_rows": 1},
            "ai_assist": {"enabled": False},
            "entities": [
                {
                    "entity_type": "item",
                    "header_min_matches": 2,
                    "fields": {
                        "descripcion": {"aliases": ["descripcion", "descripcion del bien y o servicio"], "role": "description", "required": True},
                        "cantidad": {"aliases": ["cantidad", "necesidad"], "role": "quantity"},
                        "unidad": {"aliases": ["unidad", "unidad medida"], "role": "auxiliary"},
                        "precio_unitario": {"aliases": ["precio unitario", "precio unitario de referencia"], "role": "economic"},
                        "numero_item": {"aliases": ["item"], "role": "identifier"},
                    },
                }
            ],
        }
    )
    sheet = SheetData(
        name="Hoja1",
        index=0,
        rows=[
            [CellData(1, 1, "NÚMERO DE IDENTIFICACIÓN")],
            [CellData(2, 1, "123456")],
            [],
            [CellData(4, 1, "ITEM"), CellData(4, 2, "DESCRIPCIÓN DEL BIEN Y/O SERVICIO"), CellData(4, 3, "UNIDAD MEDIDA"), CellData(4, 4, "NECESIDAD"), CellData(4, 5, "PRECIO UNITARIO DE REFERENCIA")],
            [CellData(5, 1, "1"), CellData(5, 2, "Cable VGA"), CellData(5, 3, "UNIDAD"), CellData(5, 4, "1"), CellData(5, 5, "19500")],
        ],
    )

    regions, diagnostics = detect_regions_with_diagnostics(sheet, config.entities)

    assert regions
    assert regions[0].header_row == 4
    assert regions[0].usability.classification == "usable_full"
    assert any(str(item.get("range", "")).startswith("A1") for item in diagnostics)
