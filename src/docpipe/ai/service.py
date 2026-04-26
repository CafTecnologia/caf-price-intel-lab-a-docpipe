from __future__ import annotations

import json

from docpipe.ai.contracts import AIProvider, AIResolutionRequest, AIResolutionResponse, NullAIProvider
from docpipe.core.config import AIAssistConfig, EntityConfig
from docpipe.core.models import ColumnBinding


class InferenceService:
    def __init__(self, config: AIAssistConfig, provider: AIProvider | None = None) -> None:
        self._config = config
        self._provider = provider or NullAIProvider()
        self._request_cache: dict[str, AIResolutionResponse | None] = {}
        self._provider_failed = False

    @property
    def manual_enabled(self) -> bool:
        return self._config.enabled and self._config.enable_header_resolution

    @property
    def auto_enabled(self) -> bool:
        return self._config.enabled and self._config.enable_auto_reliability_assist

    @property
    def provider_available(self) -> bool:
        return self._config.enabled and not self._provider_failed

    @property
    def confidence_threshold(self) -> float:
        return self._config.minimum_confidence_for_manual_review

    def should_auto_resolve(self, warning_codes: set[str]) -> bool:
        if not self.auto_enabled or not warning_codes:
            return False
        allowed_codes = set(self._config.auto_reliability_warning_codes)
        return bool(warning_codes & allowed_codes)

    def resolve_missing_headers(
        self,
        entity_config: EntityConfig,
        sheet_name: str,
        header_values: list[str],
        header_context_rows: list[list[str]] | None,
        existing_bindings: dict[str, ColumnBinding],
        warning_codes: set[str] | None = None,
        invocation_mode: str = "manual",
    ) -> AIResolutionResponse | None:
        if not self._should_attempt(invocation_mode, warning_codes):
            return None
        unresolved_required = [
            field_name
            for field_name, field in entity_config.fields.items()
            if field.required and field_name not in existing_bindings
        ]
        unresolved_economic = [
            field_name
            for field_name, field in entity_config.fields.items()
            if field.role == "economic" and field_name not in existing_bindings
        ]
        unresolved = list(dict.fromkeys(unresolved_required + unresolved_economic))
        if not unresolved:
            return None
        request = AIResolutionRequest(
            task="resolve_headers",
            entity_type=entity_config.entity_type,
            sheet_name=sheet_name,
            header_values=header_values,
            unresolved_fields=unresolved,
            existing_matches={name: binding.column_index for name, binding in existing_bindings.items()},
            metadata={
                "minimum_confidence_for_manual_review": self._config.minimum_confidence_for_manual_review,
                "header_context_rows": header_context_rows or [],
                "warning_codes": sorted(warning_codes or []),
                "invocation_mode": invocation_mode,
                "policy": "Choose only among existing columns. Never invent values or fields.",
                "semantic_guidance": (
                    "Field names and sample clues are references, not hard keyword locks. "
                    "You may choose semantically similar or commercially equivalent headers when they clearly serve the same spreadsheet role."
                ),
            },
        )
        return self._safe_resolve(request)

    def resolve_ambiguous_headers(
        self,
        *,
        entity_config: EntityConfig,
        sheet_name: str,
        header_values: list[str],
        header_context_rows: list[list[str]] | None,
        existing_bindings: dict[str, ColumnBinding],
        candidate_bindings: dict[str, list[ColumnBinding]],
        warning_codes: set[str] | None = None,
        invocation_mode: str = "manual",
    ) -> AIResolutionResponse | None:
        if not self._should_attempt(invocation_mode, warning_codes):
            return None
        ambiguous_fields = [
            field_name
            for field_name, candidates in candidate_bindings.items()
            if len(candidates) >= 2
        ]
        if not ambiguous_fields:
            return None
        request = AIResolutionRequest(
            task="resolve_header_ambiguity",
            entity_type=entity_config.entity_type,
            sheet_name=sheet_name,
            header_values=header_values,
            unresolved_fields=ambiguous_fields,
            existing_matches={name: binding.column_index for name, binding in existing_bindings.items()},
            metadata={
                "minimum_confidence_for_manual_review": self._config.minimum_confidence_for_manual_review,
                "header_context_rows": header_context_rows or [],
                "candidate_bindings": {
                    field_name: [
                        {
                            "column_index": candidate.column_index,
                            "column_letter": candidate.column_letter,
                            "header_text": candidate.header_text,
                            "confidence": round(candidate.confidence, 4),
                            "matched_alias": candidate.matched_alias,
                        }
                        for candidate in candidates
                    ]
                    for field_name, candidates in candidate_bindings.items()
                    if len(candidates) >= 2
                },
                "warning_codes": sorted(warning_codes or []),
                "invocation_mode": invocation_mode,
                "policy": "Choose only among candidate columns supplied by the system. Never infer spreadsheet values.",
                "semantic_guidance": (
                    "Use semantic similarity and business meaning, not just literal token overlap. "
                    "Prefer the candidate that best matches the field's commercial role in the table."
                ),
            },
        )
        return self._safe_resolve(request)

    def _should_attempt(self, invocation_mode: str, warning_codes: set[str] | None) -> bool:
        if not self.provider_available:
            return False
        normalized_mode = invocation_mode.lower()
        if normalized_mode == "manual":
            return self.manual_enabled
        if normalized_mode == "auto":
            return self.should_auto_resolve(warning_codes or set())
        return False

    def _safe_resolve(self, request: AIResolutionRequest) -> AIResolutionResponse | None:
        cache_key = json.dumps(
            {
                "task": request.task,
                "entity_type": request.entity_type,
                "sheet_name": request.sheet_name,
                "header_values": request.header_values,
                "unresolved_fields": request.unresolved_fields,
                "existing_matches": request.existing_matches,
                "metadata": request.metadata,
            },
            sort_keys=True,
            ensure_ascii=False,
        )
        if cache_key in self._request_cache:
            return self._request_cache[cache_key]
        try:
            response = self._provider.resolve(request)
            self._request_cache[cache_key] = response
            return response
        except Exception:
            self._provider_failed = True
            self._request_cache[cache_key] = None
            return None
