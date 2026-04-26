from __future__ import annotations

from pathlib import Path

import pdfplumber

from docpipe.core.utils import compact_text, normalize_text
from docpipe.pdf.models import PDFTableCandidate


TABLE_SETTINGS = {
    "vertical_strategy": "lines",
    "horizontal_strategy": "lines",
    "snap_tolerance": 3,
    "intersection_tolerance": 3,
}


def extract_table_candidates(file_path: Path, *, target_pages: set[int] | None = None) -> list[PDFTableCandidate]:
    candidates: list[PDFTableCandidate] = []
    with pdfplumber.open(file_path) as pdf:
        for page_number, page in enumerate(pdf.pages, start=1):
            if target_pages and page_number not in target_pages:
                continue
            for table_index, table in enumerate(page.find_tables(table_settings=TABLE_SETTINGS), start=1):
                rows = [_normalize_row(row) for row in table.extract()]
                rows = [row for row in rows if any(compact_text(cell) for cell in row)]
                if _looks_like_document_header_table(rows):
                    continue
                if len(rows) < 2 and not _looks_like_single_row_candidate(rows):
                    continue
                candidates.append(
                    PDFTableCandidate(
                        table_id=f"p{page_number}_t{table_index}",
                        page_start=page_number,
                        page_end=page_number,
                        rows=rows,
                        bbox=tuple(float(value) for value in table.bbox),
                        source_pages=[page_number],
                    )
                )
    return candidates


def _normalize_row(row: list[str | None]) -> list[str]:
    normalized = [compact_text(value or "") for value in row]
    while normalized and compact_text(normalized[-1]) == "":
        normalized.pop()
    return normalized


def _looks_like_document_header_table(rows: list[list[str]]) -> bool:
    if len(rows) > 4:
        return False
    flattened = normalize_text(" ".join(compact_text(cell) for row in rows for cell in row if compact_text(cell)))
    header_tokens = ("fuerza aeroespacial", "codigo", "version", "vigencia")
    return all(token in flattened for token in header_tokens)


def _looks_like_single_row_candidate(rows: list[list[str]]) -> bool:
    if len(rows) != 1:
        return False
    row = rows[0]
    cleaned = [compact_text(value) for value in row]
    non_empty = [(index, value) for index, value in enumerate(cleaned) if value]
    if len(non_empty) < 2:
        return False
    if len(row) < 5:
        return False
    long_text = any(len(value) >= 18 for _, value in non_empty)
    trailing_data = any(index >= 3 for index, _ in non_empty)
    return long_text and trailing_data
