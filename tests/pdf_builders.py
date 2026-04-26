from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


@dataclass(slots=True)
class PDFTableSpec:
    rows: list[list[str]]
    heading: str | None = None
    repeat_header: bool = True
    space_after: int = 18


def build_pdf_with_tables(path: Path, pages: list[list[PDFTableSpec]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    story = []

    for page_index, page_specs in enumerate(pages):
        for table_spec in page_specs:
            if table_spec.heading:
                story.append(Paragraph(table_spec.heading, styles["Heading2"]))
                story.append(Spacer(1, 12))
            table = Table(table_spec.rows, repeatRows=1 if table_spec.repeat_header else 0)
            table.setStyle(
                TableStyle(
                    [
                        ("GRID", (0, 0), (-1, -1), 1, colors.black),
                        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ]
                )
            )
            story.append(table)
            story.append(Spacer(1, table_spec.space_after))
        if page_index < len(pages) - 1:
            story.append(PageBreak())

    SimpleDocTemplate(str(path), pagesize=letter).build(story)
    return path
