from __future__ import annotations

from docpipe.core.utils import compact_text, normalize_text
from docpipe.pdf.models import PDFDocumentData, PDFSectionCandidate, PDFTableCandidate


SECTION_KEYWORDS = (
    "estudio de mercado",
    "analisis de precios",
    "análisis de precios",
    "presupuesto oficial",
    "precio de referencia",
    "precio techo",
    "cotizacion",
    "cotización",
    "anexo tecnico",
    "anexo técnico",
    "especificaciones tecnicas",
    "especificaciones técnicas",
    "cuadro de cantidades",
    "relacion de bienes",
    "relación de bienes",
    "valor estimado",
    "analisis del sector",
    "análisis del sector",
    "necesidad a contratar",
)


def detect_sections(document: PDFDocumentData) -> list[PDFSectionCandidate]:
    sections: list[PDFSectionCandidate] = []
    for page in document.pages:
        for block in page.blocks:
            text = compact_text(block.text)
            if len(text) < 6:
                continue
            normalized = normalize_text(text)
            matched = [keyword for keyword in SECTION_KEYWORDS if keyword in normalized]
            score = 0.0
            if matched:
                score += 0.65
            if _looks_like_heading(text):
                score += 0.2
            if len(text) <= 120:
                score += 0.1
            if score < 0.45:
                continue
            sections.append(
                PDFSectionCandidate(
                    section_id=f"s_{page.page_number}_{len(sections) + 1}",
                    page_number=page.page_number,
                    title=text,
                    bbox=block.bbox,
                    matched_keywords=matched,
                    score=round(score, 4),
                )
            )
    return sections


def assign_sections_to_tables(
    tables: list[PDFTableCandidate],
    sections: list[PDFSectionCandidate],
) -> list[PDFTableCandidate]:
    latest_by_page: dict[int, list[PDFSectionCandidate]] = {}
    for section in sections:
        latest_by_page.setdefault(section.page_number, []).append(section)

    for table in tables:
        if table.bbox is None:
            continue
        table_top = table.bbox[1]
        candidates = [
            section
            for section in latest_by_page.get(table.page_start, [])
            if section.bbox[1] <= table_top + 2
        ]
        if not candidates and table.page_start > 1:
            candidates = latest_by_page.get(table.page_start - 1, [])
        if not candidates:
            continue
        chosen = sorted(candidates, key=lambda item: (item.page_number, item.bbox[1], item.score))[-1]
        table.section_title = chosen.title
        table.section_id = chosen.section_id
    return tables


def _looks_like_heading(text: str) -> bool:
    stripped = compact_text(text)
    uppercase_ratio = 0.0
    alpha_chars = [char for char in stripped if char.isalpha()]
    if alpha_chars:
        uppercase_ratio = sum(1 for char in alpha_chars if char.isupper()) / len(alpha_chars)
    return uppercase_ratio >= 0.55 or stripped.endswith(":")
