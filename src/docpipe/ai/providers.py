from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from typing import Any
from urllib import error, parse, request

from docpipe.ai.contracts import (
    AIExtractedItem,
    AIExtractionRequest,
    AIExtractionResponse,
    AIFieldSuggestion,
    AINormalizationDecision,
    AINormalizationRequest,
    AINormalizationResponse,
    AIProvider,
    AIResolutionRequest,
    AIResolutionResponse,
)


@dataclass(frozen=True, slots=True)
class DeepSeekSettings:
    api_key: str
    model: str = "deepseek-chat"
    base_url: str = "https://api.deepseek.com"
    timeout_seconds: int = 8


@dataclass(frozen=True, slots=True)
class GeminiSettings:
    api_key: str
    model: str = "gemini-3-flash-preview"
    base_url: str = "https://generativelanguage.googleapis.com"
    timeout_seconds: int = 12


@dataclass(frozen=True, slots=True)
class OpenAISettings:
    api_key: str
    model: str = "gpt-4o-mini"
    base_url: str = "https://api.openai.com/v1"
    timeout_seconds: int = 12


@dataclass(frozen=True, slots=True)
class ClaudeSettings:
    api_key: str
    model: str = "claude-sonnet-4-20250514"
    base_url: str = "https://api.anthropic.com/v1"
    timeout_seconds: int = 18


class DeepSeekAIProvider(AIProvider):
    provider_name = "deepseek"

    def __init__(self, settings: DeepSeekSettings) -> None:
        self._settings = settings

    def resolve(self, request_payload: AIResolutionRequest) -> AIResolutionResponse:
        prompt = self._build_prompt(request_payload)
        body = {
            "model": self._settings.model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are a controlled spreadsheet decision assistant. "
                        "Never invent spreadsheet values, never calculate business values, "
                        "never create columns, and never rewrite the document. "
                        "You may only choose among columns already detected by the system or abstain. "
                        "Return only valid JSON with keys suggestions and notes."
                    ),
                },
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
        }
        payload = self._post_json(body)
        content = payload["choices"][0]["message"]["content"]
        parsed = self._parse_response_content(content)
        suggestions = tuple(
            AIFieldSuggestion(
                field_name=str(item["field_name"]),
                column_index=int(item["column_index"]),
                confidence=float(item.get("confidence", 0.75)),
                rationale=str(item.get("rationale", "")),
            )
            for item in parsed.get("suggestions", [])
            if "field_name" in item and "column_index" in item
        )
        notes = tuple(str(note) for note in parsed.get("notes", []))
        return AIResolutionResponse(
            provider_name=self.provider_name,
            suggestions=suggestions,
            notes=notes,
        )

    def extract_items(self, request_payload: AIExtractionRequest) -> AIExtractionResponse:
        body = {
            "model": self._settings.model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are an emergency document extraction assistant for procurement tables. "
                        "Your job is to recover item-level rows from messy spreadsheets or PDFs when deterministic extraction is weak. "
                        "Use the system hints as clues, not rigid keyword locks. You may infer semantic relationships between nearby titles, "
                        "headers, values and table regions, but you must not invent products or prices that are not supported by the supplied context. "
                        "Prefer a partial but faithful row over hallucinating missing economics. "
                        "Return only valid JSON with keys items and notes."
                    ),
                },
                {
                    "role": "user",
                    "content": self._build_extraction_prompt(request_payload),
                },
            ],
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
        }
        payload = self._post_json(body)
        content = payload["choices"][0]["message"]["content"]
        parsed = self._parse_response_content(content)
        items = []
        for item in parsed.get("items", []):
            descripcion = str(item.get("descripcion") or "").strip()
            if not descripcion:
                continue
            items.append(
                AIExtractedItem(
                    descripcion=descripcion,
                    numero_item=_string_or_none(item.get("numero_item") or item.get("item_number")),
                    numero_lote=_string_or_none(item.get("numero_lote") or item.get("lot_number")),
                    ficha_tecnica=_string_or_none(
                        item.get("ficha_tecnica")
                        or item.get("technical_sheet")
                        or item.get("technical_spec")
                    ),
                    unidad=_string_or_none(item.get("unidad") or item.get("unit")),
                    cantidad=item.get("cantidad"),
                    precio_unitario=item.get("precio_unitario"),
                    precio_referencia=item.get("precio_referencia"),
                    valor_total=item.get("valor_total"),
                    tipo_valor_unitario=_string_or_none(item.get("tipo_valor_unitario")),
                    source_ref=_string_or_none(item.get("source_ref")),
                    confidence=float(item.get("confidence", 0.5) or 0.5),
                    notes=tuple(str(note) for note in (item.get("notes") or []) if str(note).strip()),
                )
            )
        notes = tuple(str(note) for note in parsed.get("notes", []))
        return AIExtractionResponse(
            provider_name=self.provider_name,
            items=tuple(items),
            notes=notes,
        )

    def normalize_rows(self, request_payload: AINormalizationRequest) -> AINormalizationResponse:
        body = {
            "model": self._settings.model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are a controlled procurement normalization assistant. "
                        "You must never invent values, quantities, prices, or rows. "
                        "You may only classify the semantic role of fields already extracted by the system. "
                        "Return only valid JSON with keys decisions and notes."
                    ),
                },
                {
                    "role": "user",
                    "content": self._build_normalization_prompt(request_payload),
                },
            ],
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
        }
        payload = self._post_json(body)
        content = payload["choices"][0]["message"]["content"]
        parsed = self._parse_response_content(content)
        decisions = []
        for item in parsed.get("decisions", []):
            case_id = str(item.get("case_id") or "").strip()
            if not case_id:
                continue
            notes = tuple(str(note) for note in (item.get("notes") or []) if str(note).strip())
            decisions.append(
                AINormalizationDecision(
                    case_id=case_id,
                    confidence=float(item.get("confidence", 0.0) or 0.0),
                    precio_referencia_role=_string_or_none(item.get("precio_referencia_role")),
                    valor_total_role=_string_or_none(item.get("valor_total_role")),
                    tipo_valor_unitario=_string_or_none(item.get("tipo_valor_unitario")),
                    quantity_status=_string_or_none(item.get("quantity_status")),
                    notes=notes,
                )
            )
        notes = tuple(str(note) for note in parsed.get("notes", []))
        return AINormalizationResponse(
            provider_name=self.provider_name,
            decisions=tuple(decisions),
            notes=notes,
        )

    def _build_prompt(self, request_payload: AIResolutionRequest) -> str:
        return json.dumps(
            {
                "task": request_payload.task,
                "entity_type": request_payload.entity_type,
                "sheet_name": request_payload.sheet_name,
                "header_values": request_payload.header_values,
                "unresolved_fields": request_payload.unresolved_fields,
                "existing_matches": request_payload.existing_matches,
                "metadata": request_payload.metadata,
                "instructions": {
                    "goal": (
                        "Choose only the best existing spreadsheet column for each unresolved or ambiguous field. "
                        "The system will do the extraction; you only help pick among existing options."
                    ),
                    "hard_rules": [
                        "Never invent values.",
                        "Never infer missing spreadsheet content.",
                        "Never suggest a column that is not present in the supplied candidates or header row.",
                        "If confidence is too low, return an empty suggestions array.",
                    ],
                    "preferred_behavior": [
                        "Prefer final business columns over duplicated vendor-specific columns.",
                        "Prefer visible, summary, or final reference price columns when the task is economic selection.",
                        "Use the multi-row header context only to disambiguate labels, not to invent data.",
                        "Treat the supplied aliases and clues as references, not exact keyword locks.",
                        "You may match semantically similar or commercially equivalent headers if they clearly play the same spreadsheet role.",
                    ],
                    "output_example": {
                        "suggestions": [
                            {
                                "field_name": "valor_total",
                                "column_index": 11,
                                "confidence": 0.91,
                                "rationale": "Chosen because it matches the final total reference column among the available candidates.",
                            }
                        ],
                        "notes": [
                            "Resolved only by choosing among provided columns.",
                        ],
                    },
                },
            },
            ensure_ascii=False,
            indent=2,
        )

    def _build_extraction_prompt(self, request_payload: AIExtractionRequest) -> str:
        return json.dumps(
            {
                "task": "emergency_full_item_extraction",
                "document_type": request_payload.document_type,
                "file_name": request_payload.file_name,
                "policy": request_payload.policy,
                "target_fields": request_payload.target_fields,
                "system_hints": request_payload.system_hints,
                "source_context": request_payload.source_context,
                "instructions": {
                    "goal": (
                        "Recover every item-level row in a structure compatible with the procurement system's normalization stage."
                    ),
                    "pdf_item_reconstruction": [
                        "For PDFs, treat the supplied page excerpts as the primary evidence and reconstruct rows even when the item spans multiple lines or pages.",
                        "Look for procurement item lists, market study price tables, official budget tables, quotation summaries, technical annexes and specification blocks.",
                        "Do not stop at the first table. Continue through the context and preserve all distinct items supported by the text.",
                        "If the document has a simple list with item numbers and descriptions, extract it even when prices are missing.",
                        "If technical specifications appear near the item description, put them in ficha_tecnica instead of dropping them.",
                        "Ignore legal, administrative, signature, bidder identity, approval and narrative sections unless they contain item rows.",
                    ],
                    "field_intent": {
                        "numero_item": "Item identifier when visible.",
                        "numero_lote": "Lot identifier when visible.",
                        "descripcion": "Base name or product/service description.",
                        "ficha_tecnica": "Technical detail or supporting specification.",
                        "unidad": "Commercial or consumption unit.",
                        "cantidad": "Requested quantity when visible.",
                        "precio_unitario": "Unit economic value when clearly visible.",
                        "precio_referencia": "Reference or ceiling unit value if that is the visible economic field.",
                        "valor_total": "Total value when clearly visible.",
                        "tipo_valor_unitario": "Use sin_iva or con_iva only when explicitly supported.",
                    },
                    "hard_rules": [
                        "Do not invent rows, products or prices.",
                        "Use system clues as references, not strict exact words.",
                        "You may follow similar or related titles if they clearly map to the expected commercial fields.",
                        "If a price is not reliable, leave it null and preserve the item.",
                        "Ignore administrative, legal, identity, signature or bidder blocks unless they are clearly part of an item table.",
                        "Do not merge different numbered items into one row.",
                        "Do not create more than one row for the same item unless the document clearly lists distinct subitems.",
                        "Return JSON only.",
                    ],
                    "output_schema": {
                        "items": [
                            {
                                "numero_item": "1",
                                "numero_lote": None,
                                "descripcion": "Cable de conexion",
                                "ficha_tecnica": "Detalle tecnico breve",
                                "unidad": "UNIDAD",
                                "cantidad": 2,
                                "precio_unitario": 120000,
                                "precio_referencia": 120000,
                                "valor_total": 240000,
                                "tipo_valor_unitario": "sin_iva",
                                "source_ref": "Hoja 1 R12-R13",
                                "confidence": 0.82,
                                "notes": ["Descripcion recuperada desde bloque economico y tecnico combinado."],
                            }
                        ],
                        "notes": ["Short summary of how the rescue extraction was performed."],
                    },
                },
            },
            ensure_ascii=False,
            indent=2,
        )

    def _build_normalization_prompt(self, request_payload: AINormalizationRequest) -> str:
        serialized_cases = []
        for case in request_payload.cases:
            serialized_cases.append(
                {
                    "case_id": case.case_id,
                    "file_name": case.file_name,
                    "document_type": case.document_type,
                    "sheet_name": case.sheet_name,
                    "source_row": case.source_row,
                    "ambiguity_reasons": list(case.ambiguity_reasons),
                    "raw_data": case.raw_data,
                    "headers": case.headers,
                    "extraction_clues": case.extraction_clues,
                    "deterministic_row": case.deterministic_row,
                }
            )
        return json.dumps(
            {
                "task": "normalization_semantic_assist",
                "mode": request_payload.mode,
                "cases": serialized_cases,
                "system_hints": request_payload.system_hints,
                "instructions": {
                    "goal": (
                        "Classify ambiguous extracted numeric fields without inventing data. "
                        "Decide the semantic role of already extracted precio_referencia and valor_total values."
                    ),
                    "allowed_values": {
                        "precio_referencia_role": [
                            "unit_price",
                            "line_total",
                            "aggregate_reference",
                            "unknown",
                        ],
                        "valor_total_role": [
                            "line_total",
                            "tax_component",
                            "aggregate_total",
                            "placeholder_zero",
                            "unknown",
                        ],
                        "tipo_valor_unitario": ["sin_iva", "con_iva", "unknown"],
                        "quantity_status": ["trusted", "missing", "unclear"],
                    },
                    "hard_rules": [
                        "Never invent values or quantities.",
                        "Never create or rewrite rows.",
                        "Use only the already extracted raw values and headers.",
                        "If confidence is low, return unknown for the ambiguous role.",
                        "Keep notes short and concrete.",
                    ],
                    "output_schema": {
                        "decisions": [
                            {
                                "case_id": "case-1",
                                "confidence": 0.84,
                                "precio_referencia_role": "unit_price",
                                "valor_total_role": "unknown",
                                "tipo_valor_unitario": "sin_iva",
                                "quantity_status": "trusted",
                                "notes": [
                                    "The reference header behaves like a unit ceiling rather than an aggregate total."
                                ],
                            }
                        ],
                        "notes": [
                            "Short batch-level note."
                        ],
                    },
                },
            },
            ensure_ascii=False,
            indent=2,
        )

    def _post_json(self, body: dict[str, Any]) -> dict[str, Any]:
        payload = json.dumps(body).encode("utf-8")
        endpoint = self._settings.base_url.rstrip("/") + "/chat/completions"
        return _post_json_request(
            endpoint=endpoint,
            body=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self._settings.api_key}",
            },
            timeout_seconds=self._settings.timeout_seconds,
            provider_label="DeepSeek",
        )

    @staticmethod
    def _parse_response_content(content: str) -> dict[str, Any]:
        cleaned = content.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
            cleaned = re.sub(r"\s*```$", "", cleaned)
        payload = _load_json_object(cleaned)
        if not isinstance(payload, dict):
            raise RuntimeError("AI response is not a JSON object")
        return payload


class GeminiAIProvider(DeepSeekAIProvider):
    provider_name = "gemini"

    def __init__(self, settings: GeminiSettings) -> None:
        self._settings = settings

    def _post_json(self, body: dict[str, Any]) -> dict[str, Any]:
        system_message = ""
        user_message = ""
        for message in body.get("messages") or []:
            role = str(message.get("role") or "").strip().lower()
            content = str(message.get("content") or "")
            if role == "system" and content and not system_message:
                system_message = content
            elif role == "user" and content and not user_message:
                user_message = content
        model = parse.quote(self._settings.model, safe="-.")
        endpoint = f"{self._settings.base_url.rstrip('/')}/v1beta/models/{model}:generateContent?key={parse.quote(self._settings.api_key)}"
        request_body = {
            "system_instruction": {"parts": [{"text": system_message}]},
            "contents": [{"role": "user", "parts": [{"text": user_message}]}],
            "generationConfig": {
                "temperature": float(body.get("temperature", 0.1) or 0.1),
                "responseMimeType": "application/json",
            },
        }
        payload = json.dumps(request_body, ensure_ascii=False).encode("utf-8")
        raw_payload = _post_json_request(
            endpoint=endpoint,
            body=payload,
            headers={"Content-Type": "application/json"},
            timeout_seconds=self._settings.timeout_seconds,
            provider_label="Gemini",
        )
        candidate = (raw_payload.get("candidates") or [{}])[0]
        content_parts = ((candidate.get("content") or {}).get("parts") or [])
        content = "\n".join(str(part.get("text") or "").strip() for part in content_parts if part.get("text")).strip()
        return {
            "choices": [
                {
                    "message": {
                        "content": content,
                    }
                }
            ]
        }


class OpenAIAIProvider(DeepSeekAIProvider):
    provider_name = "openai"

    def __init__(self, settings: OpenAISettings) -> None:
        self._settings = settings

    def _post_json(self, body: dict[str, Any]) -> dict[str, Any]:
        payload = json.dumps(body).encode("utf-8")
        endpoint = self._settings.base_url.rstrip("/") + "/chat/completions"
        return _post_json_request(
            endpoint=endpoint,
            body=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self._settings.api_key}",
            },
            timeout_seconds=self._settings.timeout_seconds,
            provider_label="OpenAI",
        )


class ClaudeAIProvider(DeepSeekAIProvider):
    provider_name = "claude"

    def __init__(self, settings: ClaudeSettings) -> None:
        self._settings = settings

    def _post_json(self, body: dict[str, Any]) -> dict[str, Any]:
        system_message = ""
        user_message = ""
        for message in body.get("messages") or []:
            role = str(message.get("role") or "").strip().lower()
            content = str(message.get("content") or "")
            if role == "system" and content and not system_message:
                system_message = content
            elif role == "user" and content and not user_message:
                user_message = content
        request_body = {
            "model": self._settings.model,
            "max_tokens": 4096,
            "temperature": float(body.get("temperature", 0.1) or 0.1),
            "system": system_message,
            "messages": [{"role": "user", "content": user_message}],
        }
        payload = json.dumps(request_body, ensure_ascii=False).encode("utf-8")
        raw_payload = _post_json_request(
            endpoint=self._settings.base_url.rstrip("/") + "/messages",
            body=payload,
            headers={
                "Content-Type": "application/json",
                "x-api-key": self._settings.api_key,
                "anthropic-version": "2023-06-01",
            },
            timeout_seconds=self._settings.timeout_seconds,
            provider_label="Claude",
        )
        content = "\n".join(
            str(item.get("text") or "").strip()
            for item in raw_payload.get("content") or []
            if isinstance(item, dict) and str(item.get("type") or "") == "text" and str(item.get("text") or "").strip()
        )
        return {
            "choices": [
                {
                    "message": {
                        "content": content,
                    }
                }
            ]
        }


def _load_json_object(content: str) -> Any:
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        pass
    start = content.find("{")
    end = content.rfind("}")
    if start != -1 and end != -1 and end > start:
        snippet = content[start : end + 1]
        return json.loads(snippet)
    raise RuntimeError("AI response is not valid JSON")


def _post_json_request(
    *,
    endpoint: str,
    body: bytes,
    headers: dict[str, str],
    timeout_seconds: int,
    provider_label: str,
) -> dict[str, Any]:
    attempts = 3
    transient_statuses = {429, 500, 502, 503, 504}
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        http_request = request.Request(endpoint, data=body, headers=headers, method="POST")
        try:
            with request.urlopen(http_request, timeout=timeout_seconds) as response:
                return json.loads(response.read().decode("utf-8"))
        except error.HTTPError as exc:  # pragma: no cover
            detail = exc.read().decode("utf-8", errors="ignore")
            if exc.code in transient_statuses and attempt < attempts:
                time.sleep(float(attempt))
                last_error = RuntimeError(f"{provider_label} transient request failed with status {exc.code}: {detail}")
                continue
            raise RuntimeError(f"{provider_label} request failed with status {exc.code}: {detail}") from exc
        except error.URLError as exc:  # pragma: no cover
            if attempt < attempts:
                time.sleep(float(attempt))
                last_error = RuntimeError(f"{provider_label} connection failed: {exc.reason}")
                continue
            raise RuntimeError(f"{provider_label} connection failed: {exc.reason}") from exc
    if last_error is not None:  # pragma: no cover
        raise last_error
    raise RuntimeError(f"{provider_label} request failed unexpectedly")


def _string_or_none(value: Any) -> str | None:
    text = str(value).strip() if value is not None else ""
    return text or None
