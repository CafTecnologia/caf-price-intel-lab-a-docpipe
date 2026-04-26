import json

from docpipe.ai.contracts import AIExtractionRequest, AIFieldSuggestion, AIResolutionResponse
from docpipe.ai.providers import (
    ClaudeAIProvider,
    ClaudeSettings,
    DeepSeekAIProvider,
    DeepSeekSettings,
    GeminiAIProvider,
    GeminiSettings,
    OpenAIAIProvider,
    OpenAISettings,
)
from docpipe.ai.service import InferenceService
from docpipe.core.config import AIAssistConfig
from docpipe.core.models import ColumnBinding


class FakeAIProvider:
    provider_name = "fake-provider"

    def resolve(self, request):
        return AIResolutionResponse(
            provider_name=self.provider_name,
            suggestions=(
                AIFieldSuggestion(field_name="cantidad", column_index=2, confidence=0.82, rationale="semantic match"),
            ),
            notes=("resolved from fake provider",),
        )


def test_inference_service_returns_suggestions(sample_config):
    ai_config = AIAssistConfig(enabled=True, enable_header_resolution=True, minimum_confidence_for_manual_review=0.7)
    entity_config = sample_config.entities[0]
    service = InferenceService(config=ai_config, provider=FakeAIProvider())
    existing_bindings = {
        "descripcion": ColumnBinding("descripcion", 1, "Descripcion", 1.0, "descripcion"),
    }

    response = service.resolve_missing_headers(
        entity_config=entity_config,
        sheet_name="Items",
        header_values=["Descripcion", "Cantidad", "Medida"],
        header_context_rows=[["Descripcion", "Cantidad", "Medida"]],
        existing_bindings=existing_bindings,
    )

    assert response is not None
    assert response.provider_name == "fake-provider"
    assert response.suggestions[0].field_name == "cantidad"


def test_inference_service_resolves_ambiguous_headers(sample_config):
    ai_config = AIAssistConfig(enabled=True, enable_header_resolution=True, minimum_confidence_for_manual_review=0.7)
    entity_config = sample_config.entities[0]
    service = InferenceService(config=ai_config, provider=FakeAIProvider())
    existing_bindings = {
        "descripcion": ColumnBinding("descripcion", 5, "Descripción", 1.0, "descripcion"),
        "cantidad": ColumnBinding("cantidad", 6, "Cantidad", 1.0, "cantidad"),
    }

    response = service.resolve_ambiguous_headers(
        entity_config=entity_config,
        sheet_name="Análisis",
        header_values=["ITEM", "DESCRIPCIÓN", "CANTIDAD", "VALOR PROMEDIO - UNITARIO", "VALOR UNITARIO"],
        header_context_rows=[
            ["", "", "", "DISERMED", "PROMEDIOS"],
            ["ITEM", "DESCRIPCIÓN", "CANTIDAD", "VALOR PROMEDIO - UNITARIO", "VALOR UNITARIO"],
        ],
        existing_bindings=existing_bindings,
        candidate_bindings={
            "precio_unitario": [
                ColumnBinding("precio_unitario", 10, "VALOR PROMEDIO - UNITARIO", 0.96, "valor unitario"),
                ColumnBinding("precio_unitario", 7, "VALOR UNITARIO", 0.9, "valor unitario"),
            ],
        },
    )

    assert response is not None
    assert response.provider_name == "fake-provider"


def test_inference_service_auto_mode_only_triggers_on_relevant_warning_codes():
    ai_config = AIAssistConfig(
        enabled=True,
        enable_header_resolution=False,
        enable_auto_reliability_assist=True,
        minimum_confidence_for_manual_review=0.7,
        auto_reliability_warning_codes=("missing_required_fields", "ambiguous_candidates"),
    )
    service = InferenceService(config=ai_config, provider=FakeAIProvider())

    assert service.should_auto_resolve({"ambiguous_candidates"}) is True
    assert service.should_auto_resolve({"missing_required_fields"}) is True
    assert service.should_auto_resolve({"low_header_confidence"}) is False
    assert service.should_auto_resolve(set()) is False


def test_deepseek_provider_parses_json_response():
    provider = DeepSeekAIProvider(DeepSeekSettings(api_key="secret"))

    def fake_post_json(body):
        return {
            "choices": [
                {
                    "message": {
                        "content": (
                            '{"suggestions":[{"field_name":"valor_total","column_index":11,"confidence":0.91,'
                            '"rationale":"average total column"}],"notes":["resolved with context"]}'
                        )
                    }
                }
            ]
        }

    provider._post_json = fake_post_json  # type: ignore[method-assign]
    response = provider.resolve(
        request_payload=type(
            "Request",
            (),
            {
                "task": "resolve_header_ambiguity",
                "entity_type": "item",
                "sheet_name": "Análisis",
                "header_values": ["ITEM", "VALOR PROMEDIO TOTAL"],
                "unresolved_fields": ["valor_total"],
                "existing_matches": {},
                "metadata": {"candidate_bindings": {}},
            },
        )()
    )

    assert response.provider_name == "deepseek"
    assert response.suggestions[0].field_name == "valor_total"
    assert response.suggestions[0].column_index == 11


def test_deepseek_provider_parses_full_extraction_response():
    provider = DeepSeekAIProvider(DeepSeekSettings(api_key="secret"))

    def fake_post_json(body):
        return {
            "choices": [
                {
                    "message": {
                        "content": (
                            '{"items":[{"numero_item":"1","descripcion":"Cable THHN","unidad":"ROLLO","cantidad":2,'
                            '"precio_unitario":350000,"valor_total":700000,"confidence":0.87,'
                            '"notes":["Precio visible en bloque economico."]}],"notes":["Recovered from full AI fallback."]}'
                        )
                    }
                }
            ]
        }

    provider._post_json = fake_post_json  # type: ignore[method-assign]
    response = provider.extract_items(
        AIExtractionRequest(
            document_type="excel",
            file_name="demo.xlsx",
            policy="ai_aggressive",
            target_fields=("descripcion", "cantidad", "precio_unitario", "valor_total"),
            system_hints={"current_processing_summary": {"entities_extracted": 0}},
            source_context={"sheets": [{"sheet_name": "Hoja1", "rows_excerpt": ["R1: ITEM | DESCRIPCION | VALOR"]}]},
        )
    )

    assert response.provider_name == "deepseek"
    assert len(response.items) == 1
    assert response.items[0].descripcion == "Cable THHN"
    assert response.items[0].precio_unitario == 350000


def test_deepseek_provider_extracts_json_object_from_wrapped_text():
    provider = DeepSeekAIProvider(DeepSeekSettings(api_key="secret"))

    def fake_post_json(body):
        return {
            "choices": [
                {
                    "message": {
                        "content": (
                            "Aquí está el resultado solicitado:\n```json\n"
                            '{"items":[{"numero_item":"1","descripcion":"Mouse","unit":"UND","cantidad":2,"confidence":0.93}],"notes":["wrapped"]}'
                            "\n```"
                        )
                    }
                }
            ]
        }

    provider._post_json = fake_post_json  # type: ignore[method-assign]
    response = provider.extract_items(
        AIExtractionRequest(
            document_type="pdf",
            file_name="demo.pdf",
            policy="ai_measured",
            target_fields=("descripcion", "unidad", "cantidad"),
            system_hints={"current_processing_summary": {"entities_extracted": 0}},
            source_context={"pages": [{"page_number": 1, "text_excerpt": "ITEM 1 Mouse UND 2"}]},
        )
    )

    assert response.provider_name == "deepseek"
    assert len(response.items) == 1
    assert response.items[0].unidad == "UND"


def test_gemini_provider_parses_generate_content_response(monkeypatch):
    provider = GeminiAIProvider(GeminiSettings(api_key="secret"))

    class _FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def read(self):
            return json.dumps(
                {
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {
                                        "text": '{"suggestions":[{"field_name":"valor_total","column_index":9,"confidence":0.88,"rationale":"gemini match"}],"notes":["resolved with gemini"]}'
                                    }
                                ]
                            }
                        }
                    ]
                }
            ).encode("utf-8")

    def _fake_urlopen(req, timeout=0):
        return _FakeResponse()

    monkeypatch.setattr("docpipe.ai.providers.request.urlopen", _fake_urlopen)
    response = provider.resolve(
        request_payload=type(
            "Request",
            (),
            {
                "task": "resolve_header_ambiguity",
                "entity_type": "item",
                "sheet_name": "Analisis",
                "header_values": ["ITEM", "VALOR TOTAL"],
                "unresolved_fields": ["valor_total"],
                "existing_matches": {},
                "metadata": {"candidate_bindings": {}},
            },
        )()
    )

    assert response.provider_name == "gemini"
    assert response.suggestions[0].field_name == "valor_total"
    assert response.suggestions[0].column_index == 9


def test_gemini_provider_maps_unit_alias_in_full_extraction(monkeypatch):
    provider = GeminiAIProvider(GeminiSettings(api_key="secret"))

    class _FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def read(self):
            return json.dumps(
                {
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {
                                        "text": '{"items":[{"numero_item":"4","descripcion":"LENTE PARA CÁMARA","unit":"Unidad","cantidad":1,"confidence":0.95}],"notes":["alias unit"]}'
                                    }
                                ]
                            }
                        }
                    ]
                }
            ).encode("utf-8")

    def _fake_urlopen(req, timeout=0):
        return _FakeResponse()

    monkeypatch.setattr("docpipe.ai.providers.request.urlopen", _fake_urlopen)
    response = provider.extract_items(
        AIExtractionRequest(
            document_type="pdf",
            file_name="demo.pdf",
            policy="ai_aggressive",
            target_fields=("descripcion", "unidad", "cantidad"),
            system_hints={"current_processing_summary": {"entities_extracted": 0}},
            source_context={"pages": [{"page_number": 1, "text_excerpt": "LENTE PARA CÁMARA Unidad 1"}]},
        )
    )

    assert response.provider_name == "gemini"
    assert len(response.items) == 1
    assert response.items[0].unidad == "Unidad"


def test_openai_provider_parses_chat_completions_response(monkeypatch):
    provider = OpenAIAIProvider(OpenAISettings(api_key="secret"))

    class _FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def read(self):
            return json.dumps(
                {
                    "choices": [
                        {
                            "message": {
                                "content": '{"suggestions":[{"field_name":"cantidad","column_index":4,"confidence":0.9,"rationale":"openai match"}],"notes":["ok"]}'
                            }
                        }
                    ]
                }
            ).encode("utf-8")

    def _fake_urlopen(req, timeout=0):
        return _FakeResponse()

    monkeypatch.setattr("docpipe.ai.providers.request.urlopen", _fake_urlopen)
    response = provider.resolve(
        request_payload=type(
            "Request",
            (),
            {
                "task": "resolve_header_ambiguity",
                "entity_type": "item",
                "sheet_name": "Analisis",
                "header_values": ["ITEM", "CANTIDAD"],
                "unresolved_fields": ["cantidad"],
                "existing_matches": {},
                "metadata": {"candidate_bindings": {}},
            },
        )()
    )

    assert response.provider_name == "openai"
    assert response.suggestions[0].field_name == "cantidad"
    assert response.suggestions[0].column_index == 4


def test_claude_provider_parses_messages_response(monkeypatch):
    provider = ClaudeAIProvider(ClaudeSettings(api_key="secret"))

    class _FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def read(self):
            return json.dumps(
                {
                    "content": [
                        {
                            "type": "text",
                            "text": '{"suggestions":[{"field_name":"valor_total","column_index":8,"confidence":0.87,"rationale":"claude match"}],"notes":["ok"]}',
                        }
                    ]
                }
            ).encode("utf-8")

    def _fake_urlopen(req, timeout=0):
        return _FakeResponse()

    monkeypatch.setattr("docpipe.ai.providers.request.urlopen", _fake_urlopen)
    response = provider.resolve(
        request_payload=type(
            "Request",
            (),
            {
                "task": "resolve_header_ambiguity",
                "entity_type": "item",
                "sheet_name": "Analisis",
                "header_values": ["ITEM", "TOTAL"],
                "unresolved_fields": ["valor_total"],
                "existing_matches": {},
                "metadata": {"candidate_bindings": {}},
            },
        )()
    )

    assert response.provider_name == "claude"
    assert response.suggestions[0].field_name == "valor_total"
    assert response.suggestions[0].column_index == 8
