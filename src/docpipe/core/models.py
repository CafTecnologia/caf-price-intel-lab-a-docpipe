from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .usability import UsabilityAssessment
from .utils import column_index_to_letter, safe_json_value


@dataclass(slots=True)
class CellData:
    row: int
    column_index: int
    value: Any
    hidden: bool = False

    @property
    def column_letter(self) -> str:
        return column_index_to_letter(self.column_index)

    @property
    def coordinate(self) -> str:
        return f"{self.column_letter}{self.row}"


@dataclass(slots=True)
class SheetData:
    name: str
    index: int
    rows: list[list[CellData]]
    merged_ranges: list[str] = field(default_factory=list)


@dataclass(slots=True)
class WorkbookData:
    file_name: str
    file_path: str
    extension: str
    size_bytes: int
    sheets: list[SheetData]


@dataclass(slots=True)
class ColumnBinding:
    field_name: str
    column_index: int
    header_text: str
    confidence: float
    matched_alias: str

    @property
    def column_letter(self) -> str:
        return column_index_to_letter(self.column_index)


@dataclass(slots=True)
class DetectedRegion:
    sheet_name: str
    sheet_index: int
    entity_type: str
    start_row: int
    end_row: int
    start_col: int
    end_col: int
    header_row: int
    confidence: float
    columns: list[ColumnBinding]
    usability: UsabilityAssessment
    warnings: list[str] = field(default_factory=list)
    ai_provider: str | None = None
    ai_mode: str | None = None
    ai_notes: list[str] = field(default_factory=list)
    ai_decisions: list[dict[str, Any]] = field(default_factory=list)

    @property
    def range(self) -> str:
        start = f"{column_index_to_letter(self.start_col)}{self.start_row}"
        end = f"{column_index_to_letter(self.end_col)}{self.end_row}"
        return f"{start}:{end}"


@dataclass(slots=True)
class ValidationMessage:
    level: str
    code: str
    message: str
    field_name: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload = {"code": self.code, "message": self.message}
        if self.field_name:
            payload["field"] = self.field_name
        return payload


@dataclass(slots=True)
class ValidationOutcome:
    errors: list[ValidationMessage] = field(default_factory=list)
    warnings: list[ValidationMessage] = field(default_factory=list)

    @property
    def status(self) -> str:
        return "invalid" if self.errors else "valid"

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "errors": [item.to_dict() for item in self.errors],
            "warnings": [item.to_dict() for item in self.warnings],
        }


@dataclass(slots=True)
class SourceTrace:
    sheet_name: str
    sheet_index: int
    header_row: int
    row: int
    columns: dict[str, str]
    headers: dict[str, str]
    cells: list[str]
    range: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ResolutionMetadata:
    mode: str = "deterministic"
    confidence: float = 1.0
    provider: str | None = None
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        payload = {"mode": self.mode, "confidence": round(self.confidence, 4)}
        if self.provider:
            payload["provider"] = self.provider
        if self.notes:
            payload["notes"] = self.notes
        return payload


@dataclass(slots=True)
class ExtractedEntity:
    entity_type: str
    entity_index: int
    source: SourceTrace
    raw_data: dict[str, Any]
    applied_rules: list[str]
    validation: ValidationOutcome
    resolution_metadata: ResolutionMetadata
    usability: UsabilityAssessment


@dataclass(slots=True)
class StructuredRow:
    row_index: int
    row_role: str
    source: SourceTrace
    raw_data: dict[str, Any]
    notes: list[str] = field(default_factory=list)
    linked_entity_index: int | None = None


@dataclass(slots=True)
class SheetSummary:
    sheet_name: str
    sheet_index: int
    status: str
    detected_regions: list[dict[str, Any]] = field(default_factory=list)
    candidate_regions: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass(slots=True)
class ProcessingEvent:
    stage: str
    level: str
    message: str
    context: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "stage": self.stage,
            "level": self.level,
            "message": self.message,
            "context": {key: safe_json_value(value) for key, value in self.context.items()},
        }


@dataclass(slots=True)
class PipelineArtifacts:
    workbook: WorkbookData
    sheet_summaries: list[SheetSummary]
    extracted_entities: list[ExtractedEntity]
    structured_rows: list[StructuredRow]
    global_warnings: list[str]
    processing_log: list[ProcessingEvent]
