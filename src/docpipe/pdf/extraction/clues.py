from __future__ import annotations

import re
from typing import Any

from docpipe.core.models import CellData, ColumnBinding, DetectedRegion
from docpipe.core.utils import compact_text, normalize_text, parse_number_like
from docpipe.pdf.models import PDFDocumentData, PDFTableCandidate
from docpipe.pdf.reconstruction.table_reconstructor import SyntheticSheetBundle


TOTAL_HINTS = {
    "gran total",
    "subtotal",
    "suma",
    "total",
    "total general",
    "valor total del proceso",
}
MARKET_TOTAL_HEADERS = {
    "valor mercado",
    "valor de mercado",
    "valor promedio mercado",
    "presupuesto",
    "presupuesto oficial",
    "valor estimado",
}
UNIT_PRICE_HINTS = {
    "precio referencia",
    "precio de referencia",
    "precio techo",
    "unitario",
    "sin iva",
    "con iva",
}
DECLARED_TOTAL_HINTS = {
    "valor estimado",
    "precio del mercado",
    "presupuesto oficial",
    "presupuesto",
    "incluido iva",
    "incluye iva",
}
MONEY_RE = re.compile(r"\$\s*[0-9]{1,3}(?:[.,][0-9]{3})+(?:[.,][0-9]{1,2})?")


def analyze_region_clues(
    *,
    candidate: PDFTableCandidate,
    region: DetectedRegion,
    bundle: SyntheticSheetBundle,
    document: PDFDocumentData | None = None,
) -> dict[str, Any]:
    bindings = {binding.field_name: binding for binding in region.columns}
    price_reference_binding = bindings.get("precio_referencia")
    quantity_binding = bindings.get("cantidad")
    description_binding = bindings.get("descripcion")
    if price_reference_binding is None:
        return {"signals": [], "footer_totals": [], "suggested_rebindings": []}

    normalized_header = normalize_text(price_reference_binding.header_text)
    sampled_rows = 0
    quantity_gt_one_rows = 0
    footer_totals: list[dict[str, Any]] = []

    for row_cells in bundle.sheet.rows[max(region.header_row, 1) :]:
        description_value = _cell_value(row_cells, description_binding.column_index if description_binding else None)
        quantity_value = parse_number_like(
            _cell_value(row_cells, quantity_binding.column_index if quantity_binding else None)
        )
        economic_value = parse_number_like(_cell_value(row_cells, price_reference_binding.column_index))
        all_text = " ".join(compact_text(cell.value) for cell in row_cells if compact_text(cell.value))
        normalized_row_text = normalize_text(all_text)
        if any(hint in normalized_row_text for hint in TOTAL_HINTS):
            if economic_value is not None:
                footer_totals.append(
                    {
                        "row_index": row_cells[0].row if row_cells else None,
                        "label": all_text,
                        "column_letter": price_reference_binding.column_letter,
                        "header_text": price_reference_binding.header_text,
                        "value": economic_value,
                    }
                )
            continue
        if not compact_text(description_value) or economic_value is None:
            continue
        sampled_rows += 1
        if quantity_value is not None and quantity_value > 1:
            quantity_gt_one_rows += 1

    quantity_ratio = round((quantity_gt_one_rows / sampled_rows), 4) if sampled_rows else 0.0
    ambiguous_market_header = any(token in normalized_header for token in MARKET_TOTAL_HEADERS)
    explicit_unit_hint = any(token in normalized_header for token in UNIT_PRICE_HINTS)
    only_economic_binding = not any(
        field_name in bindings for field_name in ("precio_unitario", "valor_total")
    )
    declared_totals = _detect_declared_totals(document=document, candidate=candidate)

    signals: list[str] = []
    suggested_rebindings: list[dict[str, Any]] = []
    if ambiguous_market_header:
        signals.append("ambiguous_market_header")
    if footer_totals:
        signals.append("footer_total_detected")
    if declared_totals:
        signals.append("declared_total_detected")
    if sampled_rows:
        signals.append(f"quantity_gt_one_ratio={quantity_ratio}")

    should_rebind_to_total = (
        ambiguous_market_header
        and only_economic_binding
        and not explicit_unit_hint
        and (
            bool(footer_totals)
            or (sampled_rows >= 5 and quantity_ratio >= 0.7)
        )
    )
    if should_rebind_to_total:
        rationale = (
            "Header 'VALOR MERCADO' behaved like an aggregate total: "
            f"sampled_rows={sampled_rows}, quantity_gt_one_ratio={quantity_ratio}"
        )
        if footer_totals:
            rationale += ", footer total detected"
        if declared_totals:
            rationale += ", document declared total detected"
        suggested_rebindings.append(
            {
                "from": "precio_referencia",
                "to": "valor_total",
                "confidence": 0.95 if footer_totals else 0.78,
                "reason": rationale,
            }
        )

    return {
        "header_text": price_reference_binding.header_text,
        "signals": signals,
        "footer_totals": footer_totals,
        "declared_totals": declared_totals,
        "sampled_rows": sampled_rows,
        "quantity_gt_one_ratio": quantity_ratio,
        "suggested_rebindings": suggested_rebindings,
        "source_pages": list(candidate.source_pages),
    }


def apply_region_clue_rebindings(region: DetectedRegion, clues: dict[str, Any]) -> list[str]:
    notes: list[str] = []
    rebindings = clues.get("suggested_rebindings") or []
    if not rebindings:
        return notes

    new_columns: list[ColumnBinding] = []
    for binding in region.columns:
        replacement = next(
            (
                item
                for item in rebindings
                if item.get("from") == binding.field_name
            ),
            None,
        )
        if replacement is None:
            new_columns.append(binding)
            continue
        new_columns.append(
            ColumnBinding(
                field_name=str(replacement["to"]),
                column_index=binding.column_index,
                header_text=binding.header_text,
                confidence=max(binding.confidence, float(replacement.get("confidence") or 0.0)),
                matched_alias="heuristic_pdf_clue",
            )
        )
        notes.append(str(replacement.get("reason") or ""))
    if notes:
        region.columns = new_columns
        region.warnings.extend(note for note in notes if note and note not in region.warnings)
    return [note for note in notes if note]


def _cell_value(row_cells: list[CellData], column_index: int | None) -> Any:
    if column_index is None:
        return None
    for cell in row_cells:
        if cell.column_index == column_index:
            return cell.value
    return None


def _detect_declared_totals(
    *,
    document: PDFDocumentData | None,
    candidate: PDFTableCandidate,
) -> list[dict[str, Any]]:
    if document is None:
        return []
    page_lookup = {page.page_number: page for page in document.pages}
    declared_totals: list[dict[str, Any]] = []
    seen: set[tuple[int, int | float, str]] = set()
    for page_number in candidate.source_pages:
        page = page_lookup.get(page_number)
        if page is None:
            continue
        for block in page.blocks:
            text = compact_text(block.text)
            if len(text) < 20:
                continue
            normalized = normalize_text(text)
            matched_keywords = [hint for hint in DECLARED_TOTAL_HINTS if hint in normalized]
            if not matched_keywords:
                continue
            amount = _extract_first_amount(text)
            if amount is None:
                continue
            signature = (page_number, amount, text[:120])
            if signature in seen:
                continue
            seen.add(signature)
            declared_totals.append(
                {
                    "page_number": page_number,
                    "block_id": block.block_id,
                    "amount": amount,
                    "matched_keywords": matched_keywords,
                    "includes_iva": "incluido iva" in normalized or "incluye iva" in normalized,
                    "text_excerpt": text[:400],
                }
            )
    return declared_totals


def _extract_first_amount(text: str) -> float | int | None:
    match = MONEY_RE.search(text)
    if not match:
        return None
    return parse_number_like(match.group(0))
