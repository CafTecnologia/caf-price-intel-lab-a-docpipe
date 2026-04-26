import math
from io import BytesIO

from openpyxl import load_workbook

from docpipe.budget_study.service import (
    BUDGET_STUDY_COLUMNS,
    build_budget_study_payload,
    format_budget_study_payload,
)
from docpipe.normalization.service import normalize_extraction_payload
from docpipe.web.exporter import export_budget_study_workbook


def _sample_extraction_payload() -> dict:
    return {
        "batch_summary": {"files_processed": 1},
        "results": [
            {
                "document_type": "excel",
                "uploaded_file_name": "licitacion.xlsx",
                "extracted_entities": [
                    {
                        "entity_index": 1,
                        "classification": "usable_full",
                        "raw_data": {
                            "numero_item": "2.1",
                            "numero_lote": "L-01",
                            "descripcion": "TONER HP 35A",
                            "ficha_tecnica": "Original",
                            "unidad": "Unidad",
                            "cantidad": "2",
                            "precio_unitario": "$ 100.000",
                            "precio_referencia": None,
                            "valor_total": "$ 200.000",
                            "iva_mode": "sin iva",
                        },
                        "raw_original_columns": {
                            "ITEM": "2.1",
                            "DESCRIPCION": "TONER HP 35A",
                            "CANTIDAD": "2",
                            "VALOR UNITARIO SIN IVA": "$ 100.000",
                        },
                        "source": {
                            "sheet_name": "Hoja1",
                            "row": 5,
                            "headers": {
                                "precio_unitario": "VALOR UNITARIO SIN IVA",
                                "valor_total": "VALOR TOTAL",
                            },
                        },
                        "resolution_metadata": {"confidence": 0.93},
                        "acceptance": {"reasons": []},
                        "validation": {"warnings": []},
                    },
                    {
                        "entity_index": 2,
                        "classification": "usable_partial",
                        "raw_data": {
                            "numero_item": "3",
                            "numero_lote": None,
                            "descripcion": "KIT PINCELES",
                            "ficha_tecnica": None,
                            "unidad": None,
                            "cantidad": "1",
                            "precio_unitario": None,
                            "precio_referencia": "$ 55.000",
                            "valor_total": "$ 55.000",
                            "iva_mode": None,
                        },
                        "raw_original_columns": {"DESCRIPCION": "KIT PINCELES", "VALOR MERCADO": "$ 55.000"},
                        "source": {
                            "sheet_name": "Hoja1",
                            "row": 6,
                            "headers": {
                                "precio_referencia": "VALOR MERCADO",
                                "valor_total": "VALOR TOTAL",
                            },
                        },
                        "resolution_metadata": {"confidence": 0.88},
                        "acceptance": {"reasons": []},
                        "validation": {"warnings": []},
                    },
                    {
                        "entity_index": 3,
                        "classification": "usable_partial",
                        "raw_data": {
                            "numero_item": None,
                            "numero_lote": None,
                            "descripcion": "PAPEL CARTA",
                            "ficha_tecnica": None,
                            "unidad": "Resma",
                            "cantidad": "2",
                            "precio_unitario": None,
                            "precio_referencia": None,
                            "valor_total": "$ 22.000",
                            "iva_mode": "con iva",
                        },
                        "raw_original_columns": {"DESCRIPCION": "PAPEL CARTA", "VALOR TOTAL CON IVA": "$ 22.000"},
                        "source": {
                            "sheet_name": "Hoja1",
                            "row": 7,
                            "headers": {
                                "valor_total": "VALOR TOTAL CON IVA",
                            },
                        },
                        "resolution_metadata": {"confidence": 0.81},
                        "acceptance": {"reasons": []},
                        "validation": {"warnings": []},
                    },
                ],
            }
        ],
    }


def test_budget_study_payload_maps_normalized_rows_into_template_structure():
    normalized = normalize_extraction_payload(_sample_extraction_payload())
    payload = build_budget_study_payload(normalized)

    assert payload["module"] == "budget_study"
    assert payload["columns"] == BUDGET_STUDY_COLUMNS
    assert payload["summary"]["rows_total"] == 3
    assert payload["summary"]["rows_with_reference"] == 3

    first, second, third = payload["rows"]
    assert first["descripcion_bien_servicio"] == "TONER HP 35A"
    assert first["precio_referencia"] == 100000
    assert first["tipo_valor_referencia"] == "sin_iva"
    assert first["referencia_total"] == 200000
    assert first["costo_unit"] is None
    assert first["tipo_costo_mercado"] is None
    assert first["costo_total"] is None
    assert first["precio_oferta_unit"] is None
    assert first["estado"] == "ready"
    assert any("Costo UNIT" in note for note in payload["summary"]["global_notes"])
    assert any("sin iva" in note.lower() for note in first["notas"])

    assert second["precio_referencia"] == 55000
    assert second["referencia_total"] == 55000
    assert second["estado"] == "ready"
    assert any("precio_referencia" in note for note in second["notas"])
    assert payload["summary"]["auto_item_rows"] == 1
    assert third["precio_referencia"] == 11000
    assert third["referencia_total"] == 22000
    assert third["estado"] == "ready"
    assert any("referencia derivada de total / cantidad" in note.lower() for note in third["notas"])


def test_budget_study_calculates_offer_fields_and_totals_from_manual_percentage():
    normalized = normalize_extraction_payload(_sample_extraction_payload())
    benchmark_payload = {
        "module": "benchmark",
        "rows": [
            {
                "item_uid": normalized["rows"][0]["item_uid"],
                "normalized_index": normalized["rows"][0]["normalized_index"],
                "costo_unitario_mercado": 90000,
                "vat_info": "sin_iva",
            }
        ],
    }
    current_budget_payload = {
        "module": "budget_study",
        "rows": [
            {
                "study_index": 1,
                "porcentaje_maximo_a_subir": 1.1,
                "trace": {
                    "item_uid": normalized["rows"][0]["item_uid"],
                    "normalized_index": normalized["rows"][0]["normalized_index"],
                },
            }
        ],
    }

    payload = build_budget_study_payload(
        normalized,
        benchmark_payload=benchmark_payload,
        budget_payload=current_budget_payload,
    )

    first = payload["rows"][0]
    assert first["costo_unit"] == 90000
    assert first["costo_total"] == 180000
    assert first["porcentaje_costo_x_ref"] == 0.9
    assert first["porcentaje_maximo_a_subir"] == 1.1
    assert math.isclose(first["trace"]["computed_pct_maximo_a_subir"], 1.1111111111, rel_tol=1e-6)
    assert first["aumento_ganancia_pct"] == 1.1
    assert math.isclose(first["precio_oferta_unit"], 99000, rel_tol=1e-9)
    assert math.isclose(first["precio_oferta_total"], 198000, rel_tol=1e-9)
    assert first["mayor_o_igual"] == "Sí"
    assert round(first["porcentaje_descuento"], 2) == 0.99
    assert payload["summary"]["total_cost"] == 180000.0
    assert math.isclose(payload["summary"]["total_offer"], 198000, rel_tol=1e-9)
    assert round(payload["summary"]["offer_vs_reference"], 2) == 0.71
    assert payload["summary"]["rows_with_offer"] == 1
    assert payload["summary"]["manual_adjustment_rows"] == 1


def test_budget_study_ignores_zero_market_cost_as_pending():
    normalized = normalize_extraction_payload(_sample_extraction_payload())
    benchmark_payload = {
        "module": "benchmark",
        "rows": [
            {
                "item_uid": normalized["rows"][0]["item_uid"],
                "normalized_index": normalized["rows"][0]["normalized_index"],
                "costo_unitario_mercado": 0,
                "vat_info": "sin_iva",
                "observaciones": "Precio inválido",
            }
        ],
    }

    payload = build_budget_study_payload(normalized, benchmark_payload=benchmark_payload)

    first = payload["rows"][0]
    assert first["costo_unit"] is None
    assert first["costo_total"] is None
    assert payload["summary"]["rows_with_market_cost"] == 0


def test_budget_study_formatting_preserves_canonical_rows_and_applies_display_preferences():
    normalized = normalize_extraction_payload(_sample_extraction_payload())
    payload = build_budget_study_payload(normalized)
    formatted = format_budget_study_payload(
        payload,
        {
            "decimal_separator": ",",
            "thousand_separator": ".",
            "null_label": "null",
        },
    )

    assert formatted["rows"][0]["precio_referencia"] == 100000
    assert formatted["display_rows"][0]["precio_referencia"] == "100.000"
    assert formatted["display_rows"][0]["tipo_valor_referencia"] == "sin_iva"
    assert formatted["display_rows"][0]["costo_unit"] == ""
    assert formatted["display_rows"][1]["referencia_total"] == "55.000"
    assert formatted["display_rows"][2]["precio_referencia"] == "11.000"


def test_budget_study_export_builds_expected_workbook_and_formulas():
    normalized = normalize_extraction_payload(_sample_extraction_payload())
    first_row = normalized["rows"][0]
    current_budget_payload = {
        "module": "budget_study",
        "rows": [
            {
                "study_index": 1,
                "aumento_ganancia_pct": 1.15,
                "trace": {
                    "item_uid": first_row["item_uid"],
                    "normalized_index": first_row["normalized_index"],
                },
            }
        ],
    }
    payload = format_budget_study_payload(build_budget_study_payload(normalized, budget_payload=current_budget_payload))
    content = export_budget_study_workbook(payload)
    workbook = load_workbook(filename=BytesIO(content), data_only=False, read_only=False)

    assert workbook.sheetnames == ["Presupuesto", "UTILIDADES", "OFERTA Economica a presentar"]

    presupuesto = workbook["Presupuesto"]
    assert presupuesto["A1"].value == "Archivo fuente"
    assert presupuesto["D2"].value == "TONER HP 35A"
    assert presupuesto["H2"].value == 100000
    assert presupuesto["G2"].value is None
    assert presupuesto["M2"].value == 1.15
    assert presupuesto["I2"].value == '=IF(OR(H2="",F2=""),"",H2*F2)'
    assert presupuesto["T2"].value == "=SUM(I:I)"
    assert presupuesto["T3"].value is None
    assert presupuesto["H4"].value == 11000

    oferta = workbook["OFERTA Economica a presentar"]
    assert oferta["A2"].value == "=Presupuesto!C2"
    assert oferta["G2"].value == '=IF(OR(F2="",C2=""),"",F2*C2)'


def test_budget_study_autonumbers_missing_items_and_hides_nulls_in_display():
    normalized = normalize_extraction_payload(_sample_extraction_payload())
    normalized["rows"][1]["numero_item"] = None

    payload = build_budget_study_payload(normalized)
    formatted = format_budget_study_payload(
        payload,
        {
            "decimal_separator": ",",
            "thousand_separator": ".",
            "null_label": "null",
            "hide_decimals": True,
        },
    )

    assert payload["rows"][1]["numero_item"] == "2"
    assert payload["rows"][1]["numero_item_autogenerado"] is True
    assert payload["summary"]["auto_item_rows"] == 2
    assert payload["summary"]["item_header_label"].startswith("No. item")
    assert formatted["display_rows"][1]["numero_item"] == "2"
    assert formatted["display_rows"][1]["numero_lote"] == ""
    assert formatted["display_rows"][1]["costo_unit"] == ""


def test_budget_study_summary_exposes_declared_total_alerts():
    normalized = normalize_extraction_payload(_sample_extraction_payload())
    normalized["summary"]["declared_totals"] = [
        {"page_number": 9, "amount": 999999, "matched_keywords": ["valor estimado"]}
    ]

    payload = build_budget_study_payload(normalized)

    assert payload["summary"]["declared_totals"][0]["amount"] == 999999
    assert payload["summary"]["reconciliation_alerts"][0]["kind"] == "declared_total_budget_gap"
    assert payload["summary"]["reconciliation_alerts"][0]["level"] == "info"


def test_budget_study_carries_vat_context_from_normalization_and_benchmark():
    normalized = normalize_extraction_payload(_sample_extraction_payload())
    benchmark_payload = {
        "module": "benchmark",
        "rows": [
            {
                "item_uid": normalized["rows"][0]["item_uid"],
                "normalized_index": normalized["rows"][0]["normalized_index"],
                "costo_unitario_mercado": 119000,
                "vat_info": "con_iva",
                "source_summary": "proveedor local",
                "confidence": 0.84,
            }
        ],
    }

    payload = build_budget_study_payload(normalized, benchmark_payload=benchmark_payload)

    first = payload["rows"][0]
    assert first["tipo_valor_referencia"] == "sin_iva"
    assert first["tipo_costo_mercado"] == "con_iva"


def test_budget_study_keeps_small_gap_as_data_warning():
    normalized = normalize_extraction_payload(_sample_extraction_payload())
    normalized["summary"]["declared_totals"] = [
        {"page_number": 35, "amount": 276500, "matched_keywords": ["valor estimado", "incluido iva"]}
    ]

    payload = build_budget_study_payload(normalized)

    assert payload["summary"]["total_reference"] == 277000.0
    assert payload["summary"]["reconciliation_alerts"][0]["kind"] == "declared_total_small_mismatch"
    assert payload["summary"]["reconciliation_alerts"][0]["level"] == "warning"
