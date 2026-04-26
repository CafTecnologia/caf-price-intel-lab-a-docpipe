from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


BBox = tuple[float, float, float, float]


@dataclass(slots=True)
class PDFBlock:
    page_number: int
    block_id: str
    text: str
    bbox: BBox
    block_type: str = "text"


@dataclass(slots=True)
class PDFSectionCandidate:
    section_id: str
    page_number: int
    title: str
    bbox: BBox
    matched_keywords: list[str] = field(default_factory=list)
    score: float = 0.0


@dataclass(slots=True)
class PDFPageData:
    page_number: int
    width: float
    height: float
    text: str
    blocks: list[PDFBlock] = field(default_factory=list)
    words: list[dict[str, Any]] = field(default_factory=list)


@dataclass(slots=True)
class PDFTableCandidate:
    table_id: str
    page_start: int
    page_end: int
    rows: list[list[str]]
    bbox: BBox | None = None
    section_title: str | None = None
    section_id: str | None = None
    score: float = 0.0
    selected: bool = False
    warnings: list[str] = field(default_factory=list)
    rejection_reasons: list[str] = field(default_factory=list)
    header_row_index: int | None = None
    matched_fields: list[str] = field(default_factory=list)
    source_pages: list[int] = field(default_factory=list)


@dataclass(slots=True)
class PDFDocumentData:
    file_name: str
    file_path: str
    extension: str
    size_bytes: int
    page_count: int
    metadata: dict[str, Any]
    pages: list[PDFPageData]
