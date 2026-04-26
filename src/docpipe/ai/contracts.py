from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True, slots=True)
class AIResolutionRequest:
    task: str
    entity_type: str
    sheet_name: str
    header_values: list[str]
    unresolved_fields: list[str]
    existing_matches: dict[str, int] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class AIFieldSuggestion:
    field_name: str
    column_index: int
    confidence: float
    rationale: str = ""


@dataclass(frozen=True, slots=True)
class AIResolutionResponse:
    provider_name: str
    suggestions: tuple[AIFieldSuggestion, ...] = ()
    notes: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class AIExtractionRequest:
    document_type: str
    file_name: str
    policy: str
    target_fields: tuple[str, ...]
    system_hints: dict[str, Any] = field(default_factory=dict)
    source_context: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class AIExtractedItem:
    descripcion: str
    numero_item: str | None = None
    numero_lote: str | None = None
    ficha_tecnica: str | None = None
    unidad: str | None = None
    cantidad: Any = None
    precio_unitario: Any = None
    precio_referencia: Any = None
    valor_total: Any = None
    tipo_valor_unitario: str | None = None
    source_ref: str | None = None
    confidence: float = 0.0
    notes: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class AIExtractionResponse:
    provider_name: str
    items: tuple[AIExtractedItem, ...] = ()
    notes: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class AINormalizationCase:
    case_id: str
    file_name: str
    document_type: str
    sheet_name: str | None = None
    source_row: Any = None
    raw_data: dict[str, Any] = field(default_factory=dict)
    headers: dict[str, Any] = field(default_factory=dict)
    extraction_clues: dict[str, Any] = field(default_factory=dict)
    deterministic_row: dict[str, Any] = field(default_factory=dict)
    ambiguity_reasons: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class AINormalizationRequest:
    mode: str
    cases: tuple[AINormalizationCase, ...]
    system_hints: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class AINormalizationDecision:
    case_id: str
    confidence: float = 0.0
    precio_referencia_role: str | None = None
    valor_total_role: str | None = None
    tipo_valor_unitario: str | None = None
    quantity_status: str | None = None
    notes: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class AINormalizationResponse:
    provider_name: str
    decisions: tuple[AINormalizationDecision, ...] = ()
    notes: tuple[str, ...] = ()


class AIProvider(Protocol):
    provider_name: str

    def resolve(self, request: AIResolutionRequest) -> AIResolutionResponse:
        ...

    def extract_items(self, request: AIExtractionRequest) -> AIExtractionResponse:
        ...

    def normalize_rows(self, request: AINormalizationRequest) -> AINormalizationResponse:
        ...


class NullAIProvider:
    provider_name = "disabled"

    def resolve(self, request: AIResolutionRequest) -> AIResolutionResponse:
        return AIResolutionResponse(provider_name=self.provider_name)

    def extract_items(self, request: AIExtractionRequest) -> AIExtractionResponse:
        return AIExtractionResponse(provider_name=self.provider_name)

    def normalize_rows(self, request: AINormalizationRequest) -> AINormalizationResponse:
        return AINormalizationResponse(provider_name=self.provider_name)
