from __future__ import annotations

from dataclasses import dataclass

from docpipe.core.models import CellData, SheetData
from docpipe.core.utils import compact_text, normalize_text
from docpipe.pdf.models import PDFTableCandidate


@dataclass(slots=True)
class SyntheticSheetBundle:
    sheet: SheetData
    row_metadata: dict[int, dict[str, object]]


def merge_multipage_candidates(candidates: list[PDFTableCandidate]) -> list[PDFTableCandidate]:
    if not candidates:
        return []
    ordered = sorted(candidates, key=lambda item: (item.page_start, item.table_id))
    merged: list[PDFTableCandidate] = []
    current = ordered[0]
    for candidate in ordered[1:]:
        if _can_merge(current, candidate):
            current.rows.extend(_rows_to_append_when_merging(current, candidate))
            current.page_end = candidate.page_end
            current.source_pages.extend(page for page in candidate.source_pages if page not in current.source_pages)
            current.warnings.append(f"Merged continuation from {candidate.table_id}")
            continue
        merged.append(current)
        current = candidate
    merged.append(current)
    return merged


def build_synthetic_sheet(candidate: PDFTableCandidate) -> SyntheticSheetBundle:
    rows: list[list[CellData]] = []
    row_metadata: dict[int, dict[str, object]] = {}
    normalized_candidate_rows = _align_sparse_rows_to_header(candidate.rows)
    width = max((len(row) for row in normalized_candidate_rows), default=0)
    for row_index, values in enumerate(normalized_candidate_rows, start=1):
        padded = list(values) + [""] * max(0, width - len(values))
        rows.append(
            [
                CellData(
                    row=row_index,
                    column_index=column_index,
                    value=value,
                    hidden=False,
                )
                for column_index, value in enumerate(padded, start=1)
            ]
        )
        row_metadata[row_index] = {
            "page_start": candidate.page_start,
            "page_end": candidate.page_end,
            "section_title": candidate.section_title,
            "section_id": candidate.section_id,
            "table_id": candidate.table_id,
            "source_pages": list(candidate.source_pages),
            "bbox": candidate.bbox,
        }
    return SyntheticSheetBundle(
        sheet=SheetData(
            name=f"PDF {candidate.table_id}",
            index=max(candidate.page_start - 1, 0),
            rows=rows,
            merged_ranges=[],
        ),
        row_metadata=row_metadata,
    )


def _can_merge(left: PDFTableCandidate, right: PDFTableCandidate) -> bool:
    if right.page_start != left.page_end + 1:
        return False
    if not left.rows or not right.rows:
        return False
    continuation_like = _looks_like_continuation_page(left, right)
    left_header = [normalize_text(value) for value in left.rows[0] if compact_text(value)]
    right_header = [normalize_text(value) for value in right.rows[0] if compact_text(value)]
    if not left_header or not right_header:
        return False
    overlap = len(set(left_header) & set(right_header))
    if overlap >= max(2, min(len(left_header), len(right_header)) // 2):
        return True
    if (
        left.section_title
        and right.section_title
        and normalize_text(left.section_title) != normalize_text(right.section_title)
        and not continuation_like
    ):
        return False
    return continuation_like


def _align_sparse_rows_to_header(rows: list[list[str]]) -> list[list[str]]:
    if not rows:
        return []
    width = max((len(row) for row in rows), default=0)
    if width == 0:
        return rows
    padded_rows = [list(row) + [""] * max(0, width - len(row)) for row in rows]
    header_index = _find_header_row_index(padded_rows)
    if header_index is None:
        return padded_rows
    header_row = padded_rows[header_index]
    anchors = [index for index, value in enumerate(header_row) if compact_text(value)]
    if len(anchors) < 2:
        return padded_rows

    aligned: list[list[str]] = []
    for row_index, row in enumerate(padded_rows):
        if row_index <= header_index:
            aligned.append(row)
            continue
        new_row = [""] * width
        money_anchors = [
            anchor
            for anchor in anchors
            if _header_kind(header_row[anchor] if anchor < len(header_row) else "") == "money"
        ]
        money_positions = [
            column_index for column_index, value in enumerate(row) if _looks_like_money_value(compact_text(value))
        ]
        money_position_targets = _map_money_positions_to_anchors(money_positions, money_anchors)
        for column_index, value in enumerate(row):
            cleaned = compact_text(value)
            if not cleaned:
                continue
            forced_money_target = column_index in money_position_targets
            target_index = (
                money_position_targets[column_index]
                if forced_money_target
                else _target_header_anchor_for_value(
                    column_index=column_index,
                    value=cleaned,
                    header_row=header_row,
                    anchors=anchors,
                )
            )
            if target_index is None or (not forced_money_target and abs(target_index - column_index) > 2):
                target_index = column_index
            if new_row[target_index]:
                new_row[target_index] = f"{new_row[target_index]} {cleaned}"
            else:
                new_row[target_index] = value
        while new_row and not compact_text(new_row[-1]):
            new_row.pop()
        aligned.append(new_row)
    return aligned


def _find_header_row_index(rows: list[list[str]]) -> int | None:
    header_tokens = {
        "item",
        "descripcion",
        "descripciÃ³n",
        "elementos",
        "unidad",
        "cant",
        "cantidad",
        "valor",
        "precio",
        "total",
    }
    for index, row in enumerate(rows[:5]):
        normalized_values = [normalize_text(value) for value in row if compact_text(value)]
        matches = sum(1 for value in normalized_values if any(token in value for token in header_tokens))
        if matches >= 2:
            return index
    return None


def _nearest_header_anchor(column_index: int, anchors: list[int]) -> int | None:
    if not anchors:
        return None
    return min(anchors, key=lambda anchor: (abs(anchor - column_index), anchor > column_index))


def _target_header_anchor_for_value(
    *,
    column_index: int,
    value: str,
    header_row: list[str],
    anchors: list[int],
) -> int | None:
    if column_index in anchors:
        return column_index
    if _looks_like_money_value(value):
        money_anchors = [
            anchor
            for anchor in anchors
            if _header_kind(header_row[anchor] if anchor < len(header_row) else "") == "money"
        ]
        if money_anchors:
            return min(money_anchors, key=lambda anchor: (abs(anchor - column_index), anchor < column_index))
    return _nearest_header_anchor(column_index, anchors)


def _header_kind(value: str) -> str:
    normalized = normalize_text(value)
    if any(token in normalized for token in ("valor", "precio", "total", "cotizado", "mercado")):
        return "money"
    if "cant" in normalized or "cantidad" in normalized:
        return "quantity"
    if "unidad" in normalized:
        return "unit"
    return "text"


def _looks_like_money_value(value: str) -> bool:
    cleaned = compact_text(value)
    if not cleaned:
        return False
    if "$" in cleaned:
        return True
    if any(char.isalpha() for char in cleaned):
        return False
    digits = [char for char in cleaned if char.isdigit()]
    separators = [char for char in cleaned if char in {".", ","}]
    return len(digits) >= 4 and bool(separators)


def _map_money_positions_to_anchors(money_positions: list[int], money_anchors: list[int]) -> dict[int, int]:
    if not money_positions or not money_anchors:
        return {}
    positions = sorted(money_positions)
    anchors = sorted(money_anchors)
    if len(positions) >= 2 and len(anchors) >= 2:
        return {position: anchor for position, anchor in zip(positions[-len(anchors) :], anchors)}
    return {position: min(anchors, key=lambda anchor: (abs(anchor - position), anchor < position)) for position in positions}


def _looks_like_continuation_page(left: PDFTableCandidate, right: PDFTableCandidate) -> bool:
    if not left.rows or not right.rows:
        return False
    left_width = max((len(row) for row in left.rows), default=0)
    right_width = max((len(row) for row in right.rows), default=0)
    if left_width == 0 or abs(left_width - right_width) > 1:
        return False

    first_row = [compact_text(value) for value in right.rows[0]]
    non_blank_positions = [index for index, value in enumerate(first_row) if value]
    if not non_blank_positions:
        return False
    if non_blank_positions == [0] and len(first_row[0]) >= 12:
        return True
    if _looks_like_sparse_continuation_row(first_row):
        return True
    if any(_looks_like_item_row(row) for row in right.rows[: min(3, len(right.rows))]):
        return True

    if len(right.rows) < 2:
        return False
    data_like_rows = 0
    for row in right.rows[1:4]:
        cleaned = [compact_text(value) for value in row]
        filled = sum(1 for value in cleaned if value)
        if filled >= max(3, right_width // 3):
            data_like_rows += 1
    return data_like_rows >= 1 and any(
        compact_text(value) and len(compact_text(value)) >= 8 for value in first_row
    )


def _rows_to_append_when_merging(left: PDFTableCandidate, right: PDFTableCandidate) -> list[list[str]]:
    if not right.rows:
        return []
    if _has_repeated_header(left, right):
        return right.rows[1:]
    return right.rows


def _has_repeated_header(left: PDFTableCandidate, right: PDFTableCandidate) -> bool:
    if not left.rows or not right.rows:
        return False
    left_header = [normalize_text(value) for value in left.rows[0] if compact_text(value)]
    right_header = [normalize_text(value) for value in right.rows[0] if compact_text(value)]
    if not left_header or not right_header:
        return False
    overlap = len(set(left_header) & set(right_header))
    return overlap >= max(2, min(len(left_header), len(right_header)) // 2)


def _looks_like_sparse_continuation_row(row: list[str]) -> bool:
    cleaned = [compact_text(value) for value in row]
    meaningful = [(index, value) for index, value in enumerate(cleaned) if value]
    if not meaningful:
        return False
    if _looks_like_item_row(row):
        return False
    if len(meaningful) > 3:
        return False
    text_candidates = [value for _, value in meaningful if len(value) >= 18]
    late_columns = [index for index, _ in meaningful if index >= 3]
    return bool(text_candidates) and bool(late_columns)


def _looks_like_item_row(row: list[str]) -> bool:
    cleaned = [compact_text(value) for value in row]
    if len(cleaned) < 2:
        return False
    item_cell = cleaned[1] if len(cleaned) > 1 else cleaned[0]
    if not _looks_like_numeric_item_value(item_cell):
        return False
    detail_cells = [value for value in cleaned[3:5] if value]
    return bool(detail_cells)


def _looks_like_numeric_item_value(value: str) -> bool:
    normalized = compact_text(value)
    return normalized.isdigit()
