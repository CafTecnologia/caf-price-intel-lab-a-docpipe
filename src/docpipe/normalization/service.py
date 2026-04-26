from __future__ import annotations

import ast
from copy import deepcopy
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from io import BytesIO
from typing import Any
import json

from openpyxl import load_workbook

from docpipe.ai.contracts import (
    AINormalizationCase,
    AINormalizationDecision,
    AINormalizationRequest,
)
from docpipe.core.utils import compact_text, parse_number_like


NORMALIZED_COLUMNS = [
    "normalized_index",
    "item_uid",
    "file_name",
    "document_type",
    "sheet_name",
    "source_row",
    "numero_item",
    "numero_lote",
    "nombre_descripcion",
    "descripcion_detallada_ficha_tecnica",
    "unidad_medida",
    "cantidad",
    "valor_unitario",
    "tipo_valor_unitario",
    "valor_unitario_con_iva",
    "valor_total",
    "estado",
    "notas",
]

DEFAULT_NUMBER_FORMAT: dict[str, Any] = {
    "decimal_separator": ",",
    "thousand_separator": "",
    "null_label": "null",
    "hide_decimals": True,
}
NORMALIZATION_NUMBER_QUANTUM = Decimal("0.000001")
AI_NORMALIZATION_MEASURED_THRESHOLD = 0.78
AI_NORMALIZATION_AGGRESSIVE_THRESHOLD = 0.62
SMALL_DIFF_ABSOLUTE = Decimal("1000")
SMALL_DIFF_RATIO = Decimal("0.002")
LARGE_DIFF_ABSOLUTE = Decimal("50000")
LARGE_DIFF_RATIO = Decimal("0.02")
MANUAL_NORMALIZATION_COLUMNS = [
    "numero_item",
    "numero_lote",
    "nombre_descripcion",
    "descripcion_detallada_ficha_tecnica",
    "unidad_medida",
    "cantidad",
    "valor_unitario",
    "tipo_valor_unitario",
    "valor_unitario_con_iva",
    "valor_total",
    "file_name",
    "sheet_name",
    "source_row",
    "notas",
]
MANUAL_NORMALIZATION_FIELD_SPECS = [
    {
        "field": "numero_item",
        "required": False,
        "description": "Identificador del ítem si ya existe en el documento o en tu consolidado.",
        "example": "2.1",
    },
    {
        "field": "numero_lote",
        "required": False,
        "description": "Número o nombre del lote si aplica.",
        "example": "Lote 1",
    },
    {
        "field": "nombre_descripcion",
        "required": True,
        "description": "Nombre o descripción base del artículo. Es el campo mínimo obligatorio.",
        "example": "Toma corriente doble polo a tierra",
    },
    {
        "field": "descripcion_detallada_ficha_tecnica",
        "required": False,
        "description": "Ficha técnica o detalle adicional que ayude al benchmark.",
        "example": "110V, con tapa, uso industrial",
    },
    {
        "field": "unidad_medida",
        "required": False,
        "description": "Unidad comercial o de consumo.",
        "example": "UNIDAD",
    },
    {
        "field": "cantidad",
        "required": False,
        "description": "Si no la informas, el sistema usa 1 por defecto.",
        "example": "5",
    },
    {
        "field": "valor_unitario",
        "required": False,
        "description": "Precio unitario techo o de referencia conocido.",
        "example": "125000",
    },
    {
        "field": "tipo_valor_unitario",
        "required": False,
        "description": "Usa 'sin_iva' o 'con_iva' si conoces el tratamiento tributario.",
        "example": "sin_iva",
    },
    {
        "field": "valor_unitario_con_iva",
        "required": False,
        "description": "Valor unitario con IVA cuando lo tengas separado.",
        "example": "148750",
    },
    {
        "field": "valor_total",
        "required": False,
        "description": "Valor total del ítem si viene totalizado en tu fuente.",
        "example": "625000",
    },
    {
        "field": "file_name",
        "required": False,
        "description": "Nombre del archivo o lote origen. Si lo dejas vacío, se usa el nombre de la plantilla cargada.",
        "example": "carga_manual_electricidad.xlsx",
    },
    {
        "field": "sheet_name",
        "required": False,
        "description": "Nombre lógico de la hoja o fuente manual.",
        "example": "Manual",
    },
    {
        "field": "source_row",
        "required": False,
        "description": "Número de fila o referencia de origen si quieres conservar trazabilidad.",
        "example": "12",
    },
    {
        "field": "notas",
        "required": False,
        "description": "Observaciones de apoyo que deban quedar en normalización.",
        "example": "Precio techo sin IVA confirmado por el área técnica",
    },
]


def normalize_extraction_payload(
    payload: dict[str, Any],
    *,
    ai_provider: Any | None = None,
    ai_mode: str = "deterministic",
) -> dict[str, Any]:
    results = payload.get("results")
    if not results and payload.get("document_type") in {"excel", "pdf"}:
        results = [payload]
    results = results or []

    rows: list[dict[str, Any]] = []
    ai_candidates: list[dict[str, Any]] = []
    normalized_index = 1
    for result in results:
        file_name = result.get("uploaded_file_name") or result.get("file_name") or "archivo"
        document_type = result.get("document_type") or "excel"
        for entity in result.get("extracted_entities", []):
            if entity.get("classification") == "not_usable":
                continue
            row = _normalize_entity(entity=entity, file_name=file_name, document_type=document_type)
            row["normalized_index"] = normalized_index
            ai_candidate = _build_normalization_ai_candidate(
                entity=entity,
                row=row,
                file_name=file_name,
                document_type=document_type,
            )
            if ai_candidate is not None:
                ai_candidates.append(ai_candidate)
            rows.append(row)
            normalized_index += 1

    ai_summary = _apply_normalization_ai_assist(
        rows,
        ai_candidates,
        ai_provider=ai_provider,
        ai_mode=ai_mode,
    )

    rows.sort(key=_sort_key)
    seen_item_uids: set[str] = set()
    for index, row in enumerate(rows, start=1):
        row["normalized_index"] = index
        row["item_uid"] = _build_item_uid(row, fallback_index=index, seen=seen_item_uids)

    ready_rows = sum(1 for row in rows if row["estado"] == "ready")
    review_rows = sum(1 for row in rows if row["estado"] != "ready")
    declared_totals = _collect_declared_totals(rows)
    computed_total = _sum_numeric_column(rows, "valor_total")
    reconciliation_alerts = build_reconciliation_alerts(
        declared_totals=declared_totals,
        computed_amount=computed_total,
        message_subject="la suma actual de valores totales normalizados",
    )
    return {
        "module": "normalization",
        "version": "1.0",
        "columns": NORMALIZED_COLUMNS,
        "summary": {
            "files_processed": len(results),
            "rows_total": len(rows),
            "ready_rows": ready_rows,
            "review_rows": review_rows,
            "computed_total": computed_total,
            "declared_totals": declared_totals,
            "reconciliation_alerts": reconciliation_alerts,
            "ai_assist": ai_summary,
        },
        "rows": rows,
    }


def _build_normalization_ai_candidate(
    *,
    entity: dict[str, Any],
    row: dict[str, Any],
    file_name: str,
    document_type: str,
) -> dict[str, Any] | None:
    raw_data = entity.get("raw_data") or {}
    source = entity.get("source") or {}
    headers = source.get("headers") or {}
    extraction_clues = _coerce_extraction_clues((source.get("metadata") or {}).get("extraction_clues"))
    ambiguity_reasons: list[str] = []
    raw_reference = _parse_nullable_number(raw_data.get("precio_referencia"))
    raw_total = _parse_nullable_number(raw_data.get("valor_total"))
    raw_quantity = _parse_nullable_number(raw_data.get("cantidad"))
    deterministic_trace = row.get("trace") or {}
    current_unitary = row.get("valor_unitario")
    current_total = row.get("valor_total")

    if row.get("estado") != "ready":
        ambiguity_reasons.append("row_needs_review")
    if current_unitary is None and raw_reference is not None:
        ambiguity_reasons.append("reference_without_unitary")
    if current_total is None and raw_total is not None:
        ambiguity_reasons.append("explicit_total_discarded")
    if current_total is None and raw_reference is not None and _reference_behaves_like_total(raw_data, headers=headers, extraction_clues=extraction_clues):
        ambiguity_reasons.append("reference_may_behave_like_total")
    if raw_total is not None and _header_is_tax_component(_normalized_header_text(headers.get("valor_total"))):
        ambiguity_reasons.append("total_header_looks_like_tax")
    if raw_total is not None and _header_behaves_like_aggregate_total(_normalized_header_text(headers.get("valor_total"))):
        ambiguity_reasons.append("total_header_looks_aggregate")
    if _looks_like_placeholder_reference_zero(raw_total, headers=headers, unitary_value=current_unitary):
        ambiguity_reasons.append("placeholder_zero_reference")
    if raw_quantity is None and ambiguity_reasons:
        ambiguity_reasons.append("quantity_missing")

    if not ambiguity_reasons:
        return None

    case_id = f"{file_name}::{source.get('sheet_name') or ''}::{source.get('row') or row.get('normalized_index') or 0}"
    return {
        "case_id": case_id,
        "row": row,
        "entity": entity,
        "case": AINormalizationCase(
            case_id=case_id,
            file_name=file_name,
            document_type=document_type,
            sheet_name=_text_or_none(source.get("sheet_name")),
            source_row=source.get("row"),
            raw_data={
                key: raw_data.get(key)
                for key in (
                    "numero_item",
                    "numero_lote",
                    "descripcion",
                    "ficha_tecnica",
                    "unidad",
                    "cantidad",
                    "precio_unitario",
                    "precio_referencia",
                    "valor_total",
                    "iva_mode",
                )
                if raw_data.get(key) is not None
            },
            headers={key: value for key, value in headers.items() if compact_text(value)},
            extraction_clues={
                key: extraction_clues.get(key)
                for key in ("header_text", "signals", "suggested_rebindings", "declared_totals")
                if extraction_clues.get(key)
            },
            deterministic_row={
                "estado": row.get("estado"),
                "cantidad": row.get("cantidad"),
                "valor_unitario": current_unitary,
                "tipo_valor_unitario": row.get("tipo_valor_unitario"),
                "valor_unitario_con_iva": row.get("valor_unitario_con_iva"),
                "valor_total": current_total,
                "notas": list(row.get("notas") or [])[:6],
                "valor_unitario_origen": deterministic_trace.get("valor_unitario_origen"),
                "base_economica": deterministic_trace.get("base_economica"),
            },
            ambiguity_reasons=tuple(dict.fromkeys(ambiguity_reasons)),
        ),
    }


def _apply_normalization_ai_assist(
    rows: list[dict[str, Any]],
    ai_candidates: list[dict[str, Any]],
    *,
    ai_provider: Any | None,
    ai_mode: str,
) -> dict[str, Any]:
    normalized_mode = (ai_mode or "deterministic").strip().lower()
    summary = {
        "mode": normalized_mode,
        "provider": getattr(ai_provider, "provider_name", None),
        "rows_considered": len(ai_candidates),
        "rows_adjusted": 0,
        "decision_count": 0,
        "applied_case_ids": [],
        "notes": [],
    }
    if normalized_mode == "deterministic" or ai_provider is None or not ai_candidates:
        return summary
    request = AINormalizationRequest(
        mode=normalized_mode,
        cases=tuple(item["case"] for item in ai_candidates),
        system_hints={
            "goal": "Resolve only ambiguous normalization semantics while preserving deterministic values.",
            "do_not_overwrite_existing_values": True,
        },
    )
    try:
        response = ai_provider.normalize_rows(request)
    except Exception as exc:
        summary["notes"] = [f"No fue posible ejecutar apoyo IA de normalización: {exc}"]
        return summary
    decisions_by_case = {decision.case_id: decision for decision in response.decisions}
    summary["provider"] = response.provider_name
    summary["decision_count"] = len(response.decisions)
    summary["notes"] = list(response.notes)
    threshold = _normalization_ai_threshold(normalized_mode)
    for item in ai_candidates:
        decision = decisions_by_case.get(item["case_id"])
        if decision is None:
            continue
        applied = _apply_normalization_ai_decision(item["row"], item["entity"], decision, threshold=threshold, mode=normalized_mode)
        if applied:
            summary["rows_adjusted"] += 1
            summary["applied_case_ids"].append(item["case_id"])
    return summary


def _normalization_ai_threshold(mode: str) -> float:
    if mode == "ai_aggressive":
        return AI_NORMALIZATION_AGGRESSIVE_THRESHOLD
    return AI_NORMALIZATION_MEASURED_THRESHOLD


def _apply_normalization_ai_decision(
    row: dict[str, Any],
    entity: dict[str, Any],
    decision: AINormalizationDecision,
    *,
    threshold: float,
    mode: str,
) -> bool:
    raw_data = entity.get("raw_data") or {}
    headers = ((entity.get("source") or {}).get("headers") or {})
    raw_reference = _parse_nullable_number(raw_data.get("precio_referencia"))
    raw_total = _parse_nullable_number(raw_data.get("valor_total"))
    applied_changes: list[str] = []
    if float(decision.confidence or 0.0) < threshold:
        _append_ai_trace(row, decision, applied=False, mode=mode, applied_changes=(), reason="low_confidence")
        return False

    if row.get("valor_unitario") is None and raw_reference is not None and decision.precio_referencia_role == "unit_price":
        row["valor_unitario"] = raw_reference
        row["trace"]["valor_unitario_origen"] = "precio_referencia_ai"
        row["trace"]["base_economica"] = "valor_unitario"
        applied_changes.append("precio_referencia->valor_unitario")
        if (
            row.get("valor_total") == raw_reference
            and raw_total is None
            and row["trace"].get("base_economica") == "valor_unitario"
        ):
            row["valor_total"] = None
            applied_changes.append("clear_inherited_total_from_reference")

    if row.get("valor_total") is None:
        if raw_total is not None and decision.valor_total_role == "line_total":
            row["valor_total"] = raw_total
            row["trace"]["base_economica"] = row["trace"].get("base_economica") or "valor_total"
            applied_changes.append("valor_total_raw->valor_total")
        elif raw_reference is not None and decision.precio_referencia_role == "line_total":
            row["valor_total"] = raw_reference
            row["trace"]["base_economica"] = row["trace"].get("base_economica") or "valor_total"
            applied_changes.append("precio_referencia->valor_total")

    if not row.get("tipo_valor_unitario"):
        normalized_iva_type = _normalize_ai_iva_type(decision.tipo_valor_unitario)
        if normalized_iva_type:
            row["tipo_valor_unitario"] = normalized_iva_type
            applied_changes.append(f"iva_type:{normalized_iva_type}")

    if (
        row.get("valor_unitario") is not None
        and row.get("valor_unitario_con_iva") is None
        and decision.valor_total_role == "tax_component"
        and raw_total is not None
        and not _header_behaves_like_aggregate_total(_normalized_header_text(headers.get("valor_total")))
    ):
        row["valor_unitario_con_iva"] = _sanitize_numeric_value(row["valor_unitario"] + raw_total)
        row["trace"]["tax_component"] = raw_total
        if not row.get("tipo_valor_unitario"):
            row["tipo_valor_unitario"] = "sin_iva"
        applied_changes.append("tax_component->valor_unitario_con_iva")

    if decision.quantity_status == "missing":
        _append_unique_note(row, "La cantidad quedó marcada como no confiable tras revisión asistida por IA.")

    for note in decision.notes:
        if note:
            _append_unique_note(row, f"IA normalización: {note}")

    if row.get("nombre_descripcion") and (row.get("valor_unitario") is not None or row.get("valor_total") is not None):
        row["estado"] = "ready"
    else:
        row["estado"] = "needs_review"

    _append_ai_trace(row, decision, applied=bool(applied_changes), mode=mode, applied_changes=tuple(applied_changes), reason="applied" if applied_changes else "no_structural_change")
    return bool(applied_changes)


def _append_ai_trace(
    row: dict[str, Any],
    decision: AINormalizationDecision,
    *,
    applied: bool,
    mode: str,
    applied_changes: tuple[str, ...],
    reason: str,
) -> None:
    trace = row.setdefault("trace", {})
    trace["ai_normalization"] = {
        "used": True,
        "applied": applied,
        "mode": mode,
        "confidence": float(decision.confidence or 0.0),
        "reason": reason,
        "applied_changes": list(applied_changes),
        "decision": {
            "precio_referencia_role": decision.precio_referencia_role,
            "valor_total_role": decision.valor_total_role,
            "tipo_valor_unitario": decision.tipo_valor_unitario,
            "quantity_status": decision.quantity_status,
            "notes": list(decision.notes),
        },
    }


def _append_unique_note(row: dict[str, Any], note: str) -> None:
    text = _text_or_none(note)
    if not text:
        return
    notes = row.setdefault("notas", [])
    if text not in notes:
        notes.append(text)


def _normalize_ai_iva_type(value: str | None) -> str | None:
    normalized = compact_text(value).lower().replace("-", "_").replace(" ", "_")
    if normalized in {"sin_iva", "con_iva"}:
        return normalized
    return None


def format_normalized_payload(
    payload: dict[str, Any],
    number_format: dict[str, Any] | None = None,
) -> dict[str, Any]:
    settings = {
        **DEFAULT_NUMBER_FORMAT,
        **(number_format or {}),
    }
    formatted_payload = deepcopy(payload)
    formatted_payload["number_format"] = settings
    formatted_payload["display_rows"] = [_format_row_for_display(row, settings) for row in payload.get("rows", [])]
    return formatted_payload


def parse_manual_normalization_workbook(
    workbook_bytes: bytes,
    *,
    uploaded_file_name: str | None = None,
) -> list[dict[str, Any]]:
    workbook = load_workbook(filename=BytesIO(workbook_bytes), data_only=True)
    sheet = workbook["normalizacion_manual"] if "normalizacion_manual" in workbook.sheetnames else workbook.active
    header_row = next(sheet.iter_rows(min_row=1, max_row=1, values_only=True), None)
    if not header_row:
        return []
    headers = [compact_text(value) for value in header_row]
    rows: list[dict[str, Any]] = []
    fallback_file_name = _text_or_none(uploaded_file_name) or "carga_manual.xlsx"
    for values in sheet.iter_rows(min_row=2, values_only=True):
        raw_row = {headers[index]: values[index] for index in range(min(len(headers), len(values)))}
        if not any(compact_text(value) for value in raw_row.values()):
            continue
        rows.append(
            {
                "numero_item": raw_row.get("numero_item"),
                "numero_lote": raw_row.get("numero_lote"),
                "nombre_descripcion": raw_row.get("nombre_descripcion"),
                "descripcion_detallada_ficha_tecnica": raw_row.get("descripcion_detallada_ficha_tecnica"),
                "unidad_medida": raw_row.get("unidad_medida"),
                "cantidad": raw_row.get("cantidad"),
                "valor_unitario": raw_row.get("valor_unitario"),
                "tipo_valor_unitario": raw_row.get("tipo_valor_unitario"),
                "valor_unitario_con_iva": raw_row.get("valor_unitario_con_iva"),
                "valor_total": raw_row.get("valor_total"),
                "file_name": raw_row.get("file_name") or fallback_file_name,
                "sheet_name": raw_row.get("sheet_name") or "Manual",
                "source_row": raw_row.get("source_row"),
                "notas": raw_row.get("notas"),
            }
        )
    return rows


def build_manual_normalized_payload(
    manual_rows: list[dict[str, Any]],
    *,
    source_name: str | None = None,
) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    seen_item_uids: set[str] = set()
    errors: list[str] = []
    fallback_file_name = _text_or_none(source_name) or "carga_manual.xlsx"
    for index, raw_row in enumerate(manual_rows, start=1):
        description = _text_or_none(raw_row.get("nombre_descripcion"))
        if not description:
            errors.append(f"La fila manual {index} no tiene nombre_descripcion.")
            continue
        quantity = parse_number_like(raw_row.get("cantidad"))
        if quantity is None:
            quantity = 1
        unitary_value = _parse_nullable_number(raw_row.get("valor_unitario"))
        total_value = _parse_nullable_number(raw_row.get("valor_total"))
        unitary_with_iva = _parse_nullable_number(raw_row.get("valor_unitario_con_iva"))
        iva_type = _normalize_iva_type(raw_row.get("tipo_valor_unitario"))
        notes = _coerce_manual_notes(raw_row.get("notas"))
        if unitary_value is None and total_value is not None:
            notes.append("Valor total cargado manualmente sin valor unitario explícito.")
        if unitary_value is None and total_value is None and unitary_with_iva is None:
            notes.append("Fila manual lista para benchmark sin valor de referencia cargado.")
        row = {
            "normalized_index": index,
            "item_uid": None,
            "file_name": _text_or_none(raw_row.get("file_name")) or fallback_file_name,
            "document_type": "manual_excel",
            "sheet_name": _text_or_none(raw_row.get("sheet_name")) or "Manual",
            "source_row": _coerce_manual_source_row(raw_row.get("source_row"), index),
            "numero_item": _text_or_none(raw_row.get("numero_item")),
            "numero_lote": _text_or_none(raw_row.get("numero_lote")),
            "nombre_descripcion": description,
            "descripcion_detallada_ficha_tecnica": _text_or_none(raw_row.get("descripcion_detallada_ficha_tecnica")),
            "unidad_medida": _text_or_none(raw_row.get("unidad_medida")),
            "cantidad": quantity,
            "valor_unitario": unitary_value,
            "tipo_valor_unitario": iva_type,
            "valor_unitario_con_iva": unitary_with_iva,
            "valor_total": total_value,
            "estado": "ready" if description else "needs_review",
            "notas": notes,
            "trace": {
                "manual_upload": True,
                "valor_unitario_origen": "manual_upload" if unitary_value is not None else None,
                "base_economica": (
                    "valor_unitario"
                    if unitary_value is not None
                    else "valor_total"
                    if total_value is not None
                    else None
                ),
                "headers_originales": {"source": "manual_excel_template"},
                "raw_original_columns": {column: raw_row.get(column) for column in MANUAL_NORMALIZATION_COLUMNS if raw_row.get(column) not in (None, "")},
                "raw_numeric_values": {
                    "precio_unitario": raw_row.get("valor_unitario"),
                    "precio_referencia": raw_row.get("valor_unitario"),
                    "valor_total": raw_row.get("valor_total"),
                    "cantidad": raw_row.get("cantidad"),
                },
                "confidence": 1.0,
                "classification": "manual_upload",
                "extraction_clues": {"manual_upload": True},
            },
        }
        rows.append(row)

    rows.sort(key=_sort_key)
    for index, row in enumerate(rows, start=1):
        row["normalized_index"] = index
        row["item_uid"] = _build_item_uid(row, fallback_index=index, seen=seen_item_uids)

    ready_rows = sum(1 for row in rows if row["estado"] == "ready")
    review_rows = sum(1 for row in rows if row["estado"] != "ready")
    declared_totals = _collect_declared_totals(rows)
    computed_total = _sum_numeric_column(rows, "valor_total")
    reconciliation_alerts = build_reconciliation_alerts(
        declared_totals=declared_totals,
        computed_amount=computed_total,
        message_subject="la suma actual de valores totales normalizados",
    )
    return {
        "module": "normalization",
        "version": "1.0",
        "columns": NORMALIZED_COLUMNS,
        "source_mode": "manual_upload",
        "summary": {
            "files_processed": 1 if rows else 0,
            "rows_total": len(rows),
            "ready_rows": ready_rows,
            "review_rows": review_rows,
            "computed_total": computed_total,
            "declared_totals": declared_totals,
            "reconciliation_alerts": reconciliation_alerts,
            "source_label": "Carga manual",
            "import_errors": errors,
        },
        "rows": rows,
    }


def _normalize_entity(*, entity: dict[str, Any], file_name: str, document_type: str) -> dict[str, Any]:
    raw_data = entity.get("raw_data") or {}
    source = entity.get("source") or {}
    headers = source.get("headers") or {}
    metadata = source.get("metadata") or {}
    extraction_clues = _coerce_extraction_clues(metadata.get("extraction_clues"))
    quantity = _parse_nullable_number(raw_data.get("cantidad"))

    unitary_value, unitary_origin, unitary_notes = _select_unitary_value(
        raw_data,
        headers=headers,
        extraction_clues=extraction_clues,
    )
    tax_component, tax_notes = _extract_tax_component(raw_data, headers=headers)
    iva_type = _infer_iva_type(
        raw_data,
        headers,
        unitary_origin,
        unitary_value=unitary_value,
        tax_component=tax_component,
    )
    total_value, total_notes = _select_total_value(
        raw_data,
        headers=headers,
        extraction_clues=extraction_clues,
        unitary_value=unitary_value,
        tax_component=tax_component,
    )
    unitary_with_iva = _derive_unitary_with_iva(
        raw_data=raw_data,
        headers=headers,
        selected_unitary=unitary_value,
        iva_type=iva_type,
        tax_component=tax_component,
    )

    description = _text_or_none(raw_data.get("descripcion"))
    detailed = _text_or_none(raw_data.get("ficha_tecnica"))
    notes = list(unitary_notes)
    notes.extend(tax_notes)
    notes.extend(total_notes)
    notes.extend(_collect_validation_notes(entity))
    if not description:
        notes.append("Falta nombre o descripción base.")
    if unitary_value is None:
        notes.append("No se identificó un valor unitario utilizable.")
    if unitary_value is None and total_value is not None:
        notes.append("Se encontró valor total sin valor unitario; la derivación queda para la siguiente etapa.")
    if quantity is None:
        notes.append("La cantidad no estaba disponible de forma confiable en la fuente.")

    return {
        "normalized_index": 0,
        "item_uid": None,
        "file_name": file_name,
        "document_type": document_type,
        "sheet_name": source.get("sheet_name"),
        "source_row": source.get("row"),
        "numero_item": _text_or_none(raw_data.get("numero_item")),
        "numero_lote": _text_or_none(raw_data.get("numero_lote")),
        "nombre_descripcion": description,
        "descripcion_detallada_ficha_tecnica": detailed,
        "unidad_medida": _text_or_none(raw_data.get("unidad")),
        "cantidad": quantity,
        "valor_unitario": unitary_value,
        "tipo_valor_unitario": iva_type,
        "valor_unitario_con_iva": unitary_with_iva,
        "valor_total": total_value,
        "estado": "ready" if description and (unitary_value is not None or total_value is not None) else "needs_review",
        "notas": notes,
        "trace": {
            "valor_unitario_origen": unitary_origin,
            "base_economica": (
                "valor_unitario"
                if unitary_value is not None
                else "valor_total"
                if total_value is not None
                else None
            ),
            "headers_originales": headers,
            "raw_original_columns": entity.get("raw_original_columns") or {},
            "raw_numeric_values": {
                "precio_unitario": raw_data.get("precio_unitario"),
                "precio_referencia": raw_data.get("precio_referencia"),
                "valor_total": raw_data.get("valor_total"),
                "cantidad": raw_data.get("cantidad"),
            },
            "confidence": (entity.get("resolution_metadata") or {}).get("confidence"),
            "classification": entity.get("classification"),
            "extraction_clues": extraction_clues,
            "tax_component": tax_component,
            "total_header": headers.get("valor_total"),
        },
    }


def _select_unitary_value(
    raw_data: dict[str, Any],
    *,
    headers: dict[str, Any],
    extraction_clues: dict[str, Any],
) -> tuple[float | int | None, str | None, list[str]]:
    notes: list[str] = []
    explicit_unit = _parse_nullable_number(raw_data.get("precio_unitario"))
    if explicit_unit is not None:
        return explicit_unit, "precio_unitario", notes

    if _reference_behaves_like_total(raw_data, headers=headers, extraction_clues=extraction_clues):
        notes.append("Se evitó tomar precio_referencia como unitario porque las pistas de extracción indican total agregado.")
        return None, None, notes

    reference_unit = _parse_nullable_number(raw_data.get("precio_referencia"))
    if reference_unit is not None:
        notes.append("Se tomó precio_referencia como valor unitario principal.")
        return reference_unit, "precio_referencia", notes

    return None, None, notes


def _select_total_value(
    raw_data: dict[str, Any],
    *,
    headers: dict[str, Any],
    extraction_clues: dict[str, Any],
    unitary_value: float | int | None,
    tax_component: float | int | None,
) -> tuple[float | int | None, list[str]]:
    notes: list[str] = []
    explicit_total = _parse_nullable_number(raw_data.get("valor_total"))
    if explicit_total is not None:
        total_header_text = _normalized_header_text(headers.get("valor_total"))
        if tax_component is not None:
            notes.append("Se descartó valor_total porque la columna corresponde a IVA y no a un total de línea.")
            return None, notes
        if _header_behaves_like_aggregate_total(total_header_text):
            notes.append("Se descartó valor_total porque el encabezado indica un agregado de cotizaciones o referencia, no un total de línea.")
            return None, notes
        if _looks_like_placeholder_reference_zero(explicit_total, headers=headers, unitary_value=unitary_value):
            notes.append("Se descartó valor_total porque el cero reportado parece un placeholder de referencia sin valor económico real.")
            return None, notes
        return explicit_total, notes
    if _reference_behaves_like_total(raw_data, headers=headers, extraction_clues=extraction_clues):
        reference_total = _parse_nullable_number(raw_data.get("precio_referencia"))
        if reference_total is not None:
            notes.append("Se reclasificó precio_referencia como valor_total por pistas estructurales de extracción.")
            return reference_total, notes
    return None, notes


def _infer_iva_type(
    raw_data: dict[str, Any],
    headers: dict[str, Any],
    unitary_origin: str | None,
    *,
    unitary_value: float | int | None,
    tax_component: float | int | None,
) -> str | None:
    iva_value = compact_text(raw_data.get("iva_mode")).lower()
    inspected_headers = [
        compact_text(headers.get("precio_unitario")).lower(),
        compact_text(headers.get("precio_referencia")).lower(),
        compact_text(headers.get("valor_total")).lower(),
    ]
    text = " ".join([iva_value, *inspected_headers, unitary_origin or ""]).strip()
    if not text:
        return None
    if "sin iva" in text:
        return "sin_iva"
    if "con iva" in text or "iva incluido" in text or "incluye iva" in text:
        return "con_iva"
    if unitary_value is not None and tax_component is not None:
        return "sin_iva"
    return None


def _derive_unitary_with_iva(
    *,
    raw_data: dict[str, Any],
    headers: dict[str, Any],
    selected_unitary: float | int | None,
    iva_type: str | None,
    tax_component: float | int | None,
) -> float | int | None:
    if selected_unitary is not None and tax_component is not None:
        return _sanitize_numeric_value(selected_unitary + tax_component)
    if selected_unitary is not None and iva_type == "con_iva":
        return selected_unitary
    return None


def _collect_validation_notes(entity: dict[str, Any]) -> list[str]:
    notes = []
    for reason in (entity.get("acceptance") or {}).get("reasons", []):
        if reason not in notes:
            notes.append(reason)
    for warning in (entity.get("validation") or {}).get("warnings", []):
        message = warning.get("message") if isinstance(warning, dict) else None
        if message and message not in notes:
            notes.append(message)
    return notes


def _parse_nullable_number(value: Any) -> float | int | None:
    parsed = parse_number_like(value)
    return _sanitize_numeric_value(parsed)


def _coerce_extraction_clues(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return {}
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            try:
                parsed = ast.literal_eval(text)
            except (ValueError, SyntaxError):
                return {"raw_text": text}
            return parsed if isinstance(parsed, dict) else {"raw_value": parsed}
        return parsed if isinstance(parsed, dict) else {"raw_value": parsed}
    return {}


def _reference_behaves_like_total(
    raw_data: dict[str, Any],
    *,
    headers: dict[str, Any],
    extraction_clues: dict[str, Any],
) -> bool:
    rebindings = extraction_clues.get("suggested_rebindings") or []
    if any(
        item.get("from") == "precio_referencia" and item.get("to") == "valor_total"
        for item in rebindings
    ):
        return True

    header_text = _normalized_header_text(headers.get("precio_referencia"))
    if not header_text:
        return False
    if any(
        token in header_text
        for token in ("valor mercado", "valor de mercado", "presupuesto oficial", "presupuesto", "valor estimado")
    ):
        quantity = parse_number_like(raw_data.get("cantidad"))
        if quantity is not None and quantity > 1 and not _parse_nullable_number(raw_data.get("precio_unitario")):
            return True
    return False


def _extract_tax_component(
    raw_data: dict[str, Any],
    *,
    headers: dict[str, Any],
) -> tuple[float | int | None, list[str]]:
    total_value = _parse_nullable_number(raw_data.get("valor_total"))
    if total_value is None:
        return None, []
    total_header_text = _normalized_header_text(headers.get("valor_total"))
    if not _header_is_tax_component(total_header_text):
        return None, []
    return total_value, ["Se detectó una columna IVA separada; se usa para derivar valor unitario con IVA y no como total."]


def _header_is_tax_component(header_text: str) -> bool:
    if not header_text:
        return False
    if "iva" in header_text and not any(token in header_text for token in ("total", "con iva", "incluye iva", "unitario con iva")):
        return True
    if "impuesto" in header_text and "total" not in header_text:
        return True
    return False


def _header_behaves_like_aggregate_total(header_text: str) -> bool:
    if not header_text:
        return False
    if "cotizacion" in header_text and "total" in header_text:
        return True
    if "cotizaciones" in header_text and "total" in header_text:
        return True
    if "promedio" in header_text and "total" in header_text:
        return True
    if "referencia total" in header_text:
        return True
    if "total referencia" in header_text:
        return True
    return False


def _looks_like_placeholder_reference_zero(
    value: float | int | None,
    *,
    headers: dict[str, Any],
    unitary_value: float | int | None,
) -> bool:
    if value not in (0, 0.0):
        return False
    if unitary_value is not None:
        return False
    total_header_text = _normalized_header_text(headers.get("valor_total"))
    unit_header_text = _normalized_header_text(headers.get("precio_unitario"))
    suspicious_tokens = ("referencia", "cotizacion", "cotizaciones", "mercado", "presupuesto")
    return any(token in total_header_text for token in suspicious_tokens) or any(token in unit_header_text for token in suspicious_tokens)


def _normalized_header_text(value: Any) -> str:
    return compact_text(value).lower()


def _sanitize_numeric_value(value: float | int | None) -> float | int | None:
    if value is None:
        return None
    decimal_value = Decimal(str(value)).quantize(NORMALIZATION_NUMBER_QUANTUM, rounding=ROUND_HALF_UP)
    if decimal_value == decimal_value.to_integral_value():
        return int(decimal_value)
    normalized = decimal_value.normalize()
    if normalized == normalized.to_integral_value():
        return int(normalized)
    return float(normalized)


def _text_or_none(value: Any) -> str | None:
    text = compact_text(value)
    return text or None


def _normalize_iva_type(value: Any) -> str | None:
    text = compact_text(value).lower().replace("-", "_").replace(" ", "_")
    if text in {"sin_iva", "con_iva"}:
        return text
    return None


def _coerce_manual_notes(value: Any) -> list[str]:
    if isinstance(value, list):
        output = []
        for item in value:
            text = _text_or_none(item)
            if text:
                output.append(text)
        return output
    text = _text_or_none(value)
    return [text] if text else []


def _coerce_manual_source_row(value: Any, fallback_index: int) -> int:
    parsed = parse_number_like(value)
    if isinstance(parsed, (int, float)):
        try:
            return int(parsed)
        except (TypeError, ValueError):
            return fallback_index
    return fallback_index


def _build_item_uid(
    row: dict[str, Any],
    *,
    fallback_index: int,
    seen: set[str],
) -> str:
    parts = [
        _slug_uid_part(row.get("file_name")),
        _slug_uid_part(row.get("sheet_name")),
        _slug_uid_part(row.get("source_row")),
        _slug_uid_part(row.get("numero_lote")),
        _slug_uid_part(row.get("numero_item")),
        _slug_uid_part(row.get("nombre_descripcion")),
    ]
    base = "__".join(part for part in parts if part) or f"item_{fallback_index}"
    candidate = base[:160]
    suffix = 2
    while candidate in seen:
        candidate = f"{base[:140]}__{suffix}"
        suffix += 1
    seen.add(candidate)
    return candidate


def _slug_uid_part(value: Any) -> str:
    text = compact_text(value)
    if not text:
        return ""
    lowered = text.lower()
    cleaned = "".join(char if char.isalnum() else "_" for char in lowered)
    while "__" in cleaned:
        cleaned = cleaned.replace("__", "_")
    return cleaned.strip("_")[:48]


def _sort_key(row: dict[str, Any]) -> tuple[Any, ...]:
    item_text = row.get("numero_item") or ""
    lot_text = row.get("numero_lote") or ""
    return (
        str(row.get("file_name") or "").lower(),
        str(row.get("sheet_name") or "").lower(),
        row.get("source_row") if isinstance(row.get("source_row"), int) else 10**9,
        str(lot_text).lower(),
        _sortable_item(item_text),
        str(row.get("nombre_descripcion") or "").lower(),
    )


def _sortable_item(value: str) -> tuple[int, tuple[int | str, ...]]:
    if not value:
        return (1, ("",))
    parts: list[int | str] = []
    for chunk in value.replace("-", ".").split("."):
        cleaned = chunk.strip()
        if not cleaned:
            continue
        if cleaned.isdigit():
            parts.append(int(cleaned))
        else:
            parts.append(cleaned.lower())
    return (0, tuple(parts) or (value.lower(),))


def _format_row_for_display(row: dict[str, Any], settings: dict[str, Any]) -> dict[str, Any]:
    display_row = dict(row)
    null_label = str(settings.get("null_label") or "null")
    for column in ("cantidad", "valor_unitario", "valor_unitario_con_iva", "valor_total"):
        display_row[column] = format_numeric_value(row.get(column), settings, null_label=null_label)
    for column in (
        "item_uid",
        "numero_item",
        "numero_lote",
        "nombre_descripcion",
        "descripcion_detallada_ficha_tecnica",
        "unidad_medida",
        "tipo_valor_unitario",
        "sheet_name",
    ):
        if display_row.get(column) is None:
            display_row[column] = null_label
    display_row["source_row"] = display_row.get("source_row") if display_row.get("source_row") is not None else null_label
    return display_row


def _collect_declared_totals(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    declared_totals: list[dict[str, Any]] = []
    seen: set[tuple[Any, ...]] = set()
    for row in rows:
        clues = ((row.get("trace") or {}).get("extraction_clues") or {})
        for item in clues.get("declared_totals") or []:
            signature = (
                item.get("page_number"),
                item.get("block_id"),
                item.get("amount"),
                tuple(item.get("matched_keywords") or []),
            )
            if signature in seen:
                continue
            seen.add(signature)
            declared_totals.append(item)
    return declared_totals


def _sum_numeric_column(rows: list[dict[str, Any]], column_name: str) -> float | int | None:
    values = [row.get(column_name) for row in rows if isinstance(row.get(column_name), (int, float))]
    if not values:
        return None
    total = sum(Decimal(str(value)) for value in values)
    if total == total.to_integral_value():
        return int(total)
    return float(total)


def build_reconciliation_alerts(
    *,
    declared_totals: list[dict[str, Any]],
    computed_amount: float | int | None,
    message_subject: str,
) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []
    if computed_amount is None:
        return alerts
    computed_decimal = Decimal(str(computed_amount))
    for item in declared_totals:
        declared_amount = item.get("amount")
        if not isinstance(declared_amount, (int, float)):
            continue
        declared_decimal = Decimal(str(declared_amount))
        difference = computed_decimal - declared_decimal
        abs_difference = abs(difference)
        ratio = abs_difference / declared_decimal if declared_decimal != 0 else Decimal("0")
        matched_keywords = [str(keyword).lower() for keyword in (item.get("matched_keywords") or [])]
        budget_context = any(
            token in keyword
            for keyword in matched_keywords
            for token in ("presupuesto", "valor estimado", "precio del mercado")
        )
        if difference == difference.to_integral_value():
            difference_value: float | int = int(difference)
        else:
            difference_value = float(difference)
        if difference == 0:
            level = "info"
            kind = "declared_total_match"
            message = (
                f"El documento declara un total de {declared_amount} en la página {item.get('page_number')} "
                f"y {message_subject} coincide con ese valor."
            )
        elif abs_difference <= SMALL_DIFF_ABSOLUTE or ratio <= SMALL_DIFF_RATIO:
            level = "warning"
            kind = "declared_total_small_mismatch"
            message = (
                f"El documento declara un total de {declared_amount} en la página {item.get('page_number')} "
                f"y {message_subject} es {computed_amount}. La diferencia es pequeña ({difference_value}) y "
                "conviene revisarla como posible inconsistencia de datos o redondeo."
            )
        elif budget_context and abs_difference >= LARGE_DIFF_ABSOLUTE and ratio >= LARGE_DIFF_RATIO:
            level = "info"
            kind = "declared_total_budget_gap"
            message = (
                f"El documento declara un total de {declared_amount} en la página {item.get('page_number')} "
                f"y {message_subject} es {computed_amount}. La diferencia es amplia ({difference_value}) y, "
                "por el contexto de presupuesto oficial / valor estimado, puede corresponder a un criterio "
                "presupuestal distinto a la suma simple de ítems."
            )
        else:
            level = "warning"
            kind = "declared_total_mismatch"
            message = (
                f"El documento declara un total de {declared_amount} en la página {item.get('page_number')} "
                f"y {message_subject} es {computed_amount} (diferencia: {difference_value})."
            )
        alerts.append(
            {
                "level": level,
                "kind": kind,
                "page_number": item.get("page_number"),
                "declared_amount": declared_amount,
                "computed_amount": computed_amount,
                "difference": difference_value,
                "difference_ratio": float(ratio),
                "message": message,
            }
        )
    return alerts


def format_numeric_value(
    value: Any,
    settings: dict[str, Any] | None = None,
    *,
    null_label: str | None = None,
) -> str:
    effective = {
        **DEFAULT_NUMBER_FORMAT,
        **(settings or {}),
    }
    decimal_separator = str(effective.get("decimal_separator") or ",")
    thousand_separator = str(effective.get("thousand_separator") or "")
    null_marker = null_label if null_label is not None else str(effective.get("null_label") or "null")
    hide_decimals = bool(effective.get("hide_decimals", True))
    if value is None:
        return null_marker
    decimal_value = _to_decimal(value)
    if decimal_value is None:
        return compact_text(value) or null_marker
    if hide_decimals:
        rounded_value = decimal_value.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        base = format(rounded_value, "f").partition(".")[0]
        sign = ""
        if base.startswith("-"):
            sign = "-"
            base = base[1:]
        integer_part = _apply_thousands_separator(base, thousand_separator)
        return f"{sign}{integer_part}"
    base = format(decimal_value, "f")
    if "." in base:
        base = base.rstrip("0").rstrip(".")
    sign = ""
    if base.startswith("-"):
        sign = "-"
        base = base[1:]
    integer_part, _, fractional_part = base.partition(".")
    integer_part = _apply_thousands_separator(integer_part, thousand_separator)
    if fractional_part:
        return f"{sign}{integer_part}{decimal_separator}{fractional_part}"
    return f"{sign}{integer_part}"


def _apply_thousands_separator(integer_part: str, separator: str) -> str:
    if not separator or len(integer_part) <= 3:
        return integer_part
    reversed_digits = integer_part[::-1]
    grouped = [reversed_digits[index : index + 3] for index in range(0, len(reversed_digits), 3)]
    return separator.join(chunk[::-1] for chunk in grouped[::-1])


def _to_decimal(value: Any) -> Decimal | None:
    if isinstance(value, Decimal):
        return value
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        return Decimal(str(value))
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
