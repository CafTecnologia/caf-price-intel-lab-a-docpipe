from io import BytesIO

from openpyxl import load_workbook

from docpipe.ai.contracts import AINormalizationDecision, AINormalizationResponse
from docpipe.normalization.service import (
    MANUAL_NORMALIZATION_COLUMNS,
    _build_normalization_ai_candidate,
    build_manual_normalized_payload,
    NORMALIZED_COLUMNS,
    build_reconciliation_alerts,
    format_normalized_payload,
    format_numeric_value,
    normalize_extraction_payload,
    parse_manual_normalization_workbook,
)
from docpipe.web.exporter import export_normalization_template_workbook, export_normalized_table_to_excel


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
                            "numero_item": None,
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
                        "acceptance": {"reasons": ["Description found but no identifiable economic value was extracted"]},
                        "validation": {"warnings": []},
                    },
                    {
                        "entity_index": 3,
                        "classification": "usable_partial",
                        "raw_data": {
                            "numero_item": "3",
                            "numero_lote": None,
                            "descripcion": "PAPEL CARTA",
                            "ficha_tecnica": None,
                            "unidad": "Resma",
                            "cantidad": "1",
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
                        "acceptance": {"reasons": ["Description found but no identifiable economic value was extracted"]},
                        "validation": {"warnings": []},
                    },
                ],
            }
        ],
    }


def test_normalization_uses_stringified_extraction_clues_to_preserve_total_semantics():
    payload = {
        "batch_summary": {"files_processed": 1},
        "results": [
            {
                "document_type": "pdf",
                "uploaded_file_name": "e-sector.pdf",
                "extracted_entities": [
                    {
                        "entity_index": 1,
                        "classification": "usable_full",
                        "raw_data": {
                            "descripcion": "Grasa de potro x 500",
                            "cantidad": "1",
                            "precio_unitario": None,
                            "precio_referencia": "$ 23.392",
                            "valor_total": None,
                        },
                        "raw_original_columns": {
                            "DESCRIPCION": "Grasa de potro x 500",
                            "CANTID AD": "1",
                            "VALOR MERCADO": "$ 23.392",
                        },
                        "source": {
                            "sheet_name": "PDF p22_t1",
                            "row": 94,
                            "headers": {
                                "descripcion": "DESCRIPCION",
                                "cantidad": "CANTID AD",
                                "precio_referencia": "VALOR MERCADO",
                            },
                            "metadata": {
                                "extraction_clues": "{'header_text': 'VALOR MERCADO', 'signals': ['ambiguous_market_header', 'declared_total_detected'], 'footer_totals': [], 'declared_totals': [{'page_number': 35, 'amount': 48726108}], 'sampled_rows': 137, 'quantity_gt_one_ratio': 0.9927, 'suggested_rebindings': [{'from': 'precio_referencia', 'to': 'valor_total', 'confidence': 0.78, 'reason': 'Header behaves like aggregate total'}], 'source_pages': [22, 23, 24]}"
                            },
                        },
                        "resolution_metadata": {"confidence": 0.97},
                        "acceptance": {"reasons": []},
                        "validation": {"warnings": []},
                    }
                ],
            }
        ],
    }

    normalized = normalize_extraction_payload(payload)
    row = normalized["rows"][0]

    assert row["valor_unitario"] is None
    assert row["valor_total"] == 23392
    assert row["trace"]["base_economica"] == "valor_total"
    assert normalized["summary"]["declared_totals"][0]["amount"] == 48726108
    assert normalized["summary"]["reconciliation_alerts"][0]["kind"] == "declared_total_mismatch"


def test_normalization_module_shapes_target_table_without_calculating_values():
    normalized = normalize_extraction_payload(_sample_extraction_payload())

    assert normalized["module"] == "normalization"
    assert normalized["summary"]["rows_total"] == 3
    assert normalized["summary"]["ready_rows"] == 3
    assert normalized["summary"]["review_rows"] == 0

    first, second, third = normalized["rows"]
    assert first["numero_item"] == "2.1"
    assert first["nombre_descripcion"] == "TONER HP 35A"
    assert first["valor_unitario"] == 100000
    assert first["tipo_valor_unitario"] == "sin_iva"
    assert first["valor_unitario_con_iva"] is None

    assert second["valor_unitario"] == 55000
    assert second["trace"]["valor_unitario_origen"] == "precio_referencia"
    assert second["estado"] == "ready"

    assert third["valor_unitario"] is None
    assert third["valor_total"] == 22000
    assert third["estado"] == "ready"
    assert third["trace"]["base_economica"] == "valor_total"
    assert any("valor total sin valor unitario" in note.lower() for note in third["notas"])


def test_normalization_ignores_tax_column_as_total_and_derives_unit_value_with_iva():
    payload = {
        "results": [
            {
                "document_type": "excel",
                "uploaded_file_name": "oferta.xlsx",
                "extracted_entities": [
                    {
                        "entity_index": 1,
                        "classification": "usable_full",
                        "raw_data": {
                            "numero_item": "1",
                            "descripcion": "Multímetro",
                            "cantidad": 1,
                            "unidad": "UN",
                            "precio_unitario": 99069.5,
                            "valor_total": 18823.205,
                        },
                        "raw_original_columns": {
                            "ITEM": 1,
                            "DESCRIPCIÓN": "Multímetro",
                            "VALOR UNITARIO": 99069.5,
                            "IVA": 18823.205,
                        },
                        "source": {
                            "sheet_name": "Hoja1",
                            "row": 4,
                            "headers": {
                                "numero_item": "ITEM",
                                "descripcion": "DESCRIPCIÓN",
                                "cantidad": "CANTIDAD",
                                "unidad": "UNIDAD",
                                "precio_unitario": "VALOR UNITARIO",
                                "valor_total": "IVA",
                            },
                        },
                        "resolution_metadata": {"confidence": 0.98},
                        "acceptance": {"reasons": []},
                        "validation": {"warnings": []},
                    }
                ],
            }
        ]
    }

    normalized = normalize_extraction_payload(payload)
    row = normalized["rows"][0]

    assert row["valor_unitario"] == 99069.5
    assert row["tipo_valor_unitario"] == "sin_iva"
    assert row["valor_unitario_con_iva"] == 117892.705
    assert row["valor_total"] is None
    assert row["estado"] == "ready"
    assert row["trace"]["tax_component"] == 18823.205
    assert any("iva" in note.lower() for note in row["notas"])


def test_normalization_ignores_aggregate_market_totals_that_are_not_line_totals():
    payload = {
        "results": [
            {
                "document_type": "excel",
                "uploaded_file_name": "mercado.xlsx",
                "extracted_entities": [
                    {
                        "entity_index": 1,
                        "classification": "usable_full",
                        "raw_data": {
                            "descripcion": "Memoria RAM 16GB DDR4",
                            "cantidad": 8,
                            "unidad": "UND",
                            "precio_unitario": 28272,
                            "valor_total": 1744361.2443681061,
                        },
                        "raw_original_columns": {
                            "DESCRIPCIÓN": "Memoria RAM 16GB DDR4",
                            "VALOR UNITARIO": 28272,
                            "5 COTIZACIONES VALOR TOTAL": 1744361.2443681061,
                        },
                        "source": {
                            "sheet_name": "Mercado",
                            "row": 15,
                            "headers": {
                                "descripcion": "DESCRIPCIÓN",
                                "cantidad": "CANTIDAD",
                                "unidad": "UNIDAD",
                                "precio_unitario": "VALOR UNITARIO",
                                "valor_total": "5 COTIZACIONES VALOR TOTAL",
                            },
                        },
                        "resolution_metadata": {"confidence": 0.95},
                        "acceptance": {"reasons": []},
                        "validation": {"warnings": []},
                    }
                ],
            }
        ]
    }

    normalized = normalize_extraction_payload(payload)
    row = normalized["rows"][0]

    assert row["valor_unitario"] == 28272
    assert row["valor_total"] is None
    assert row["estado"] == "ready"
    assert any("cotizaciones" in note.lower() or "referencia" in note.lower() for note in row["notas"])


def test_normalization_marks_reference_zero_without_price_as_review():
    payload = {
        "results": [
            {
                "document_type": "excel",
                "uploaded_file_name": "referencia.xlsx",
                "extracted_entities": [
                    {
                        "entity_index": 1,
                        "classification": "usable_full",
                        "raw_data": {
                            "numero_item": "1",
                            "descripcion": "Macbook",
                            "cantidad": 1,
                            "precio_unitario": None,
                            "valor_total": 0,
                        },
                        "raw_original_columns": {
                            "Item": 1,
                            "DESCRIPCIÓN DEL BIEN Y/O SERVICIO": "Macbook",
                            "PRECIO DE REFERENCIA": None,
                            "REFERENCIA total": 0,
                        },
                        "source": {
                            "sheet_name": "Presupuesto",
                            "row": 7,
                            "headers": {
                                "numero_item": "Item",
                                "descripcion": "DESCRIPCIÓN DEL BIEN Y/O SERVICIO",
                                "cantidad": "Cantidad",
                                "precio_unitario": "PRECIO DE REFERENCIA",
                                "valor_total": "REFERENCIA total",
                            },
                        },
                        "resolution_metadata": {"confidence": 0.9},
                        "acceptance": {"reasons": []},
                        "validation": {"warnings": []},
                    }
                ],
            }
        ]
    }

    normalized = normalize_extraction_payload(payload)
    row = normalized["rows"][0]

    assert row["valor_unitario"] is None
    assert row["valor_total"] is None
    assert row["estado"] == "needs_review"
    assert any("placeholder" in note.lower() or "valor unitario utilizable" in note.lower() for note in row["notas"])


def test_normalization_ai_support_promotes_reference_unitary_for_ambiguous_review_rows():
    class FakeAIProvider:
        provider_name = "fake-ai"

        def normalize_rows(self, request):
            return AINormalizationResponse(
                provider_name=self.provider_name,
                decisions=(
                    AINormalizationDecision(
                        case_id=request.cases[0].case_id,
                        confidence=0.91,
                        precio_referencia_role="unit_price",
                        valor_total_role="unknown",
                        tipo_valor_unitario="sin_iva",
                        quantity_status="trusted",
                        notes=("La referencia se comporta como valor unitario techo.",),
                    ),
                ),
            )

    payload = {
        "results": [
            {
                "document_type": "excel",
                "uploaded_file_name": "ambigua.xlsx",
                "extracted_entities": [
                    {
                        "entity_index": 1,
                        "classification": "usable_partial",
                        "raw_data": {
                            "numero_item": "1",
                            "descripcion": "Sensor de temperatura",
                            "cantidad": 2,
                            "precio_referencia": 125000,
                            "valor_total": None,
                        },
                        "raw_original_columns": {
                            "Item": 1,
                            "Descripción": "Sensor de temperatura",
                            "Valor de referencia": 125000,
                        },
                        "source": {
                            "sheet_name": "Mercado",
                            "row": 12,
                            "headers": {
                                "descripcion": "Descripción",
                                "cantidad": "Cantidad",
                                "precio_referencia": "Valor de referencia",
                            },
                            "metadata": {
                                "extraction_clues": {
                                    "suggested_rebindings": [
                                        {
                                            "from": "precio_referencia",
                                            "to": "valor_total",
                                            "confidence": 0.82,
                                            "reason": "Header looked aggregate during extraction.",
                                        }
                                    ]
                                }
                            },
                        },
                        "resolution_metadata": {"confidence": 0.82},
                        "acceptance": {"reasons": ["Description found but no identifiable economic value was extracted"]},
                        "validation": {"warnings": []},
                    }
                ],
            }
        ]
    }

    normalized = normalize_extraction_payload(payload, ai_provider=FakeAIProvider(), ai_mode="ai_measured")
    row = normalized["rows"][0]

    assert row["valor_unitario"] == 125000
    assert row["valor_total"] is None
    assert row["tipo_valor_unitario"] == "sin_iva"
    assert row["estado"] == "ready"
    assert normalized["summary"]["ai_assist"]["rows_adjusted"] == 1
    assert row["trace"]["ai_normalization"]["applied"] is True
    assert row["trace"]["ai_normalization"]["decision"]["precio_referencia_role"] == "unit_price"


def test_normalization_ai_support_respects_confidence_threshold():
    class FakeAIProvider:
        provider_name = "fake-ai"

        def normalize_rows(self, request):
            return AINormalizationResponse(
                provider_name=self.provider_name,
                decisions=(
                    AINormalizationDecision(
                        case_id=request.cases[0].case_id,
                        confidence=0.41,
                        precio_referencia_role="unit_price",
                        notes=("Confianza débil.",),
                    ),
                ),
            )

    payload = {
        "results": [
            {
                "document_type": "excel",
                "uploaded_file_name": "ambigua.xlsx",
                "extracted_entities": [
                    {
                        "entity_index": 1,
                        "classification": "usable_partial",
                        "raw_data": {
                            "descripcion": "Actuador",
                            "cantidad": 1,
                            "precio_referencia": 88000,
                        },
                        "source": {
                            "sheet_name": "Mercado",
                            "row": 8,
                            "headers": {
                                "descripcion": "Descripción",
                                "cantidad": "Cantidad",
                                "precio_referencia": "Referencia comercial",
                            },
                            "metadata": {
                                "extraction_clues": {
                                    "suggested_rebindings": [
                                        {
                                            "from": "precio_referencia",
                                            "to": "valor_total",
                                            "confidence": 0.75,
                                            "reason": "Header looked aggregate during extraction.",
                                        }
                                    ]
                                }
                            },
                        },
                        "resolution_metadata": {"confidence": 0.76},
                        "acceptance": {"reasons": ["Description found but no identifiable economic value was extracted"]},
                        "validation": {"warnings": []},
                    }
                ],
            }
        ]
    }

    normalized = normalize_extraction_payload(payload, ai_provider=FakeAIProvider(), ai_mode="ai_measured")
    row = normalized["rows"][0]

    assert row["valor_unitario"] is None
    assert row["valor_total"] == 88000
    assert row["estado"] == "ready"
    assert normalized["summary"]["ai_assist"]["rows_adjusted"] == 0
    assert row["trace"]["ai_normalization"]["applied"] is False


def test_normalization_ai_candidate_ignores_quantity_missing_when_row_is_otherwise_ready():
    entity = {
        "raw_data": {
            "numero_item": "1",
            "descripcion": "Cable HDMI",
            "cantidad": None,
            "precio_unitario": 25000,
            "valor_total": None,
            "precio_referencia": None,
        },
        "source": {
            "sheet_name": "Hoja1",
            "row": 4,
            "headers": {
                "descripcion": "DESCRIPCIÓN",
                "cantidad": "CANTIDAD",
                "precio_unitario": "VALOR UNITARIO",
            },
            "metadata": {},
        },
    }
    row = {
        "estado": "ready",
        "cantidad": None,
        "valor_unitario": 25000,
        "tipo_valor_unitario": "sin_iva",
        "valor_unitario_con_iva": None,
        "valor_total": None,
        "notas": [],
        "trace": {
            "valor_unitario_origen": "precio_unitario",
            "base_economica": "valor_unitario",
        },
        "normalized_index": 1,
    }

    candidate = _build_normalization_ai_candidate(
        entity=entity,
        row=row,
        file_name="ejemplo.xlsx",
        document_type="excel",
    )

    assert candidate is None


def test_normalized_export_creates_single_sheet_with_expected_headers():
    normalized = format_normalized_payload(normalize_extraction_payload(_sample_extraction_payload()))
    content = export_normalized_table_to_excel(normalized)
    workbook = load_workbook(filename=BytesIO(content), data_only=True, read_only=False)

    assert workbook.sheetnames == ["normalizacion"]
    sheet = workbook["normalizacion"]
    header_row = [cell.value for cell in sheet[1]]
    assert header_row == NORMALIZED_COLUMNS
    value_column = header_row.index("valor_unitario") + 1
    assert sheet.cell(row=2, column=value_column).value == "100000"


def test_normalization_template_export_includes_data_and_guide_sheets():
    content = export_normalization_template_workbook()
    workbook = load_workbook(filename=BytesIO(content), data_only=True, read_only=False)

    assert "normalizacion_manual" in workbook.sheetnames
    assert "guia_campos" in workbook.sheetnames
    sheet = workbook["normalizacion_manual"]
    assert [cell.value for cell in sheet[1]] == MANUAL_NORMALIZATION_COLUMNS


def test_manual_normalization_workbook_parses_and_builds_payload():
    workbook = load_workbook(filename=BytesIO(export_normalization_template_workbook()))
    sheet = workbook["normalizacion_manual"]
    sheet.append(
        [
            "1",
            "L1",
            "Cable THHN No 12",
            "Cobre, 600V",
            "METRO",
            "100",
            "2500",
            "sin_iva",
            None,
            "250000",
            "manual.xlsx",
            "Manual",
            "7",
            "Dato cargado manualmente",
        ]
    )
    buffer = BytesIO()
    workbook.save(buffer)

    parsed_rows = parse_manual_normalization_workbook(buffer.getvalue(), uploaded_file_name="manual.xlsx")
    payload = build_manual_normalized_payload(parsed_rows, source_name="manual.xlsx")

    assert payload["source_mode"] == "manual_upload"
    assert payload["summary"]["rows_total"] == 1
    row = payload["rows"][0]
    assert row["nombre_descripcion"] == "Cable THHN No 12"
    assert row["cantidad"] == 100
    assert row["valor_unitario"] == 2500
    assert row["tipo_valor_unitario"] == "sin_iva"
    assert row["trace"]["manual_upload"] is True


def test_number_formatting_keeps_canonical_rows_and_applies_display_preference():
    normalized = normalize_extraction_payload(_sample_extraction_payload())
    formatted = format_normalized_payload(
        normalized,
        {
            "decimal_separator": ",",
            "thousand_separator": ".",
            "null_label": "null",
        },
    )

    assert formatted["rows"][0]["valor_unitario"] == 100000
    assert formatted["display_rows"][0]["valor_unitario"] == "100.000"
    assert formatted["display_rows"][1]["valor_unitario"] == "55.000"
    assert formatted["display_rows"][2]["valor_unitario"] == "null"


def test_format_numeric_value_supports_regional_preferences_without_recalculating():
    assert format_numeric_value(1563025.5, {"decimal_separator": ",", "thousand_separator": "", "hide_decimals": False}) == "1563025,5"
    assert format_numeric_value(1563025.5, {"decimal_separator": ",", "thousand_separator": ".", "hide_decimals": False}) == "1.563.025,5"
    assert format_numeric_value(1563025.5, {"decimal_separator": ".", "thousand_separator": ",", "hide_decimals": False}) == "1,563,025.5"
    assert format_numeric_value(1563025.5, {"decimal_separator": ",", "thousand_separator": ".", "hide_decimals": True}) == "1.563.026"


def test_normalization_reclassifies_reference_as_total_when_extraction_clues_mark_aggregate_value():
    payload = {
        "results": [
            {
                "document_type": "pdf",
                "uploaded_file_name": "e-sector.pdf",
                "extracted_entities": [
                    {
                        "entity_index": 1,
                        "classification": "usable_full",
                        "raw_data": {
                            "descripcion": "CHAQUIRA CHECA MATE AZUL",
                            "cantidad": "2",
                            "precio_unitario": None,
                            "precio_referencia": "$ 126.672",
                            "valor_total": None,
                        },
                        "raw_original_columns": {"VALOR MERCADO": "$ 126.672"},
                        "source": {
                            "sheet_name": "PDF p22_t1",
                            "row": 5,
                            "headers": {
                                "precio_referencia": "VALOR MERCADO",
                            },
                            "metadata": {
                                "extraction_clues": {
                                    "suggested_rebindings": [
                                        {"from": "precio_referencia", "to": "valor_total", "reason": "footer total detected"}
                                    ]
                                }
                            },
                        },
                        "resolution_metadata": {"confidence": 0.91},
                        "acceptance": {"reasons": []},
                        "validation": {"warnings": []},
                    }
                ],
            }
        ]
    }

    normalized = normalize_extraction_payload(payload)
    row = normalized["rows"][0]

    assert row["valor_unitario"] is None
    assert row["valor_total"] == 126672
    assert row["estado"] == "ready"
    assert any("reclasificó precio_referencia como valor_total" in note for note in row["notas"])


def test_reconciliation_alert_marks_large_budget_gap_as_contextual_info():
    alerts = build_reconciliation_alerts(
        declared_totals=[
            {
                "page_number": 22,
                "amount": 350000,
                "matched_keywords": ["presupuesto oficial", "valor estimado"],
            }
        ],
        computed_amount=277000,
        message_subject="la suma actual de valores totales normalizados",
    )

    assert alerts[0]["kind"] == "declared_total_budget_gap"
    assert alerts[0]["level"] == "info"
