from __future__ import annotations

from io import BytesIO
from typing import Any

from openpyxl import Workbook

from docpipe.benchmark.service import BENCHMARK_COLUMNS
from docpipe.budget_study.service import BUDGET_STUDY_COLUMNS
from docpipe.normalization.service import (
    MANUAL_NORMALIZATION_COLUMNS,
    MANUAL_NORMALIZATION_FIELD_SPECS,
    NORMALIZED_COLUMNS,
)


def export_payload_to_excel(payload: dict[str, Any]) -> bytes:
    workbook = Workbook()
    workbook.remove(workbook.active)

    results = payload.get("results")
    if not results and payload.get("document_type") == "excel":
        results = [payload]
    results = results or []

    _add_summary_sheet(workbook, payload, results)
    for index, result in enumerate(results, start=1):
        file_label = result.get("uploaded_file_name") or result.get("file_name") or f"resultado_{index}"
        _add_entities_sheet(workbook, f"data_{index}_{file_label}", result)
        _add_structured_rows_sheet(workbook, f"rows_{index}_{file_label}", result)

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def export_final_tables_to_excel(payload: dict[str, Any]) -> bytes:
    workbook = Workbook()
    workbook.remove(workbook.active)

    results = payload.get("results")
    if not results and payload.get("document_type") == "excel":
        results = [payload]
    results = results or []

    if not results:
        sheet = workbook.create_sheet("tabla_final")
        sheet.append(["entity_index", "sheet_name", "row"])
    else:
        for index, result in enumerate(results, start=1):
            file_label = result.get("uploaded_file_name") or result.get("file_name") or f"tabla_{index}"
            _add_final_table_sheet(workbook, file_label, result)

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def export_normalized_table_to_excel(payload: dict[str, Any]) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "normalizacion"
    sheet.append(NORMALIZED_COLUMNS)
    export_rows = payload.get("display_rows") or payload.get("rows", [])
    for row in export_rows:
        sheet.append([_stringify_cell(row.get(column)) for column in NORMALIZED_COLUMNS])

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def export_normalization_template_workbook() -> bytes:
    workbook = Workbook()
    data_sheet = workbook.active
    data_sheet.title = "normalizacion_manual"
    data_sheet.append(MANUAL_NORMALIZATION_COLUMNS)

    guide_sheet = workbook.create_sheet("guia_campos")
    guide_sheet.append(["campo", "obligatorio", "descripcion", "ejemplo"])
    for spec in MANUAL_NORMALIZATION_FIELD_SPECS:
        guide_sheet.append(
            [
                spec["field"],
                "Sí" if spec["required"] else "No",
                spec["description"],
                spec["example"],
            ]
        )

    instructions = workbook.create_sheet("instrucciones")
    for row in (
        ["Carga manual para normalización"],
        ["1. Completa la hoja 'normalizacion_manual' con un ítem por fila."],
        ["2. El único campo obligatorio es 'nombre_descripcion'."],
        ["3. Si no informas 'cantidad', el sistema usará 1."],
        ["4. Usa 'sin_iva' o 'con_iva' en 'tipo_valor_unitario' cuando conozcas ese dato."],
        ["5. Luego sube este archivo desde el módulo de Normalización."],
    ):
        instructions.append(list(row))

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def export_budget_study_workbook(payload: dict[str, Any]) -> bytes:
    workbook = Workbook()
    presupuesto = workbook.active
    presupuesto.title = "Presupuesto"
    _add_budget_presupuesto_sheet(presupuesto, payload)

    utilidades = workbook.create_sheet("UTILIDADES")
    _add_budget_utilidades_sheet(utilidades)

    oferta = workbook.create_sheet("OFERTA Economica a presentar")
    _add_budget_oferta_sheet(oferta, payload)

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def export_benchmark_table_to_excel(payload: dict[str, Any]) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "benchmark"
    sheet.append(BENCHMARK_COLUMNS)
    export_rows = payload.get("display_rows") or payload.get("rows", [])
    for row in export_rows:
        sheet.append([_stringify_cell(row.get(column)) for column in BENCHMARK_COLUMNS])

    detail = workbook.create_sheet("fuentes")
    detail.append([
        "benchmark_index",
        "source_name",
        "source_type",
        "product_title",
        "brand_detected",
        "model_detected",
        "price_found",
        "currency",
        "vat_info",
        "unit_basis",
        "package_basis",
        "compatibility",
        "usable_for_pricing",
        "pricing_recommendation",
        "rejection_reason",
        "is_marketplace",
        "is_international",
        "condition_note",
        "presentation_note",
        "url",
        "short_note",
    ])
    for row in payload.get("rows", []) or []:
        for source in row.get("sources") or []:
            detail.append(
                [
                        row.get("benchmark_index"),
                        source.get("source_name"),
                        source.get("source_type"),
                        source.get("product_title"),
                        source.get("brand_detected"),
                        source.get("model_detected"),
                        source.get("price_found"),
                        source.get("currency"),
                        source.get("vat_info"),
                        source.get("unit_basis"),
                        source.get("package_basis"),
                        source.get("compatibility"),
                        source.get("usable_for_pricing"),
                        source.get("pricing_recommendation"),
                        source.get("rejection_reason"),
                        source.get("is_marketplace"),
                        source.get("is_international"),
                        source.get("condition_note"),
                        source.get("presentation_note"),
                        source.get("url"),
                        source.get("short_note"),
                    ]
                )

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def _add_summary_sheet(workbook: Workbook, payload: dict[str, Any], results: list[dict[str, Any]]) -> None:
    sheet = workbook.create_sheet("resumen")
    sheet.append(["clave", "valor"])
    batch_summary = payload.get("batch_summary", {})
    if batch_summary:
        for key, value in batch_summary.items():
            sheet.append([key, value])
    else:
        for key, value in (payload.get("processing_summary") or {}).items():
            sheet.append([key, value])
    if results:
        sheet.append([])
        sheet.append(["archivo", "estado", "entidades", "warnings"])
        for result in results:
            summary = result.get("processing_summary", {})
            acceptance = result.get("acceptance_summary", {})
            sheet.append(
                [
                    result.get("uploaded_file_name") or result.get("file_name"),
                    acceptance.get("overall_status"),
                    summary.get("entities_extracted"),
                    summary.get("warnings_count"),
                ]
            )


def _add_entities_sheet(workbook: Workbook, title: str, result: dict[str, Any]) -> None:
    sheet = workbook.create_sheet(_sheet_title(title))
    entities = result.get("extracted_entities", [])
    header_names = _ordered_headers_from_entities(entities)
    sheet.append(
        [
            "entity_index",
            "sheet_name",
            "row",
            "classification",
            "confidence",
            *header_names,
        ]
    )
    for entity in entities:
        original_columns = entity.get("raw_original_columns", {})
        sheet.append(
            [
                entity.get("entity_index"),
                entity.get("source", {}).get("sheet_name"),
                entity.get("source", {}).get("row"),
                entity.get("classification"),
                entity.get("resolution_metadata", {}).get("confidence"),
                *[original_columns.get(header) for header in header_names],
            ]
        )


def _add_structured_rows_sheet(workbook: Workbook, title: str, result: dict[str, Any]) -> None:
    sheet = workbook.create_sheet(_sheet_title(title))
    sheet.append(["row_index", "row_role", "linked_entity_index", "sheet_name", "range", "raw_data", "notes"])
    for row in result.get("structured_rows", []):
        sheet.append(
            [
                row.get("row_index"),
                row.get("row_role"),
                row.get("linked_entity_index"),
                row.get("source", {}).get("sheet_name"),
                row.get("source", {}).get("range"),
                _stringify_mapping(row.get("raw_data", {})),
                " | ".join(row.get("notes", [])),
            ]
        )


def _add_final_table_sheet(workbook: Workbook, title: str, result: dict[str, Any]) -> None:
    sheet = workbook.create_sheet(_sheet_title(title))
    entities = result.get("extracted_entities", [])
    header_names = _ordered_headers_from_entities(entities)
    sheet.append(["entity_index", "sheet_name", "row", *header_names])
    for entity in entities:
        original_columns = entity.get("raw_original_columns", {})
        sheet.append(
            [
                entity.get("entity_index"),
                entity.get("source", {}).get("sheet_name"),
                entity.get("source", {}).get("row"),
                *[original_columns.get(header) for header in header_names],
            ]
        )


def _add_budget_presupuesto_sheet(sheet, payload: dict[str, Any]) -> None:
    item_header_label = ((payload.get("summary") or {}).get("item_header_label")) or "No. De Item"
    headers = [
        "Archivo fuente",
        "No. De lote",
        item_header_label,
        "DESCRIPCIÓN DEL BIEN Y/O SERVICIO",
        "Und de medida",
        "Cantidad",
        "Costo UNIT",
        "PRECIO DE REFERENCIA",
        "REFERENCIA total",
        "Costo total",
        "Porcentaje de costo x Ref",
        "% rentabilidad máxima teórica",
        "Aumento ganancia %",
        "Precio Oferta UNIT",
        "Precio de oferta Total",
        "Mayor o igual",
        "Porcentaje de descuento",
        "",
        "",
        "TOTAL REF",
        "TOTAL COSTO",
        "TOTAL Oferta",
        "% ofer vs REF",
    ]
    sheet.append(headers)
    rows = payload.get("rows") or []
    start_row = 2
    for offset, row in enumerate(rows):
        excel_row = start_row + offset
        totals = (
            [_formula_total_ref(), _formula_total_cost(), _formula_total_offer(), _formula_offer_vs_ref()]
            if offset == 0
            else [None, None, None, None]
        )
        sheet.append(
            [
                row.get("file_name"),
                row.get("numero_lote"),
                row.get("numero_item"),
                row.get("descripcion_bien_servicio"),
                row.get("unidad_medida"),
                row.get("cantidad"),
                row.get("costo_unit"),
                row.get("precio_referencia"),
                _formula_ref_total(excel_row),
                _formula_cost_total(excel_row),
                _formula_pct_cost_ref(excel_row),
                _formula_pct_max_up(excel_row),
                row.get("aumento_ganancia_pct"),
                _formula_offer_unit(excel_row),
                _formula_offer_total(excel_row),
                _formula_greater_equal(excel_row),
                _formula_discount(excel_row),
                None,
                None,
                *totals,
            ]
        )
    if not rows:
        sheet.append([None, None, None, None, None, None, None, None, _formula_ref_total(2), _formula_cost_total(2), _formula_pct_cost_ref(2), _formula_pct_max_up(2), None, _formula_offer_unit(2), _formula_offer_total(2), _formula_greater_equal(2), _formula_discount(2), None, None, _formula_total_ref(), _formula_total_cost(), _formula_total_offer(), _formula_offer_vs_ref()])


def _add_budget_utilidades_sheet(sheet, payload: dict[str, Any] | None = None) -> None:
    rows = [
        ["Costo Final total", "IVA Pagado", "Valor a ofertar", "", "Resumen Financiero contrato", ""],
        ["=Presupuesto!U2", "=IF(A2=\"\",\"\",A2*0.15)", "=Presupuesto!V2", "", "Presupuesto", "=A2"],
        ["", "", "", "", "Oferta antes de IVA", "=IF(C2=\"\",\"\",C2/1.19)"],
        ["", "", "", "", "IVA Cobrado", "=IF(F3=\"\",\"\",F3*0.19)"],
        ["", "", "", "", "TOTAL oferta", "=SUM(F3:F4)"],
        ["", "", "", "", "", ""],
        ["", "", "", "", "RETENCIONES", ""],
        ["", "", "", "", "Estampillas %", 0],
        ["", "", "", "", "Estampillas $", "=IF(F3=\"\",\"\",F3/1.19*F8)"],
        ["", "", "", "", "ReteICA", "=(F3)*0.0113"],
        ["", "", "", "", "ReteIVA", "=IF(F4=\"\",\"\",F4*0.15)"],
        ["", "", "", "", "Retefuente", "=(F3)*0.025"],
        ["", "", "", "", "Total Retenciones", "=SUM(F9:F12)"],
        ["", "", "", "", "", ""],
        ["", "", "", "", "IVA PAGADO", "=B2"],
        ["", "", "", "", "IVA por pagar", "=IF(F4=\"\",\"\",F4-F15)"],
        ["", "", "", "", "", ""],
        ["", "", "", "", "Pago final", "=IF(F5=\"\",\"\",F5-F13)"],
        ["", "", "", "", "Utilidad", "=IF(F18=\"\",\"\",F18-F2)"],
    ]
    for row in rows:
        sheet.append(row)


def _add_budget_oferta_sheet(sheet, payload: dict[str, Any]) -> None:
    sheet.append(
        [
            "Item",
            "Descripción",
            "Cant",
            "Valor Unit sin IVA",
            "Valor unit IVA",
            "Valor Unit con IVA",
            "Valor total Con IVA",
            "Comprobación",
        ]
    )
    rows = payload.get("rows") or []
    start_row = 2
    for offset, _row in enumerate(rows):
        excel_row = start_row + offset
        sheet.append(
            [
                f"=Presupuesto!C{excel_row}",
                f"=Presupuesto!D{excel_row}",
                f"=Presupuesto!F{excel_row}",
                f'=IF(Presupuesto!N{excel_row}="","",ROUND((Presupuesto!N{excel_row}/1.19),-2))',
                f'=IF(D{excel_row}="","",D{excel_row}*0.19)',
                f'=IF(OR(D{excel_row}="",E{excel_row}=""),"",SUM(D{excel_row}:E{excel_row}))',
                f'=IF(OR(F{excel_row}="",C{excel_row}=""),"",F{excel_row}*C{excel_row})',
                f'=IF(OR(Presupuesto!I{excel_row}="",G{excel_row}=""),"",GESTEP((Presupuesto!I{excel_row}),G{excel_row}))',
            ]
        )


def _formula_ref_total(row: int) -> str:
    return f'=IF(OR(H{row}="",F{row}=""),"",H{row}*F{row})'


def _formula_cost_total(row: int) -> str:
    return f'=IF(OR(G{row}="",F{row}=""),"",G{row}*F{row})'


def _formula_pct_cost_ref(row: int) -> str:
    return f'=IF(OR(G{row}="",H{row}="",H{row}=0),"",G{row}/H{row})'


def _formula_pct_max_up(row: int) -> str:
    return f'=IF(OR(G{row}="",H{row}="",G{row}=0),"",H{row}/G{row})'


def _formula_offer_unit(row: int) -> str:
    return f'=IF(OR(G{row}="",M{row}=""),"",G{row}*M{row})'


def _formula_offer_total(row: int) -> str:
    return f'=IF(OR(N{row}="",F{row}=""),"",N{row}*F{row})'


def _formula_greater_equal(row: int) -> str:
    return f'=IF(OR(H{row}="",N{row}=""),"",GESTEP(H{row},N{row}))'


def _formula_discount(row: int) -> str:
    return f'=IF(OR(N{row}="",H{row}="",H{row}=0),"",N{row}/H{row})'


def _formula_total_ref() -> str:
    return "=SUM(I:I)"


def _formula_total_cost() -> str:
    return "=SUM(J:J)"


def _formula_total_offer() -> str:
    return "=SUM(O:O)"


def _formula_offer_vs_ref() -> str:
    return '=IF(T2=0,"",V2/T2)'


def _ordered_headers_from_entities(entities: list[dict[str, Any]]) -> list[str]:
    if not entities:
        return []
    source = entities[0].get("source", {})
    headers = source.get("headers", {})
    columns = source.get("columns", {})
    return [
        header
        for _, header in sorted(
            ((columns.get(field_name, "ZZ"), header) for field_name, header in headers.items()),
            key=lambda item: str(item[0]),
        )
    ]


def _stringify_mapping(values: dict[str, Any]) -> str:
    parts = []
    for key, value in values.items():
        if value is None or value == "":
            continue
        parts.append(f"{key}: {value}")
    return " | ".join(parts)


def _sheet_title(value: str) -> str:
    cleaned = "".join(char if char not in '[]:*?/\\' else "_" for char in value)
    return cleaned[:31] or "hoja"


def _stringify_cell(value: Any) -> Any:
    if isinstance(value, list):
        return " | ".join(str(item) for item in value)
    if isinstance(value, dict):
        return str(value)
    return value
