from __future__ import annotations

from dataclasses import dataclass

from docpipe.ai.service import InferenceService
from docpipe.core.config import EntityConfig
from docpipe.core.models import CellData, ColumnBinding
from docpipe.core.utils import normalize_text

HEADER_STOPWORDS = {
    "a",
    "al",
    "con",
    "de",
    "del",
    "el",
    "en",
    "la",
    "las",
    "los",
    "para",
    "por",
    "sin",
    "un",
    "una",
    "y",
}


@dataclass(slots=True)
class HeaderMappingResult:
    bindings: dict[str, ColumnBinding]
    average_confidence: float
    matched_fields: int
    warnings: list[str]
    ai_provider: str | None = None
    ai_mode: str | None = None
    ai_notes: list[str] | None = None
    ai_decisions: list[dict[str, object]] | None = None


def map_headers(
    row_cells: list[CellData],
    entity_config: EntityConfig,
    sheet_name: str,
    inference_service: InferenceService | None = None,
    header_context_rows: list[list[str]] | None = None,
) -> HeaderMappingResult:
    bindings: dict[str, ColumnBinding] = {}
    candidates_by_field: dict[str, list[ColumnBinding]] = {}
    used_columns: set[int] = set()
    for field_name, field in entity_config.fields.items():
        best_binding: ColumnBinding | None = None
        field_candidates: list[ColumnBinding] = []
        for cell in row_cells:
            if cell.hidden:
                continue
            confidence, matched_alias = _score_header(cell.value, field.aliases)
            if confidence <= 0:
                continue
            candidate = ColumnBinding(
                field_name=field_name,
                column_index=cell.column_index,
                header_text=str(cell.value or ""),
                confidence=confidence,
                matched_alias=matched_alias,
            )
            field_candidates.append(candidate)
            if cell.column_index in used_columns:
                continue
            if (
                best_binding is None
                or candidate.confidence > best_binding.confidence
                or (
                    candidate.confidence == best_binding.confidence
                    and _candidate_specificity(candidate) > _candidate_specificity(best_binding)
                )
            ):
                best_binding = candidate
        if field_candidates:
            candidates_by_field[field_name] = sorted(
                field_candidates,
                key=lambda item: (-item.confidence, -_candidate_specificity(item)[0], -_candidate_specificity(item)[1], item.column_index),
            )
        if best_binding is not None:
            bindings[field_name] = best_binding
            used_columns.add(best_binding.column_index)

    ai_provider: str | None = None
    ai_mode: str | None = None
    ai_notes: list[str] = []
    ai_decisions: list[dict[str, object]] = []
    confidence_threshold = (
        inference_service.confidence_threshold
        if inference_service is not None
        else 0.7
    )
    warning_codes = _collect_warning_codes(entity_config, bindings, candidates_by_field, confidence_threshold)

    if inference_service:
        ambiguous_candidates = _select_ambiguous_candidates(entity_config, candidates_by_field)
        if ambiguous_candidates:
            invocation_mode = "manual" if inference_service.manual_enabled else "auto"
            ambiguity_response = inference_service.resolve_ambiguous_headers(
                entity_config=entity_config,
                sheet_name=sheet_name,
                header_values=[str(cell.value or "") for cell in row_cells],
                header_context_rows=header_context_rows,
                existing_bindings=bindings,
                candidate_bindings=ambiguous_candidates,
                warning_codes=warning_codes,
                invocation_mode=invocation_mode,
            )
            if ambiguity_response is not None:
                ai_provider = ambiguity_response.provider_name
                ai_mode = invocation_mode
                ai_notes.extend(list(ambiguity_response.notes))
                for suggestion in ambiguity_response.suggestions:
                    matching_cell = next(
                        (cell for cell in row_cells if cell.column_index == suggestion.column_index),
                        None,
                    )
                    if matching_cell is None:
                        continue
                    ai_decisions.append(
                        {
                            "task": "resolve_header_ambiguity",
                            "field_name": suggestion.field_name,
                            "column_index": suggestion.column_index,
                            "column_letter": matching_cell.column_letter,
                            "header_text": str(matching_cell.value or ""),
                            "confidence": round(suggestion.confidence, 4),
                            "rationale": suggestion.rationale,
                        }
                    )
                    bindings[suggestion.field_name] = ColumnBinding(
                        field_name=suggestion.field_name,
                        column_index=suggestion.column_index,
                        header_text=str(matching_cell.value or ""),
                        confidence=suggestion.confidence,
                        matched_alias="ai_soft_ambiguity",
                    )

        warning_codes = _collect_warning_codes(entity_config, bindings, candidates_by_field, confidence_threshold)
        if warning_codes & {"missing_required_fields", "missing_economic_fields", "low_header_confidence"}:
            invocation_mode = "manual" if inference_service.manual_enabled else "auto"
            response = inference_service.resolve_missing_headers(
                entity_config=entity_config,
                sheet_name=sheet_name,
                header_values=[str(cell.value or "") for cell in row_cells],
                header_context_rows=header_context_rows,
                existing_bindings=bindings,
                warning_codes=warning_codes,
                invocation_mode=invocation_mode,
            )
            if response is not None:
                ai_provider = response.provider_name
                ai_mode = invocation_mode
                ai_notes.extend(list(response.notes))
                for suggestion in response.suggestions:
                    if suggestion.field_name in bindings:
                        continue
                    matching_cell = next(
                        (cell for cell in row_cells if cell.column_index == suggestion.column_index),
                        None,
                    )
                    if matching_cell is None:
                        continue
                    ai_decisions.append(
                        {
                            "task": "resolve_headers",
                            "field_name": suggestion.field_name,
                            "column_index": suggestion.column_index,
                            "column_letter": matching_cell.column_letter,
                            "header_text": str(matching_cell.value or ""),
                            "confidence": round(suggestion.confidence, 4),
                            "rationale": suggestion.rationale,
                        }
                    )
                    bindings[suggestion.field_name] = ColumnBinding(
                        field_name=suggestion.field_name,
                        column_index=suggestion.column_index,
                        header_text=str(matching_cell.value or ""),
                        confidence=suggestion.confidence,
                        matched_alias="ai_suggestion",
                    )

    average_confidence = sum(binding.confidence for binding in bindings.values()) / len(bindings) if bindings else 0.0
    warning_codes = _collect_warning_codes(entity_config, bindings, candidates_by_field, confidence_threshold)
    warnings = _build_warning_messages(
        entity_config=entity_config,
        bindings=bindings,
        warning_codes=warning_codes,
        average_confidence=average_confidence,
        ai_provider=ai_provider,
        inference_service=inference_service,
    )
    return HeaderMappingResult(
        bindings=bindings,
        average_confidence=average_confidence,
        matched_fields=len(bindings),
        warnings=warnings,
        ai_provider=ai_provider,
        ai_mode=ai_mode,
        ai_notes=ai_notes,
        ai_decisions=ai_decisions,
    )


def _score_header(raw_value: object, aliases: tuple[str, ...]) -> tuple[float, str]:
    normalized_value = normalize_text(raw_value)
    if not normalized_value:
        return 0.0, ""
    collapsed_value = normalized_value.replace(" ", "")
    best_score = 0.0
    best_alias = ""
    value_tokens = _content_tokens(normalized_value)
    for alias in aliases:
        normalized_alias = normalize_text(alias)
        collapsed_alias = normalized_alias.replace(" ", "")
        alias_tokens = _content_tokens(normalized_alias)
        if normalized_value == normalized_alias:
            return 1.0, alias
        if collapsed_value == collapsed_alias and collapsed_value:
            score = 0.98
        elif _endswith_phrase(normalized_value, normalized_alias):
            score = 0.99 if len(alias_tokens) >= 2 else 0.96
        elif not alias_tokens or not value_tokens:
            score = 0.0
        elif alias_tokens.issubset(value_tokens):
            if _contains_full_phrase(normalized_value, normalized_alias):
                starts_with_alias = _starts_with_phrase(normalized_value, normalized_alias)
                has_extra_context = len(value_tokens) >= len(alias_tokens) + 2
                if len(alias_tokens) == 1 and has_extra_context and not _endswith_phrase(normalized_value, normalized_alias):
                    score = 0.72 if _phrase_position_ratio(normalized_value, normalized_alias) >= 0.68 else 0.0
                elif starts_with_alias and has_extra_context:
                    score = 0.0 if len(alias_tokens) <= 2 else 0.62
                else:
                    score = 0.96 if len(alias_tokens) >= 2 else 0.88
            else:
                score = 0.7 if len(alias_tokens) >= 2 else 0.0
        elif value_tokens.issubset(alias_tokens):
            score = 0.88 if len(value_tokens) >= 2 else 0.82
        elif _contains_full_phrase(normalized_value, normalized_alias):
            score = 0.82 if len(alias_tokens) >= 2 else 0.72
        elif collapsed_alias and (collapsed_alias in collapsed_value or collapsed_value in collapsed_alias):
            score = 0.74 if len(alias_tokens) >= 2 else 0.0
        else:
            overlap_tokens = value_tokens & alias_tokens
            overlap = len(overlap_tokens)
            if overlap == 0:
                score = 0.0
            else:
                alias_coverage = overlap / len(alias_tokens)
                value_precision = overlap / len(value_tokens)
                score = (alias_coverage * 0.7) + (value_precision * 0.3)
                if overlap == 1:
                    score = min(score, 0.58)
        if score > best_score:
            best_score = score
            best_alias = alias
    return best_score if best_score >= 0.65 else 0.0, best_alias


def _candidate_specificity(candidate: ColumnBinding) -> tuple[int, int, int]:
    matched_alias = normalize_text(candidate.matched_alias or "")
    return (
        len(_content_tokens(matched_alias)),
        len(matched_alias.replace(" ", "")),
        -candidate.column_index,
    )


def _content_tokens(text: str) -> set[str]:
    return {
        token
        for token in text.split()
        if len(token) > 1 and token not in HEADER_STOPWORDS
    }


def _contains_full_phrase(value: str, alias: str) -> bool:
    if not value or not alias:
        return False
    padded_value = f" {value} "
    padded_alias = f" {alias} "
    return padded_alias in padded_value


def _endswith_phrase(value: str, alias: str) -> bool:
    if not value or not alias:
        return False
    return value == alias or value.endswith(f" {alias}")


def _starts_with_phrase(value: str, alias: str) -> bool:
    if not value or not alias:
        return False
    return value == alias or value.startswith(f"{alias} ")


def _phrase_position_ratio(value: str, alias: str) -> float:
    if not value or not alias:
        return -1.0
    index = value.find(alias)
    if index < 0:
        return -1.0
    denominator = max(1, len(value) - len(alias))
    return index / denominator


def _select_ambiguous_candidates(
    entity_config: EntityConfig,
    candidates_by_field: dict[str, list[ColumnBinding]],
) -> dict[str, list[ColumnBinding]]:
    ambiguous_candidates: dict[str, list[ColumnBinding]] = {}
    for field_name, candidates in candidates_by_field.items():
        field = entity_config.fields[field_name]
        if field.role not in {"economic", "quantity"}:
            continue
        strong = [candidate for candidate in candidates if candidate.confidence >= 0.8]
        if len(strong) < 2:
            continue
        best_confidence = strong[0].confidence
        shortlisted = [
            candidate
            for candidate in strong
            if candidate.confidence >= best_confidence - 0.16
        ][:4]
        if len(shortlisted) >= 2:
            ambiguous_candidates[field_name] = shortlisted
    return ambiguous_candidates


def _collect_warning_codes(
    entity_config: EntityConfig,
    bindings: dict[str, ColumnBinding],
    candidates_by_field: dict[str, list[ColumnBinding]],
    confidence_threshold: float,
) -> set[str]:
    warning_codes: set[str] = set()
    missing_required = [
        field_name for field_name, field in entity_config.fields.items()
        if field.required and field_name not in bindings
    ]
    if missing_required:
        warning_codes.add("missing_required_fields")

    economic_bound = any(
        field.role == "economic" and field_name in bindings
        for field_name, field in entity_config.fields.items()
    )
    if not economic_bound:
        warning_codes.add("missing_economic_fields")

    ambiguous_candidates = _select_ambiguous_candidates(entity_config, candidates_by_field)
    if ambiguous_candidates:
        warning_codes.add("ambiguous_candidates")

    average_confidence = sum(binding.confidence for binding in bindings.values()) / len(bindings) if bindings else 0.0
    if bindings and average_confidence < confidence_threshold:
        warning_codes.add("low_header_confidence")
    return warning_codes


def _build_warning_messages(
    *,
    entity_config: EntityConfig,
    bindings: dict[str, ColumnBinding],
    warning_codes: set[str],
    average_confidence: float,
    ai_provider: str | None,
    inference_service: InferenceService | None,
) -> list[str]:
    warnings: list[str] = []
    if "missing_required_fields" in warning_codes:
        missing_required = [
            field_name for field_name, field in entity_config.fields.items()
            if field.required and field_name not in bindings
        ]
        warnings.append(f"Missing required fields: {', '.join(missing_required)}")
    if "missing_economic_fields" in warning_codes:
        warnings.append("No economic column was deterministically identified")
    if "ambiguous_candidates" in warning_codes:
        if ai_provider:
            warnings.append("Header ambiguity was resolved with controlled AI assistance")
        else:
            warnings.append("Relevant column ambiguity detected for quantity/economic fields")
    if "low_header_confidence" in warning_codes:
        warnings.append(f"Low header confidence detected ({round(average_confidence, 4)})")
    if ai_provider and inference_service:
        if inference_service.manual_enabled:
            warnings.append(f"AI-assisted decision executed via {ai_provider}")
        elif inference_service.auto_enabled:
            warnings.append(f"AI auto-assisted decision executed via {ai_provider}")
    return warnings
