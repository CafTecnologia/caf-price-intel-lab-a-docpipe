from __future__ import annotations

from docpipe.pdf.models import PDFTableCandidate


def rank_table_candidate(
    candidate: PDFTableCandidate,
    *,
    classification: str,
    matched_fields: list[str],
    row_count: int,
) -> float:
    score = 0.0
    if classification == "usable_full":
        score += 0.6
    elif classification == "usable_partial":
        score += 0.35
    score += min(len(set(matched_fields)) * 0.06, 0.24)
    score += min(max(row_count - 1, 0) * 0.01, 0.1)
    if candidate.section_title:
        score += 0.08
    if candidate.page_end > candidate.page_start:
        score += 0.04
    if any("total" in warning.lower() for warning in candidate.warnings):
        score -= 0.08
    return round(score, 4)
