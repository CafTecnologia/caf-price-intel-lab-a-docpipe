from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from docpipe.benchmark import service as benchmark_service
from docpipe.benchmark.ai_providers import (
    benchmark_provider_defaults,
    provider_model_choices,
    provider_supports_hosted_web_search,
)
from docpipe.benchmark.service import (
    BenchmarkConfig,
    BingRssRetriever,
    FallbackSearchRetriever,
    GoogleCustomSearchRetriever,
    SearchCandidate,
    _prepare_item,
    _build_ai_batch_item,
    build_benchmark_payload,
    _build_search_queries,
    _build_search_retriever,
    _extract_best_price,
    _fallback_benchmark_resolution,
    _is_fetchable_url,
    _normalize_benchmark_ai_item_payload,
    _parse_json_object,
    _resolve_item_benchmark,
    _validate_benchmark_ai_batch_payload,
    _validate_benchmark_ai_payload,
)


def test_extract_best_price_ignores_shipping_discount_and_installments():
    text = "Precio $ 120.000 con envio $ 15.000, descuento $ 10.000 y 12 cuotas de $ 50.000."

    value = _extract_best_price(text)

    assert value == 120000


def test_extract_best_price_reads_json_ld_price():
    text = '<script type="application/ld+json">{"offers":{"price":"4677900","priceCurrency":"COP"}}</script>'

    value = _extract_best_price(text)

    assert value == 4677900


def test_parse_json_object_accepts_fenced_json():
    payload = _parse_json_object(
        """```json
        {"item_uid":"item-1","benchmark_code":"BM0001","search_status":"matched","compatibility_level":"exacto","source_summary":"ok","observaciones":"","confidence":0.9,"needs_human_review":false,"viabilidad":"viable","audit":{"search_terms_used":["guantes nitrilo"],"decision_summary":"ok","selection_reason":"mejor fuente","equivalence_note":"","market_scope":"local"}}
        ```"""
    )

    assert payload["search_status"] == "matched"


def test_parse_json_object_accepts_prefixed_json_text():
    payload = _parse_json_object(
        'Respuesta del modelo:\n{"item_uid":"item-1","benchmark_code":"BM0001","search_status":"matched","compatibility_level":"exacto","source_summary":"ok","observaciones":"","confidence":0.9,"needs_human_review":false,"viabilidad":"viable","audit":{"search_terms_used":["portaobjetos"],"decision_summary":"ok","selection_reason":"fuente elegida","equivalence_note":"","market_scope":"local"}}'
    )

    assert payload["benchmark_code"] == "BM0001"


def test_validate_benchmark_ai_payload_accepts_partial_objects():
    payload = _validate_benchmark_ai_payload({"observaciones": "sin suficiente detalle"})

    assert payload["observaciones"] == "sin suficiente detalle"


def test_validate_benchmark_ai_payload_accepts_legacy_market_references_shape():
    payload = _validate_benchmark_ai_payload(
        {
            "item_uid": "item-1",
            "benchmark_code": "BM0001",
            "technical_evaluation": "Mouse USB generico de escritorio con coincidencia fuerte.",
            "market_references": [
                {
                    "source_id": "src-1",
                    "store": "Mercado Libre",
                    "link": "https://articulo.mercadolibre.com.co/mouse-usb",
                    "title": "Mouse USB alámbrico Genius DX-120",
                    "brand": "Genius",
                    "model": "DX-120",
                    "price": 30900,
                    "currency": "COP",
                    "vat_included": True,
                    "availability": True,
                    "technical_match": "exacto",
                    "confidence_score": 0.95,
                    "observation": "Publicación nueva y disponible.",
                }
            ],
        }
    )

    assert payload["observaciones"].startswith("Mouse USB generico")
    assert payload["sources"][0]["url"] == "https://articulo.mercadolibre.com.co/mouse-usb"
    assert payload["sources"][0]["price_found"] == 30900
    assert payload["sources"][0]["compatibility"] == "exacto"


def test_validate_benchmark_ai_payload_normalizes_confidence():
    payload = _validate_benchmark_ai_payload(
        {
            "item_uid": "item-1",
            "benchmark_code": "BM0001",
            "search_status": "matched",
            "compatibility_level": "exacto",
            "source_summary": "proveedor-a.co",
            "observaciones": "",
            "confidence": 1.7,
            "needs_human_review": False,
            "viabilidad": "viable",
            "chosen_source_index": 0,
            "audit": {
                "search_terms_used": ["guantes nitrilo"],
                "decision_summary": "ok",
                "selection_reason": "fuente elegida",
                "equivalence_note": "",
                "market_scope": "local",
            },
        }
    )

    assert payload["confidence"] == 1.0


def test_normalize_benchmark_ai_item_payload_derives_status_from_legacy_market_references():
    payload = _normalize_benchmark_ai_item_payload(
        {
            "item_uid": "item-1",
            "benchmark_code": "BM0001",
            "technical_evaluation": "Teclado USB de oficina con referencias disponibles en marketplace.",
            "market_references": [
                {
                    "store": "Amazon",
                    "link": "https://amazon.com/teclado-usb",
                    "title": "Teclado USB Logitech K120",
                    "brand": "Logitech",
                    "model": "K120",
                    "price": 45000,
                    "currency": "COP",
                    "vat_included": False,
                    "availability": True,
                    "technical_match": "equivalente",
                    "confidence_score": 0.78,
                    "observation": "Disponible para compra inmediata.",
                }
            ],
        }
    )

    assert payload["search_status"] == "matched"
    assert payload["compatibility_level"] == "equivalente"
    assert payload["needs_human_review"] is False
    assert payload["confidence"] == pytest.approx(0.78)
    assert payload["source_summary"] in {"Amazon", "amazon.com"}


def test_validate_benchmark_ai_batch_payload_can_inject_known_identifiers_by_position():
    batch = _validate_benchmark_ai_batch_payload(
        {
            "items": [
                {
                    "numero_item": "1",
                    "tipo_ficha": "abierta",
                    "observaciones": "Referencia parcial",
                    "sources": [],
                }
            ]
        },
        batch_items=[
            {
                "item_uid": "item-1",
                "benchmark_code": "BM0001",
                "normalized_index": 1,
                "numero_item": "1",
                "descripcion": "Guantes de nitrilo",
            }
        ],
    )

    assert batch["items"][0]["item_uid"] == "item-1"
    assert batch["items"][0]["benchmark_code"] == "BM0001"
    assert batch["items"][0]["normalized_index"] == 1


def test_build_benchmark_payload_accepts_ai_batch_rows_without_deterministic_fields(monkeypatch):
    def fake_invoke(**kwargs):
        return SimpleNamespace(
            provider_name="gemini",
            model="mock-model",
            content='{"items":[{"numero_item":"1","tipo_ficha":"abierta","source_summary":"Mercado Libre","observaciones":"Publicación nueva y disponible.","sources":[{"source_name":"Mercado Libre","source_type":"marketplace","url":"https://mercadolibre.com.co/item","product_title":"Mouse USB alámbrico","price_found":25000,"currency":"COP","vat_info":"no_visible","unit_basis":"unidad","package_basis":"unidad","compatibility":"equivalente","usable_for_pricing":true,"pricing_recommendation":"usar","rejection_reason":null,"is_marketplace":true,"is_international":false,"condition_note":"nuevo","presentation_note":"","short_note":"Coincidencia comercial razonable"}]}],"global_notes":["mock"]}',
            metadata={},
        )

    monkeypatch.setattr(benchmark_service, "invoke_benchmark_ai_batch", fake_invoke)

    normalized_payload = {
        "module": "normalization",
        "rows": [
            {
                "normalized_index": 1,
                "item_uid": "item-1",
                "file_name": "demo.xlsx",
                "numero_item": "1",
                "nombre_descripcion": "Mouse USB",
                "descripcion_detallada_ficha_tecnica": "",
                "unidad_medida": "UND",
                "cantidad": 1,
                "valor_unitario": 30000,
                "tipo_valor_unitario": "con_iva",
            }
        ],
        "summary": {"rows_total": 1},
    }

    payload = build_benchmark_payload(
        normalized_payload,
        ai_runtime={"available": True, "provider": "gemini", "api_key": "mock", "model": "mock", "base_url": "https://mock.local"},
        config=BenchmarkConfig(ai_batch_size=20),
    )

    assert payload["summary"]["rows_total"] == 1
    assert payload["rows"][0]["item_uid"] == "item-1"
    assert payload["rows"][0]["benchmark_code"] == "BM0001"
    assert payload["rows"][0]["costo_unitario_mercado"] == 25000


def test_prepare_item_derives_unit_reference_from_total_and_quantity():
    prepared = _prepare_item(
        {
            "normalized_index": 1,
            "item_uid": "item-1",
            "file_name": "demo.xlsx",
            "numero_item": "1",
            "nombre_descripcion": "Motor electrico",
            "descripcion_detallada_ficha_tecnica": "",
            "unidad_medida": "UND",
            "cantidad": 4,
            "valor_total": 800000,
            "tipo_valor_unitario": None,
            "trace": {},
        },
        index=1,
        benchmark_mode="moderado",
        config=BenchmarkConfig(),
    )

    assert prepared["precio_referencia_entidad"] == 200000
    assert prepared["precio_referencia_unit"] == 200000
    assert prepared["precio_referencia_total"] == 800000
    assert prepared["trace"]["precio_referencia_source"] == "valor_total_dividido_por_cantidad"


def test_build_ai_batch_item_uses_compact_normalization_context_for_hosted_search():
    prepared = {
        "item_uid": "item-1",
        "benchmark_code": "BM0001",
        "numero_item": "1",
        "descripcion": "Guantes de nitrilo",
        "ficha_tecnica": "Caja x 100",
        "unidad_medida": "CAJA",
        "cantidad": 2,
        "precio_referencia_entidad": 15000,
        "precio_referencia_unit": 15000,
        "precio_referencia_total": 30000,
        "tipo_valor_referencia_entidad": "con_iva",
        "benchmark_mode": "moderado",
        "normalization_context": {
            "estado": "ready",
            "valor_unitario": 15000,
            "tipo_valor_unitario": "con_iva",
            "valor_unitario_con_iva": 15000,
            "valor_total": 30000,
            "sheet_name": "Hoja1",
            "nombre_descripcion": "Guantes de nitrilo",
        },
    }

    payload = _build_ai_batch_item(prepared, candidates=[], hosted_search=True)

    assert payload["normalization_context"] == {
        "estado": "ready",
        "valor_unitario": 15000,
        "tipo_valor_unitario": "con_iva",
        "valor_unitario_con_iva": 15000,
        "valor_total": 30000,
    }
    assert "sheet_name" not in payload["normalization_context"]
    assert "nombre_descripcion" not in payload["normalization_context"]


def test_build_benchmark_payload_skips_prefetch_candidates_when_hosted_ai_already_resolves(monkeypatch):
    class CountingRetriever:
        def __init__(self) -> None:
            self.calls = 0

        def collect_candidates(self, query):
            self.calls += 1
            return []

    retriever = CountingRetriever()

    def fake_invoke(**kwargs):
        return SimpleNamespace(
            provider_name="gemini",
            model="mock-model",
            content='{"items":[{"numero_item":"1","search_status":"matched","compatibility_level":"exacto","source_summary":"Mercado Libre","observaciones":"Coincidencia fuerte.","confidence":0.91,"needs_human_review":false,"sources":[{"source_name":"Mercado Libre","source_type":"marketplace","url":"https://mercadolibre.com/item","product_title":"Mouse USB","price_found":25000,"currency":"COP","vat_info":"no_visible","unit_basis":"unidad","compatibility":"exacto","usable_for_pricing":true,"pricing_recommendation":"usar","rejection_reason":null,"is_marketplace":true,"is_international":false,"condition_note":"nuevo","presentation_note":"","short_note":"Publicacion disponible"}]}],"global_notes":[]}',
            metadata={},
        )

    monkeypatch.setattr(benchmark_service, "invoke_benchmark_ai_batch", fake_invoke)

    normalized_payload = {
        "module": "normalization",
        "rows": [
            {
                "normalized_index": 1,
                "item_uid": "item-1",
                "file_name": "demo.xlsx",
                "numero_item": "1",
                "nombre_descripcion": "Mouse USB",
                "descripcion_detallada_ficha_tecnica": "",
                "unidad_medida": "UND",
                "cantidad": 1,
                "valor_unitario": 30000,
                "tipo_valor_unitario": "con_iva",
            }
        ],
        "summary": {"rows_total": 1},
    }

    payload = build_benchmark_payload(
        normalized_payload,
        ai_runtime={"available": True, "provider": "gemini", "api_key": "mock", "model": "mock", "base_url": "https://mock.local"},
        config=BenchmarkConfig(ai_batch_size=20),
        retriever=retriever,
    )

    assert payload["rows"][0]["costo_unitario_mercado"] == 25000
    assert retriever.calls == 0


def test_build_benchmark_payload_collects_rescue_candidates_when_hosted_ai_returns_no_usable_source(monkeypatch):
    class CountingRetriever:
        def __init__(self) -> None:
            self.calls = 0

        def collect_candidates(self, query):
            self.calls += 1
            return [
                    SearchCandidate(
                        query=query,
                        source_name="Proveedor Demo",
                        source_type="proveedor local",
                        url="https://proveedor.com.co/demo",
                        product_title="Mouse USB",
                    snippet="Precio $ 28.000",
                    extracted_price=28000,
                    currency="COP",
                    vat_info="no_visible",
                    unit_basis="unidad",
                    short_note="Precio detectado",
                )
            ]

    retriever = CountingRetriever()

    def fake_invoke(**kwargs):
        return SimpleNamespace(
            provider_name="gemini",
            model="mock-model",
            content='{"items":[{"numero_item":"1","search_status":"inconclusive","compatibility_level":"sin_match","source_summary":"","observaciones":"Sin cierre IA.","confidence":0.2,"needs_human_review":true,"sources":[]}],"global_notes":[]}',
            metadata={},
        )

    monkeypatch.setattr(benchmark_service, "invoke_benchmark_ai_batch", fake_invoke)

    normalized_payload = {
        "module": "normalization",
        "rows": [
            {
                "normalized_index": 1,
                "item_uid": "item-1",
                "file_name": "demo.xlsx",
                "numero_item": "1",
                "nombre_descripcion": "Mouse USB",
                "descripcion_detallada_ficha_tecnica": "",
                "unidad_medida": "UND",
                "cantidad": 1,
                "valor_unitario": 30000,
                "tipo_valor_unitario": "con_iva",
            }
        ],
        "summary": {"rows_total": 1},
    }

    payload = build_benchmark_payload(
        normalized_payload,
        ai_runtime={"available": True, "provider": "gemini", "api_key": "mock", "model": "mock", "base_url": "https://mock.local"},
        config=BenchmarkConfig(ai_batch_size=20),
        retriever=retriever,
    )

    assert payload["rows"][0]["trace"]["source_rescue_used"] is True
    assert payload["rows"][0]["costo_unitario_mercado"] == 28000
    assert retriever.calls >= 1


def test_build_search_queries_uses_configured_country_and_limit():
    config = BenchmarkConfig(country_focus="Peru", max_search_queries=3)

    queries = _build_search_queries(
        descripcion="Porta objetos caja x 50",
        ficha="Cabezal inclinado y luz LED",
        unidad="UNIDAD",
        config=config,
    )

    assert len(queries) == 3
    assert "Peru" in queries[0]
    assert "proveedor precio" in queries[1]
    assert "portaobjetos" in queries[2]


def test_build_search_retriever_falls_back_to_composite_when_google_missing_credentials():
    config = BenchmarkConfig(search_provider="google_custom_search", google_api_key="", google_cx="")

    retriever = _build_search_retriever(config)

    assert isinstance(retriever, FallbackSearchRetriever)
    assert not isinstance(retriever, GoogleCustomSearchRetriever)


def test_build_search_retriever_for_duckduckgo_uses_bing_fallback():
    config = BenchmarkConfig(search_provider="duckduckgo")

    retriever = _build_search_retriever(config)

    assert isinstance(retriever, FallbackSearchRetriever)


def test_fallback_resolution_prefers_local_candidate_over_lower_foreign_price():
    prepared = {
        "descripcion": "Guantes de nitrilo talla XL caja x 100",
        "precio_referencia_entidad": 25000,
    }
    candidates = [
        SearchCandidate(
            query="q",
            source_name="proveedor.gt",
            source_type="fuente trazable",
            url="https://proveedor.gt/guantes",
            product_title="Guantes genericos",
            snippet="Guantes basicos Q25.00",
            extracted_price=25,
            currency="GTQ",
            vat_info="no_visible",
            unit_basis="caja",
            short_note="externo",
        ),
        SearchCandidate(
            query="q",
            source_name="mercadolibre.com.co",
            source_type="marketplace",
            url="https://listado.mercadolibre.com.co/guantes-nitrilo-xl",
            product_title="Guantes de nitrilo talla XL caja x 100",
            snippet="Caja x 100 por $ 22.900",
            extracted_price=22900,
            currency="COP",
            vat_info="no_visible",
            unit_basis="caja",
            short_note="local",
        ),
    ]

    resolved = _fallback_benchmark_resolution(prepared, candidates)

    assert resolved["costo_unitario_mercado"] == 22900
    assert resolved["currency"] == "COP"
    assert resolved["compatibility_level"] == "aproximado"


def test_bing_rss_retriever_can_be_built_with_default_config():
    retriever = BingRssRetriever(BenchmarkConfig())

    assert isinstance(retriever, BingRssRetriever)


def test_is_fetchable_url_skips_blocked_extensions():
    config = BenchmarkConfig()

    assert _is_fetchable_url("https://proveedor.co/producto", config=config) is True
    assert _is_fetchable_url("https://proveedor.co/catalogo.pdf", config=config) is False


def test_benchmark_provider_defaults_include_search_ready_providers():
    assert benchmark_provider_defaults("gemini")["base_url"].startswith("https://generativelanguage.googleapis.com")
    assert benchmark_provider_defaults("openai")["base_url"].startswith("https://api.openai.com")
    assert benchmark_provider_defaults("claude")["base_url"].startswith("https://api.anthropic.com")
    assert provider_supports_hosted_web_search("gemini") is True
    assert provider_supports_hosted_web_search("deepseek") is False


def test_gemini_static_model_choices_include_latest_and_preview_generations():
    models = provider_model_choices("gemini", api_key="")
    names = {item["name"] for item in models}
    groups = {item["name"]: item.get("group") for item in models}

    assert "gemini-2.5-pro" in names
    assert "gemini-pro-latest" in names
    assert "gemini-3-pro-preview" in names
    assert "gemini-3.1-pro-preview" in names
    assert groups["gemini-2.5-pro"] == "Estables"
    assert groups["gemini-pro-latest"] == "Latest"
    assert groups["gemini-3-pro-preview"] == "Preview"


def test_build_benchmark_payload_can_filter_selected_item_uids():
    class DummyRetriever:
        def collect_candidates(self, query: str):
            return [
                SearchCandidate(
                    query=query,
                    source_name="proveedor-a.co",
                    source_type="proveedor local",
                    url="https://proveedor-a.co/producto",
                    product_title="Producto de prueba",
                    snippet="Precio $ 10.000",
                    extracted_price=10000,
                    currency="COP",
                    vat_info="con_iva",
                    unit_basis="unidad",
                    short_note="Coincidencia aparente",
                )
            ]

    normalized_payload = {
        "module": "normalization",
        "summary": {"rows_total": 2},
        "rows": [
            {
                "normalized_index": 1,
                "item_uid": "item-1",
                "file_name": "demo.xlsx",
                "numero_item": "1",
                "nombre_descripcion": "Mouse USB",
                "descripcion_detallada_ficha_tecnica": "",
                "unidad_medida": "UNIDAD",
                "cantidad": 1,
                "valor_unitario": 1000,
                "tipo_valor_unitario": "sin_iva",
                "trace": {"headers_originales": {}},
            },
            {
                "normalized_index": 2,
                "item_uid": "item-2",
                "file_name": "demo.xlsx",
                "numero_item": "2",
                "nombre_descripcion": "Teclado USB",
                "descripcion_detallada_ficha_tecnica": "",
                "unidad_medida": "UNIDAD",
                "cantidad": 1,
                "valor_unitario": 2000,
                "tipo_valor_unitario": "con_iva",
                "trace": {"headers_originales": {}},
            },
        ],
    }

    payload = build_benchmark_payload(
        normalized_payload,
        retriever=DummyRetriever(),
        ai_runtime=None,
        selected_item_uids=["item-2"],
    )

    assert payload["summary"]["rows_total"] == 1
    assert [row["item_uid"] for row in payload["rows"]] == ["item-2"]
    assert payload["rows"][0]["benchmark_code"] == "BM0002"
    assert payload["prepared_rows"][0]["tipo_valor_referencia_entidad"] == "con_iva"
    assert payload["rows"][0]["tipo_valor_referencia_entidad"] == "con_iva"


def test_build_benchmark_payload_collects_candidates_for_non_hosted_ai(monkeypatch):
    class DummyRetriever:
        def collect_candidates(self, query: str):
            return [
                SearchCandidate(
                    query=query,
                    source_name="proveedor-a.co",
                    source_type="proveedor local",
                    url="https://proveedor-a.co/producto",
                    product_title="Producto de prueba",
                    snippet="Precio $ 12.345",
                    extracted_price=12345,
                    currency="COP",
                    vat_info="con_iva",
                    unit_basis="unidad",
                    short_note="Coincidencia aparente",
                )
            ]

    def fake_invoke(*, settings, system_prompt, user_payload):
        item = (user_payload.get("items") or [])[0]
        assert item.get("candidates")
        return SimpleNamespace(
            provider_name="mock-ai",
            model="mock-model",
            content='{"items":[{"item_uid":"item-1","benchmark_code":"BM0001","numero_item":"1","search_status":"matched","tipo_ficha":"abierta","marca_o_linea_detectada":null,"segmento_comercial_detectado":"industrial profesional","requisito_critico":"mock","senales_de_cierre":[],"estrategia_busqueda":"equivalente_industrial","lectura_comercial":"mock","compatibility_level":"equivalente","source_summary":"","observaciones":"mock","alerts":[],"risks":[],"missing_critical_data":[],"inconsistencies_detected":[],"confidence":0.8,"needs_human_review":false,"audit":{"decision_summary":"mock","decisive_signals":["mock"],"selection_reason":"mock","equivalence_note":"","rejected_interpretations":[],"unresolved_doubts":[],"market_scope":"local","search_terms_used":["mock"]},"sources":[{"source_name":"proveedor-a.co","source_type":"proveedor local","url":"https://proveedor-a.co/producto","product_title":"Producto de prueba","price_found":12345,"currency":"COP","vat_info":"con_iva","unit_basis":"unidad","package_basis":"unidad","compatibility":"equivalente","usable_for_pricing":true,"pricing_recommendation":"usar","rejection_reason":null,"is_marketplace":false,"is_international":false,"condition_note":"nuevo","presentation_note":"","short_note":"Coincidencia aparente"}]}],"global_notes":["mock"]}',
            metadata={},
        )

    monkeypatch.setattr(benchmark_service, "invoke_benchmark_ai_batch", fake_invoke)

    normalized_payload = {
        "module": "normalization",
        "summary": {"rows_total": 1},
        "rows": [
            {
                "normalized_index": 1,
                "item_uid": "item-1",
                "file_name": "demo.xlsx",
                "numero_item": "1",
                "nombre_descripcion": "Mouse USB",
                "descripcion_detallada_ficha_tecnica": "",
                "unidad_medida": "UNIDAD",
                "cantidad": 1,
                "valor_unitario": 1000,
                "tipo_valor_unitario": "sin_iva",
                "trace": {"headers_originales": {}},
            }
        ],
    }

    payload = build_benchmark_payload(
        normalized_payload,
        retriever=DummyRetriever(),
        ai_runtime={"available": True, "provider": "deepseek", "api_key": "mock", "model": "mock", "base_url": "https://mock.local"},
        config=BenchmarkConfig(ai_batch_size=20),
    )

    assert payload["summary"]["rows_with_cost"] == 1
    assert payload["rows"][0]["costo_unitario_mercado"] == 12345
    assert payload["batch_runs"][0]["raw_response_text"]
    assert '"item_uid":"item-1"' in payload["batch_runs"][0]["raw_response_text"]
    assert payload["batch_runs"][0]["system_prompt"]
    assert payload["batch_runs"][0]["request_payload"]["items"][0]["item_uid"] == "item-1"
    assert '"item_uid": "item-1"' in payload["batch_runs"][0]["request_payload_text"]


def test_build_ai_batch_item_for_hosted_search_is_lean():
    prepared = {
        "item_uid": "item-1",
        "benchmark_code": "BM0001",
        "benchmark_index": 1,
        "numero_item": "1",
        "descripcion": "Guantes de nitrilo",
        "search_description": "Guantes de nitrilo. Ficha técnica: caja x 100. Unidad: CAJA",
        "ficha_tecnica": "Caja x 100",
        "unidad_medida": "CAJA",
        "cantidad": 1,
        "precio_referencia_entidad": 35000,
        "tipo_valor_referencia_entidad": "sin_iva",
        "benchmark_mode": "moderado",
        "search_queries": ["guantes de nitrilo colombia precio"],
    }
    candidates = [
        SearchCandidate(
            query="q",
            source_name="proveedor-a.co",
            source_type="proveedor local",
            url="https://proveedor-a.co/guantes",
            product_title="Guantes de nitrilo caja x 100",
            snippet="Precio $ 35.000",
            extracted_price=35000,
            currency="COP",
            vat_info="con_iva",
            unit_basis="caja",
            short_note="coincidencia",
        )
    ]

    hosted = _build_ai_batch_item(prepared, candidates=candidates, hosted_search=True, audit_level="normal")

    assert "candidates" not in hosted
    assert "search_queries" not in hosted
    assert "search_description" not in hosted
    assert hosted["tipo_valor_referencia_entidad"] == "sin_iva"
    assert hosted["descripcion"] == "Guantes de nitrilo"
    assert hosted["ficha_tecnica"] == "Caja x 100"

    deep_hosted = _build_ai_batch_item(prepared, candidates=candidates, hosted_search=True, audit_level="deep")
    assert deep_hosted["search_description"].startswith("Guantes de nitrilo")

    non_hosted = _build_ai_batch_item(prepared, candidates=candidates, hosted_search=False, audit_level="normal")
    assert len(non_hosted["candidates"]) == 1
    assert non_hosted["search_queries"] == ["guantes de nitrilo colombia precio"]
    assert non_hosted["tipo_valor_referencia_entidad"] == "sin_iva"


def test_build_ai_batch_item_includes_only_populated_normalization_context_fields():
    prepared = {
        "item_uid": "item-1",
        "benchmark_code": "BM0001",
        "benchmark_index": 1,
        "numero_item": "1",
        "descripcion": "Guantes de nitrilo",
        "search_description": "Guantes de nitrilo. Ficha técnica: caja x 100.",
        "ficha_tecnica": "",
        "unidad_medida": "",
        "cantidad": 1,
        "precio_referencia_entidad": None,
        "tipo_valor_referencia_entidad": "",
        "benchmark_mode": "moderado",
        "search_queries": ["guantes de nitrilo colombia precio"],
        "normalization_context": {
            "estado": "ready",
            "numero_lote": "",
            "nombre_descripcion": "Guantes de nitrilo",
            "cantidad": 1,
            "valor_unitario": 12000,
            "tipo_valor_unitario": "",
            "valor_total": None,
            "notas": [],
        },
    }

    hosted = _build_ai_batch_item(prepared, candidates=[], hosted_search=True, audit_level="normal")

    assert hosted["normalization_context"] == {
        "estado": "ready",
        "valor_unitario": 12000,
    }
    assert "ficha_tecnica" not in hosted
    assert "unidad_medida" not in hosted
    assert "precio_referencia_entidad" not in hosted
    assert "tipo_valor_referencia_entidad" not in hosted


def test_resolve_item_benchmark_keeps_ai_returned_sources():
    prepared = {
        "benchmark_index": 1,
        "benchmark_code": "BM0001",
        "normalized_index": 1,
        "item_uid": "item-1",
        "file_name": "demo.xlsx",
        "numero_lote": "",
        "numero_item": "1",
        "descripcion": "Guantes de nitrilo",
        "search_description": "Guantes de nitrilo. Ficha técnica: caja x 100. Unidad: CAJA",
        "unidad_medida": "CAJA",
        "cantidad": 1,
        "precio_referencia_entidad": 35000,
        "tipo_valor_referencia_entidad": "sin_iva",
        "benchmark_mode": "moderado",
    }

    ai_result = {
        "item_uid": "item-1",
        "benchmark_code": "BM0001",
        "search_status": "matched",
        "compatibility_level": "equivalente",
        "chosen_source_index": 0,
        "costo_unitario_mercado": 32500,
        "currency": "COP",
        "vat_info": "con_iva",
        "viabilidad": "viable",
        "source_summary": "",
        "observaciones": "Referencia equivalente.",
        "confidence": 0.82,
        "needs_human_review": False,
        "audit": {
            "decision_summary": "Se eligió la mejor fuente local.",
            "equivalence_note": "Caja x 100 compatible",
            "market_scope": "local",
        },
        "sources": [
            {
                "source_name": "proveedor-a.co",
                "source_type": "proveedor local",
                "url": "https://proveedor-a.co/guantes",
                "product_title": "Guantes de nitrilo caja x 100",
                "price_found": 32500,
                "currency": "COP",
                "vat_info": "con_iva",
                "unit_basis": "caja x 100",
                "compatibility": "equivalente",
                "short_note": "Proveedor local",
            }
        ],
        "ai_used": True,
    }

    resolved = _resolve_item_benchmark(
        prepared,
        candidates=[],
        ai_result=ai_result,
        ai_error=None,
        config=BenchmarkConfig(),
        batch_index=1,
        batch_size=1,
    )

    assert len(resolved["sources"]) == 1
    assert resolved["tipo_valor_referencia_entidad"] == "sin_iva"
    assert resolved["vat_info"] == "con_iva"
    assert resolved["sources"][0]["source_name"] == "proveedor-a.co"
    assert resolved["source_summary"] == "proveedor-a.co"
    assert resolved["trace"]["ai_used"] is True


def test_resolve_item_benchmark_prefers_best_pricing_source_from_ai_schema():
    prepared = {
        "benchmark_index": 1,
        "benchmark_code": "BM0001",
        "normalized_index": 1,
        "item_uid": "item-1",
        "file_name": "demo.xlsx",
        "numero_lote": "",
        "numero_item": "1",
        "descripcion": "Cortadora profesional",
        "search_description": "Cortadora profesional 600W",
        "unidad_medida": "UND",
        "cantidad": 2,
        "precio_referencia_entidad": 500000,
        "tipo_valor_referencia_entidad": "sin_iva",
        "benchmark_mode": "moderado",
    }
    ai_result = {
        "item_uid": "item-1",
        "benchmark_code": "BM0001",
        "numero_item": "1",
        "search_status": "matched",
        "tipo_ficha": "cerrada_modelo",
        "marca_o_linea_detectada": "Uyustools",
        "segmento_comercial_detectado": "industrial profesional",
        "requisito_critico": "cortadora 600W con disco 7 pulgadas",
        "senales_de_cierre": ["potencia exacta", "diametro del disco"],
        "estrategia_busqueda": "equivalente_controlado",
        "lectura_comercial": "herramienta profesional",
        "compatibility_level": "exacto",
        "source_summary": "",
        "observaciones": "Coincidencia tecnica fuerte.",
        "alerts": [],
        "risks": [],
        "missing_critical_data": [],
        "inconsistencies_detected": [],
        "confidence": 0.91,
        "needs_human_review": False,
        "audit": {
            "decision_summary": "Se privilegio la referencia exacta.",
            "decisive_signals": ["misma potencia", "misma presentacion"],
            "selection_reason": "Mejor coincidencia tecnica.",
            "equivalence_note": "",
            "rejected_interpretations": [],
            "unresolved_doubts": [],
            "market_scope": "local",
            "search_terms_used": ["cortadora 600w disco 7"],
        },
        "sources": [
            {
                "source_name": "proveedor-premium.co",
                "source_type": "proveedor local",
                "url": "https://proveedor-premium.co/cortadora",
                "product_title": "Cortadora profesional 600W disco 7",
                "price_found": 420000,
                "currency": "COP",
                "vat_info": "con_iva",
                "unit_basis": "unidad",
                "package_basis": "unidad",
                "compatibility": "exacto",
                "usable_for_pricing": True,
                "pricing_recommendation": "usar",
                "rejection_reason": None,
                "is_marketplace": False,
                "is_international": False,
                "condition_note": "nuevo",
                "presentation_note": "",
                "short_note": "Ficha exacta",
            },
            {
                "source_name": "marketplace-co",
                "source_type": "marketplace",
                "url": "https://marketplace.co/cortadora",
                "product_title": "Cortadora similar 650W",
                "price_found": 310000,
                "currency": "COP",
                "vat_info": "no_visible",
                "unit_basis": "unidad",
                "package_basis": "unidad",
                "compatibility": "aproximado",
                "usable_for_pricing": True,
                "pricing_recommendation": "usar_con_reserva",
                "rejection_reason": None,
                "is_marketplace": True,
                "is_international": False,
                "condition_note": "nuevo",
                "presentation_note": "",
                "short_note": "Mas barato pero no exacto",
            },
        ],
    }

    resolved = _resolve_item_benchmark(
        prepared,
        candidates=[],
        ai_result=ai_result,
        ai_error=None,
        config=BenchmarkConfig(),
        batch_index=1,
        batch_size=1,
    )

    assert resolved["costo_unitario_base"] == 420000
    assert resolved["costo_unitario_mercado"] == 420000
    assert resolved["costo_total_mercado"] == 840000
    assert resolved["source_summary"] == "proveedor-premium.co"
    assert resolved["vat_info"] == "con_iva"
    assert resolved["viabilidad"] == "apretado"
    assert resolved["trace"]["chosen_source_index"] == 0


def test_resolve_item_benchmark_converts_usd_and_applies_import_markup(monkeypatch):
    monkeypatch.setattr(
        benchmark_service,
        "_cached_fx_summary",
        lambda target_currency: {
            "target_currency": target_currency,
            "usd_to_target": "4000",
            "eur_to_target": "4400",
        },
    )
    prepared = {
        "benchmark_index": 1,
        "benchmark_code": "BM0001",
        "normalized_index": 1,
        "item_uid": "item-1",
        "file_name": "demo.xlsx",
        "numero_lote": "",
        "numero_item": "1",
        "descripcion": "Equipo Robinair",
        "search_description": "Equipo Robinair HVAC",
        "unidad_medida": "UND",
        "cantidad": 1,
        "precio_referencia_entidad": 600000,
        "tipo_valor_referencia_entidad": "sin_iva",
        "benchmark_mode": "moderado",
    }
    ai_result = {
        "item_uid": "item-1",
        "benchmark_code": "BM0001",
        "search_status": "matched",
        "compatibility_level": "exacto",
        "source_summary": "",
        "observaciones": "Fuente internacional valida.",
        "confidence": 0.84,
        "needs_human_review": False,
        "audit": {"market_scope": "internacional", "search_terms_used": ["robinair"]},
        "sources": [
            {
                "source_name": "amazon.com",
                "source_type": "ecommerce",
                "url": "https://amazon.com/robinair",
                "product_title": "Robinair recovery machine",
                "price_found": 100,
                "currency": "USD",
                "vat_info": "no_visible",
                "unit_basis": "unidad",
                "package_basis": "unidad",
                "compatibility": "exacto",
                "usable_for_pricing": True,
                "pricing_recommendation": "usar",
                "rejection_reason": None,
                "is_marketplace": False,
                "is_international": True,
                "condition_note": "nuevo",
                "presentation_note": "",
                "short_note": "Disponible para compra",
            }
        ],
    }

    resolved = _resolve_item_benchmark(
        prepared,
        candidates=[],
        ai_result=ai_result,
        ai_error=None,
        config=BenchmarkConfig(import_markup_percent=30, allow_international_refs=True),
        batch_index=1,
        batch_size=1,
    )

    assert resolved["costo_unitario_base"] == 400000
    assert resolved["costo_unitario_mercado"] == 520000
    assert resolved["ajuste_importacion_pct"] == 30
    assert resolved["trace"]["market_scope"] == "internacional_ajustado"
    assert resolved["viabilidad"] == "apretado"


def test_resolve_item_benchmark_marks_review_when_sources_are_not_usable():
    prepared = {
        "benchmark_index": 1,
        "benchmark_code": "BM0001",
        "normalized_index": 1,
        "item_uid": "item-1",
        "file_name": "demo.xlsx",
        "numero_lote": "",
        "numero_item": "1",
        "descripcion": "Herramienta ambigua",
        "search_description": "Herramienta ambigua",
        "unidad_medida": "UND",
        "cantidad": 1,
        "precio_referencia_entidad": 100000,
        "tipo_valor_referencia_entidad": "sin_iva",
        "benchmark_mode": "moderado",
    }
    ai_result = {
        "item_uid": "item-1",
        "benchmark_code": "BM0001",
        "search_status": "partial",
        "compatibility_level": "aproximado",
        "source_summary": "",
        "observaciones": "",
        "confidence": 0.41,
        "needs_human_review": True,
        "audit": {"market_scope": "local", "search_terms_used": ["herramienta"]},
        "sources": [
            {
                "source_name": "marketplace",
                "source_type": "marketplace",
                "url": "https://mercado.example/herramienta",
                "product_title": "Herramienta usada",
                "price_found": 50000,
                "currency": "COP",
                "vat_info": "no_visible",
                "unit_basis": "unidad",
                "package_basis": "unidad",
                "compatibility": "aproximado",
                "usable_for_pricing": False,
                "pricing_recommendation": "no_usar",
                "rejection_reason": "Producto usado y ambiguo",
                "is_marketplace": True,
                "is_international": False,
                "condition_note": "usado",
                "presentation_note": "",
                "short_note": "No utilizable",
            }
        ],
    }

    resolved = _resolve_item_benchmark(
        prepared,
        candidates=[],
        ai_result=ai_result,
        ai_error=None,
        config=BenchmarkConfig(),
        batch_index=1,
        batch_size=1,
    )

    assert resolved["costo_unitario_mercado"] is None
    assert resolved["needs_human_review"] is True
    assert "No se encontro una referencia" in resolved["observaciones"]


def test_build_benchmark_payload_hosted_search_rescues_with_candidates_when_ai_sources_are_not_usable(monkeypatch):
    class DummyRetriever:
        def collect_candidates(self, query: str):
            return [
                SearchCandidate(
                    query=query,
                    source_name="proveedor-a.co",
                    source_type="proveedor local",
                    url="https://proveedor-a.co/guantes",
                    product_title="Guantes de nitrilo caja x 100",
                    snippet="Precio $ 22.900",
                    extracted_price=22900,
                    currency="COP",
                    vat_info="con_iva",
                    unit_basis="caja x 100",
                    short_note="Proveedor local con precio visible",
                )
            ]

    def fake_invoke(*, settings, system_prompt, user_payload):
        return SimpleNamespace(
            provider_name="mock-gemini",
            model="mock-model",
            content='{"items":[{"item_uid":"item-1","benchmark_code":"BM0001","numero_item":"1","search_status":"inconclusive","tipo_ficha":"abierta","marca_o_linea_detectada":null,"segmento_comercial_detectado":"generico industrial","requisito_critico":"caja x 100","senales_de_cierre":[],"estrategia_busqueda":"equivalente_industrial","lectura_comercial":"consumible industrial","compatibility_level":"sin_match","source_summary":"","observaciones":"La IA no logro validar una referencia utilizable.","alerts":[],"risks":[],"missing_critical_data":[],"inconsistencies_detected":[],"confidence":0.21,"needs_human_review":true,"audit":{"decision_summary":"mock","decisive_signals":[],"selection_reason":"mock","equivalence_note":"","rejected_interpretations":[],"unresolved_doubts":[],"market_scope":"local","search_terms_used":["mock"]},"sources":[{"source_name":"Mercado Libre","source_type":"marketplace","url":"","product_title":"","price_found":null,"currency":"COP","vat_info":"no_visible","unit_basis":"unidad","package_basis":"unidad","compatibility":"sin_match","usable_for_pricing":false,"pricing_recommendation":"no_usar","rejection_reason":"Sin evidencia completa","is_marketplace":true,"is_international":false,"condition_note":"no_claro","presentation_note":"","short_note":"Fuente sin datos completos"}]}],"global_notes":["mock"]}',
            metadata={},
        )

    monkeypatch.setattr(benchmark_service, "invoke_benchmark_ai_batch", fake_invoke)

    normalized_payload = {
        "module": "normalization",
        "summary": {"rows_total": 1},
        "rows": [
            {
                "normalized_index": 1,
                "item_uid": "item-1",
                "file_name": "demo.xlsx",
                "numero_item": "1",
                "nombre_descripcion": "Guantes de nitrilo",
                "descripcion_detallada_ficha_tecnica": "Caja x 100",
                "unidad_medida": "CAJA",
                "cantidad": 1,
                "valor_unitario": 30000,
                "tipo_valor_unitario": "sin_iva",
                "trace": {"headers_originales": {}},
            }
        ],
    }

    payload = build_benchmark_payload(
        normalized_payload,
        retriever=DummyRetriever(),
        ai_runtime={"available": True, "provider": "gemini", "api_key": "mock", "model": "mock", "base_url": "https://mock.local"},
        config=BenchmarkConfig(ai_batch_size=6),
    )

    row = payload["rows"][0]
    assert row["costo_unitario_mercado"] == 22900
    assert row["search_status"] in {"partial", "matched"}
    assert row["compatibility_level"] == "aproximado"
    assert row["sources_usable_count"] >= 1
    assert row["trace"]["source_rescue_used"] is True
    assert payload["summary"]["rows_with_cost"] == 1
    assert payload["summary"]["rescued_rows"] == 1


def test_build_benchmark_payload_hosted_search_can_use_legacy_market_references_without_rescue(monkeypatch):
    class DummyRetriever:
        def collect_candidates(self, query: str):
            return [
                SearchCandidate(
                    query=query,
                    source_name="proveedor-a.co",
                    source_type="proveedor local",
                    url="https://proveedor-a.co/teclado",
                    product_title="Teclado USB basico",
                    snippet="Precio $ 39.900",
                    extracted_price=39900,
                    currency="COP",
                    vat_info="con_iva",
                    unit_basis="unidad",
                    short_note="Proveedor local con precio visible",
                )
            ]

    def fake_invoke(*, settings, system_prompt, user_payload):
        return SimpleNamespace(
            provider_name="mock-gemini",
            model="mock-model",
            content='{"items":[{"item_uid":"item-1","benchmark_code":"BM0001","numero_item":"1","technical_evaluation":"Teclado USB de oficina con coincidencia comercial fuerte.","market_references":[{"store":"Amazon","link":"https://amazon.com/teclado-usb","title":"Teclado USB Logitech K120","brand":"Logitech","model":"K120","price":45000,"currency":"COP","vat_included":false,"availability":true,"technical_match":"equivalente","confidence_score":0.81,"observation":"Publicacion nueva y disponible"}]}],"global_notes":["mock"]}',
            metadata={},
        )

    monkeypatch.setattr(benchmark_service, "invoke_benchmark_ai_batch", fake_invoke)

    normalized_payload = {
        "module": "normalization",
        "summary": {"rows_total": 1},
        "rows": [
            {
                "normalized_index": 1,
                "item_uid": "item-1",
                "file_name": "demo.xlsx",
                "numero_item": "1",
                "nombre_descripcion": "Teclado USB",
                "descripcion_detallada_ficha_tecnica": "Teclado de oficina",
                "unidad_medida": "UND",
                "cantidad": 1,
                "valor_unitario": 50000,
                "tipo_valor_unitario": "con_iva",
                "trace": {"headers_originales": {}},
            }
        ],
    }

    payload = build_benchmark_payload(
        normalized_payload,
        retriever=DummyRetriever(),
        ai_runtime={"available": True, "provider": "gemini", "api_key": "mock", "model": "mock", "base_url": "https://mock.local"},
        config=BenchmarkConfig(ai_batch_size=6),
    )

    row = payload["rows"][0]
    assert row["costo_unitario_mercado"] == 45000
    assert row["search_status"] == "matched"
    assert row["compatibility_level"] == "equivalente"
    assert row["trace"]["source_rescue_used"] is False
    assert row["sources_usable_count"] >= 1


def test_resolve_item_benchmark_discards_zero_prices_from_ai_sources():
    prepared = {
        "benchmark_index": 1,
        "benchmark_code": "BM0001",
        "normalized_index": 1,
        "item_uid": "item-1",
        "file_name": "demo.xlsx",
        "numero_lote": "",
        "numero_item": "1",
        "descripcion": "Blanco de oro para sputter",
        "search_description": "Blanco de oro para sputter",
        "unidad_medida": "UND",
        "cantidad": 1,
        "precio_referencia_entidad": 5300000,
        "precio_referencia_unit": 5300000,
        "precio_referencia_total": 5300000,
        "tipo_valor_referencia_entidad": "sin_iva",
        "benchmark_mode": "moderado",
        "trace": {},
    }
    ai_result = {
        "item_uid": "item-1",
        "benchmark_code": "BM0001",
        "search_status": "matched",
        "compatibility_level": "exacto",
        "costo_unitario_mercado": 0,
        "source_summary": "Proveedor exacto",
        "observaciones": "",
        "confidence": 0.91,
        "needs_human_review": False,
        "audit": {"market_scope": "local", "search_terms_used": ["quorum q300td"]},
        "sources": [
            {
                "source_name": "Proveedor A",
                "source_type": "proveedor local",
                "url": "https://proveedor.example/blanco-oro",
                "product_title": "Blanco de Oro Quorum Q300TD",
                "price_found": 0,
                "currency": "COP",
                "vat_info": "no_visible",
                "unit_basis": "unidad",
                "package_basis": "unidad",
                "compatibility": "exacto",
                "usable_for_pricing": True,
                "pricing_recommendation": "usar",
                "rejection_reason": None,
                "is_marketplace": False,
                "is_international": False,
                "condition_note": "nuevo",
                "presentation_note": "",
                "short_note": "Precio no visible realmente",
            }
        ],
    }

    resolved = _resolve_item_benchmark(
        prepared,
        candidates=[],
        ai_result=ai_result,
        ai_error=None,
        config=BenchmarkConfig(),
        batch_index=1,
        batch_size=1,
    )

    assert resolved["costo_unitario_mercado"] is None
    assert resolved["sources_usable_count"] == 0
    assert resolved["needs_human_review"] is True
    assert "No se encontro una referencia" in resolved["observaciones"]


def test_build_benchmark_payload_hosted_search_splits_timeout_batches_and_recovers(monkeypatch):
    def fake_invoke(*, settings, system_prompt, user_payload):
        if len(user_payload["items"]) > 1:
            raise RuntimeError("The read operation timed out")
        item = user_payload["items"][0]
        return SimpleNamespace(
            provider_name="mock-gemini",
            model="mock-model",
            content=json.dumps(
                {
                    "items": [
                        {
                            "item_uid": item["item_uid"],
                            "benchmark_code": item["benchmark_code"],
                            "numero_item": item["numero_item"],
                            "search_status": "matched",
                            "compatibility_level": "equivalente",
                            "source_summary": "Proveedor validado",
                            "observaciones": "Respuesta individual tras retry.",
                            "confidence": 0.77,
                            "needs_human_review": False,
                            "audit": {"market_scope": "local", "search_terms_used": ["mock"]},
                            "sources": [
                                {
                                    "source_name": "Proveedor A",
                                    "source_type": "proveedor local",
                                    "url": f"https://proveedor.example/{item['benchmark_code']}",
                                    "product_title": item["descripcion"],
                                    "price_found": 42000,
                                    "currency": "COP",
                                    "vat_info": "no_visible",
                                    "unit_basis": "unidad",
                                    "package_basis": "unidad",
                                    "compatibility": "equivalente",
                                    "usable_for_pricing": True,
                                    "pricing_recommendation": "usar",
                                    "rejection_reason": None,
                                    "is_marketplace": False,
                                    "is_international": False,
                                    "condition_note": "nuevo",
                                    "presentation_note": "",
                                    "short_note": "Coincidencia razonable",
                                }
                            ],
                        }
                    ],
                    "global_notes": [],
                },
                ensure_ascii=False,
            ),
            metadata={},
        )

    monkeypatch.setattr(benchmark_service, "invoke_benchmark_ai_batch", fake_invoke)

    normalized_payload = {
        "module": "normalization",
        "summary": {"rows_total": 2},
        "rows": [
            {
                "normalized_index": 1,
                "item_uid": "item-1",
                "file_name": "demo.xlsx",
                "numero_item": "1",
                "nombre_descripcion": "Equipo largo de iluminación profesional con descripción extensa",
                "descripcion_detallada_ficha_tecnica": "Cuerpo en aluminio, control DMX, potencia alta y accesorios incluidos",
                "unidad_medida": "UND",
                "cantidad": 1,
                "valor_unitario": 50000,
                "tipo_valor_unitario": "con_iva",
                "trace": {"headers_originales": {}},
            },
            {
                "normalized_index": 2,
                "item_uid": "item-2",
                "file_name": "demo.xlsx",
                "numero_item": "2",
                "nombre_descripcion": "Segundo equipo largo de iluminación profesional con descripción extensa",
                "descripcion_detallada_ficha_tecnica": "Cuerpo en aluminio, control DMX, potencia alta y accesorios incluidos",
                "unidad_medida": "UND",
                "cantidad": 1,
                "valor_unitario": 60000,
                "tipo_valor_unitario": "con_iva",
                "trace": {"headers_originales": {}},
            },
        ],
    }

    payload = build_benchmark_payload(
        normalized_payload,
        ai_runtime={"available": True, "provider": "gemini", "api_key": "mock", "model": "mock", "base_url": "https://mock.local"},
        config=BenchmarkConfig(hosted_search_batch_size=4),
    )

    assert payload["summary"]["rows_with_cost"] == 2
    assert any("sublotes por timeout" in note for note in payload["summary"]["global_notes"])
    assert any(run["status"] == "split_retry" for run in payload["batch_runs"])
