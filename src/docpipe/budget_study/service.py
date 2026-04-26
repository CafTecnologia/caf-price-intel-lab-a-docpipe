from __future__ import annotations

from copy import deepcopy
from typing import Any

from docpipe.normalization.service import (
    DEFAULT_NUMBER_FORMAT,
    build_reconciliation_alerts,
    format_numeric_value,
)


BUDGET_STUDY_COLUMNS = [
    "study_index",
    "file_name",
    "numero_lote",
    "numero_item",
    "descripcion_bien_servicio",
    "unidad_medida",
    "cantidad",
    "costo_unit",
    "tipo_costo_mercado",
    "precio_referencia",
    "tipo_valor_referencia",
    "referencia_total",
    "costo_total",
    "porcentaje_costo_x_ref",
    "porcentaje_maximo_a_subir",
    "aumento_ganancia_pct",
    "precio_oferta_unit",
    "precio_oferta_total",
    "mayor_o_igual",
    "porcentaje_descuento",
    "estado",
    "notas",
]


def build_budget_study_payload(
    normalized_payload: dict[str, Any],
    benchmark_payload: dict[str, Any] | None = None,
    budget_payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    rows = normalized_payload.get("rows") or []
    benchmark_lookup = _build_benchmark_lookup(benchmark_payload)
    budget_override_lookup = _build_budget_override_lookup(budget_payload)
    study_rows: list[dict[str, Any]] = []
    total_reference = 0.0
    total_cost = 0.0
    total_offer = 0.0
    rows_with_reference = 0
    auto_item_rows = 0
    rows_with_offer = 0
    manual_adjustment_rows = 0

    for index, row in enumerate(rows, start=1):
        benchmark_row = benchmark_lookup.get(row.get("item_uid")) or benchmark_lookup.get(row.get("normalized_index"))
        budget_override = (
            budget_override_lookup.get(row.get("item_uid"))
            or budget_override_lookup.get(row.get("normalized_index"))
            or budget_override_lookup.get(index)
        )
        study_row = _build_study_row(row=row, index=index, benchmark_row=benchmark_row, budget_override=budget_override)
        if study_row["numero_item_autogenerado"]:
            auto_item_rows += 1
        if study_row["precio_referencia"] is not None:
            rows_with_reference += 1
        if isinstance(study_row["referencia_total"], (int, float)):
            total_reference += float(study_row["referencia_total"])
        if isinstance(study_row["costo_total"], (int, float)):
            total_cost += float(study_row["costo_total"])
        if isinstance(study_row["precio_oferta_total"], (int, float)):
            total_offer += float(study_row["precio_oferta_total"])
            rows_with_offer += 1
        if isinstance(study_row["aumento_ganancia_pct"], (int, float)):
            manual_adjustment_rows += 1
        study_rows.append(study_row)

    global_notes = _extract_global_notes(study_rows)
    review_rows = sum(1 for row in study_rows if row["estado"] != "ready")
    rows_with_market_cost = sum(
        1 for row in study_rows if isinstance(row.get("costo_unit"), (int, float)) and float(row.get("costo_unit")) > 0
    )
    if benchmark_lookup and rows_with_market_cost:
        global_notes.append(f"Costo benchmark disponible en {rows_with_market_cost} ítems.")
    if benchmark_lookup and rows_with_market_cost < len(study_rows):
        global_notes.append("Hay ítems sin costo benchmark y conviene revisarlos.")
    declared_totals = list((normalized_payload.get("summary") or {}).get("declared_totals") or [])
    reconciliation_alerts = build_reconciliation_alerts(
        declared_totals=declared_totals,
        computed_amount=total_reference,
        message_subject="la suma actual de referencias del estudio",
    )
    return {
        "module": "budget_study",
        "version": "1.0",
        "source_module": "normalization",
        "benchmark_enabled": bool(benchmark_lookup),
        "columns": BUDGET_STUDY_COLUMNS,
        "summary": {
            "rows_total": len(study_rows),
            "rows_with_reference": rows_with_reference,
            "review_rows": review_rows,
            "files_processed": normalized_payload.get("summary", {}).get("files_processed", 0),
            "total_reference": total_reference,
            "total_cost": total_cost,
            "total_offer": total_offer,
            "offer_vs_reference": _divide_nullable(total_offer, total_reference),
            "auto_item_rows": auto_item_rows,
            "item_header_label": "No. item (autonumerado si faltÃ³)" if auto_item_rows else "No. item",
            "declared_totals": declared_totals,
            "reconciliation_alerts": reconciliation_alerts,
            "global_notes": global_notes,
            "rows_with_market_cost": rows_with_market_cost,
            "rows_with_offer": rows_with_offer,
            "manual_adjustment_rows": manual_adjustment_rows,
        },
        "rows": study_rows,
    }


def format_budget_study_payload(
    payload: dict[str, Any],
    number_format: dict[str, Any] | None = None,
) -> dict[str, Any]:
    settings = {
        **DEFAULT_NUMBER_FORMAT,
        **(number_format or {}),
    }
    formatted = deepcopy(payload)
    formatted["number_format"] = settings
    formatted["display_rows"] = [_format_study_row(row, settings) for row in payload.get("rows", [])]
    return formatted


def _build_study_row(
    *,
    row: dict[str, Any],
    index: int,
    benchmark_row: dict[str, Any] | None = None,
    budget_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    trace = row.get("trace") or {}
    raw_numeric = trace.get("raw_numeric_values") or {}
    quantity = row.get("cantidad")
    reference_price, reference_source = _pick_reference_price(row, raw_numeric, trace)
    reference_total = _multiply_nullable(reference_price, quantity)
    market_unit_cost = benchmark_row.get("costo_unitario_mercado") if isinstance(benchmark_row, dict) else None
    if isinstance(market_unit_cost, (int, float)) and float(market_unit_cost) <= 0:
        market_unit_cost = None
    market_total = _multiply_nullable(market_unit_cost, quantity)
    gain_multiplier = _resolve_gain_multiplier(budget_override)
    pct_cost_vs_reference = _divide_nullable(market_unit_cost, reference_price)
    computed_pct_max_up = _divide_nullable(reference_price, market_unit_cost)
    pct_max_up = gain_multiplier if gain_multiplier is not None else computed_pct_max_up
    offer_unit_price = _multiply_nullable(market_unit_cost, gain_multiplier)
    offer_total = _multiply_nullable(offer_unit_price, quantity)
    discount_pct = _divide_nullable(offer_unit_price, reference_price)
    reference_vat_type = row.get("tipo_valor_unitario")
    market_vat_type = (benchmark_row or {}).get("vat_info") if isinstance(benchmark_row, dict) else None
    item_number = row.get("numero_item") or str(index)
    item_autogenerated = not bool(row.get("numero_item"))
    greater_equal = None
    if isinstance(reference_price, (int, float)) and isinstance(offer_unit_price, (int, float)):
        greater_equal = "Sí" if reference_price >= offer_unit_price else "No"

    notes = [_compact_budget_note(note) for note in (row.get("notas") or [])]
    benchmark_notes = [_compact_budget_note(note) for note in ((benchmark_row or {}).get("observaciones") or "").split(" | ") if note]
    if reference_source == "precio_referencia_explicito":
        notes.append("Referencia tomada del campo explícito.")
    elif reference_source in {"valor_unitario_normalizado", "precio_unitario_normalizado", "precio_referencia_normalizado"}:
        notes.append("Referencia tomada del valor unitario.")
    elif reference_source == "derivado_desde_valor_total":
        notes.append("Referencia derivada de total / cantidad.")
    else:
        notes.append("Sin referencia utilizable.")
    if reference_vat_type == "sin_iva":
        notes.append("Referencia entidad sin IVA.")
    elif reference_vat_type == "con_iva":
        notes.append("Referencia entidad con IVA.")

    if item_autogenerated:
        notes.append("Ítem autonumerado.")
    if market_unit_cost is None:
        notes.append("Costo UNIT pendiente.")
    if gain_multiplier is not None:
        notes.append("Oferta calculada con porcentaje manual.")
    notes.extend(benchmark_notes)

    return {
        "study_index": index,
        "file_name": row.get("file_name"),
        "numero_lote": row.get("numero_lote"),
        "numero_item": item_number,
        "numero_item_autogenerado": item_autogenerated,
        "descripcion_bien_servicio": row.get("nombre_descripcion"),
        "unidad_medida": row.get("unidad_medida"),
        "cantidad": quantity,
        "costo_unit": market_unit_cost,
        "tipo_costo_mercado": market_vat_type,
        "precio_referencia": reference_price,
        "tipo_valor_referencia": reference_vat_type,
        "referencia_total": reference_total,
        "costo_total": market_total,
        "porcentaje_costo_x_ref": pct_cost_vs_reference,
        "porcentaje_maximo_a_subir": pct_max_up,
        "aumento_ganancia_pct": gain_multiplier,
        "precio_oferta_unit": offer_unit_price,
        "precio_oferta_total": offer_total,
        "mayor_o_igual": greater_equal,
        "porcentaje_descuento": discount_pct,
        "estado": "ready" if row.get("nombre_descripcion") and reference_price is not None else "needs_review",
        "notas": _unique_notes(notes),
        "trace": {
            "item_uid": row.get("item_uid"),
            "normalized_index": row.get("normalized_index"),
            "source_row": row.get("source_row"),
            "sheet_name": row.get("sheet_name"),
            "raw_numeric_values": raw_numeric,
            "valor_unitario_trace": trace.get("valor_unitario_origen"),
            "base_economica": trace.get("base_economica"),
            "reference_source": reference_source,
            "benchmark_source_summary": (benchmark_row or {}).get("source_summary"),
            "benchmark_confidence": (benchmark_row or {}).get("confidence"),
            "tipo_valor_referencia": reference_vat_type,
            "tipo_costo_mercado": market_vat_type,
            "aumento_ganancia_pct": gain_multiplier,
            "manual_offer_multiplier": gain_multiplier,
            "computed_pct_maximo_a_subir": computed_pct_max_up,
        },
    }


def _build_benchmark_lookup(benchmark_payload: dict[str, Any] | None) -> dict[Any, dict[str, Any]]:
    if not isinstance(benchmark_payload, dict):
        return {}
    lookup: dict[Any, dict[str, Any]] = {}
    for row in benchmark_payload.get("rows") or []:
        item_uid = row.get("item_uid")
        if item_uid:
            lookup[item_uid] = row
        normalized_index = row.get("normalized_index")
        if normalized_index is None:
            continue
        lookup[normalized_index] = row
    return lookup


def _build_budget_override_lookup(budget_payload: dict[str, Any] | None) -> dict[Any, dict[str, Any]]:
    if not isinstance(budget_payload, dict):
        return {}
    lookup: dict[Any, dict[str, Any]] = {}
    for index, row in enumerate(budget_payload.get("rows") or [], start=1):
        if not isinstance(row, dict):
            continue
        override = {
            "aumento_ganancia_pct": _coerce_numeric(row.get("aumento_ganancia_pct")),
            "porcentaje_maximo_a_subir": _coerce_numeric(row.get("porcentaje_maximo_a_subir")),
        }
        trace = row.get("trace") if isinstance(row.get("trace"), dict) else {}
        item_uid = trace.get("item_uid") or row.get("item_uid")
        normalized_index = trace.get("normalized_index") or row.get("normalized_index")
        study_index = row.get("study_index") or index
        if item_uid:
            lookup[item_uid] = override
        if normalized_index is not None:
            lookup[normalized_index] = override
        lookup[study_index] = override
    return lookup


def _resolve_gain_multiplier(budget_override: dict[str, Any] | None) -> float | int | None:
    if not isinstance(budget_override, dict):
        return None
    max_up = _coerce_numeric(budget_override.get("porcentaje_maximo_a_subir"))
    if max_up is not None:
        return max_up
    return _coerce_numeric(budget_override.get("aumento_ganancia_pct"))


def _pick_reference_price(
    row: dict[str, Any],
    raw_numeric: dict[str, Any],
    trace: dict[str, Any],
) -> tuple[float | int | None, str | None]:
    base_economica = trace.get("base_economica")
    normalized = row.get("valor_unitario")
    total_value = row.get("valor_total")
    quantity = row.get("cantidad")
    explicit = raw_numeric.get("precio_referencia")

    if base_economica == "valor_total":
        derived = _derive_reference_from_total(total_value, quantity)
        return derived, "derivado_desde_valor_total" if derived is not None else None

    if isinstance(normalized, (int, float)):
        origin = trace.get("valor_unitario_origen")
        if origin == "precio_unitario":
            return normalized, "precio_unitario_normalizado"
        if origin == "precio_referencia":
            return normalized, "precio_referencia_normalizado"
        return normalized, "valor_unitario_normalizado"

    if isinstance(explicit, (int, float)):
        return explicit, "precio_referencia_explicito"

    derived = _derive_reference_from_total(total_value, quantity)
    if derived is not None:
        return derived, "derivado_desde_valor_total"
    return None, None


def _derive_reference_from_total(total_value: Any, quantity: Any) -> float | int | None:
    if isinstance(total_value, (int, float)) and isinstance(quantity, (int, float)) and quantity not in (0, 0.0):
        derived = total_value / quantity
        if isinstance(total_value, int) and isinstance(quantity, int) and total_value % quantity == 0:
            return int(derived)
        return float(derived)
    return None


def _multiply_nullable(left: Any, right: Any) -> float | int | None:
    if not isinstance(left, (int, float)) or not isinstance(right, (int, float)):
        return None
    value = left * right
    if isinstance(left, int) and isinstance(right, int):
        return int(value)
    return float(value)


def _divide_nullable(numerator: Any, denominator: Any) -> float | int | None:
    if not isinstance(numerator, (int, float)) or not isinstance(denominator, (int, float)):
        return None
    if denominator in (0, 0.0):
        return None
    value = numerator / denominator
    if isinstance(numerator, int) and isinstance(denominator, int) and numerator % denominator == 0:
        return int(value)
    return float(value)


def _coerce_numeric(value: Any) -> float | int | None:
    if isinstance(value, (int, float)):
        return value
    if value in (None, ""):
        return None
    try:
        parsed = float(str(value).strip())
    except (TypeError, ValueError):
        return None
    if parsed.is_integer():
        return int(parsed)
    return parsed


def _format_study_row(row: dict[str, Any], settings: dict[str, Any]) -> dict[str, Any]:
    display = dict(row)
    blank_label = ""
    numeric_columns = (
        "cantidad",
        "costo_unit",
        "precio_referencia",
        "referencia_total",
        "costo_total",
        "porcentaje_costo_x_ref",
        "porcentaje_maximo_a_subir",
        "aumento_ganancia_pct",
        "precio_oferta_unit",
        "precio_oferta_total",
        "porcentaje_descuento",
    )
    for column in numeric_columns:
        display[column] = format_numeric_value(row.get(column), settings, null_label=blank_label)
    for column in (
        "file_name",
        "numero_lote",
        "descripcion_bien_servicio",
        "unidad_medida",
        "mayor_o_igual",
        "tipo_costo_mercado",
        "tipo_valor_referencia",
    ):
        if display.get(column) is None:
            display[column] = blank_label
    if display.get("numero_item") is None:
        display["numero_item"] = blank_label
    return display


def _unique_notes(notes: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for note in notes:
        text = str(note or "").strip()
        if not text or text in seen:
            continue
        seen.add(text)
        ordered.append(text)
    return ordered


def _extract_global_notes(study_rows: list[dict[str, Any]]) -> list[str]:
    if len(study_rows) <= 1:
        return []

    note_counts: dict[str, int] = {}
    for row in study_rows:
        for note in set(row.get("notas") or []):
            note_counts[note] = note_counts.get(note, 0) + 1

    global_notes = [note for note, count in note_counts.items() if count == len(study_rows)]
    if not global_notes:
        return []

    for row in study_rows:
        row["notas"] = [note for note in (row.get("notas") or []) if note not in global_notes]
    return global_notes


def _compact_budget_note(note: Any) -> str:
    text = str(note or "").strip()
    if not text:
        return ""

    replacements = {
        "No se identificó un valor unitario utilizable.": "Sin valor unitario claro.",
        "No se identificÃ³ un valor unitario utilizable.": "Sin valor unitario claro.",
        "Se encontró valor total sin valor unitario; la derivación queda para la siguiente etapa.": "Hay valor total; unitario pendiente.",
        "Se encontrÃ³ valor total sin valor unitario; la derivaciÃ³n queda para la siguiente etapa.": "Hay valor total; unitario pendiente.",
        "Precio de referencia derivado desde valor_total / cantidad en esta etapa.": "Referencia derivada de total / cantidad.",
        "Costo UNIT queda vacío en esta etapa por definición del flujo.": "Costo UNIT pendiente.",
        "Costo UNIT queda vacÃ­o en esta etapa por definiciÃ³n del flujo.": "Costo UNIT pendiente.",
        "No. item autonumerado por ausencia de dato original.": "Ítem autonumerado.",
        "Precio de referencia tomado del valor unitario normalizado por ausencia de precio_referencia explícito.": "Referencia tomada del valor unitario.",
        "Precio de referencia tomado del valor unitario normalizado por ausencia de precio_referencia explÃ­cito.": "Referencia tomada del valor unitario.",
        "Precio de referencia tomado del campo explícito precio_referencia.": "Referencia tomada del campo explícito.",
        "Precio de referencia tomado del campo explÃ­cito precio_referencia.": "Referencia tomada del campo explícito.",
        "No se identificó un precio de referencia utilizable.": "Sin referencia utilizable.",
        "No se identificÃ³ un precio de referencia utilizable.": "Sin referencia utilizable.",
    }
    for source, target in replacements.items():
        text = text.replace(source, target)
    return text
