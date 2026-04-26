import json
import time
from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from openpyxl import load_workbook
from pypdf import PdfReader, PdfWriter

import docpipe.web.app as web_app_module
from docpipe.benchmark import service as benchmark_service
from docpipe.benchmark.service import SearchCandidate, build_benchmark_payload
from docpipe.budget_study.service import build_budget_study_payload
from docpipe.web.app import (
    _benchmark_batch_size,
    _build_ai_runtime,
    _build_benchmark_config,
    _merge_benchmark_payloads,
    _decide_pdf_escalation,
    _describe_policy_delta,
    _disabled_ai_runtime,
    _explain_deterministic_shortfall,
    _is_result_inadequate_for_ai_rescue,
    _processing_quality_score,
    _public_ai_runtime,
    _resolve_document_engine,
    _run_full_ai_extraction_fallback,
    _should_compare_excel_against_deterministic,
)
from docpipe.web.ai_settings_store import AISettingsStore
from docpipe.web.exporter import export_final_tables_to_excel, export_payload_to_excel
from docpipe.web.lab_log_store import LabPrecedentStore
from docpipe.web.lab_ui import render_lab_page
from docpipe.web.number_format_store import NumberFormatStore
from docpipe.web.project_store import ProjectStore
from docpipe.web.project_runtime_state_store import ProjectRuntimeStateStore
from docpipe.web.user_ui import render_user_page
from docpipe.web.runtime_store import ResultStore
from docpipe.web.agent_ui import render_agent_page
from docpipe.web.user_settings_store import UserSettingsStore
from docpipe.web.user_ui import render_user_page


def _sample_batch_payload() -> dict:
    return {
        "batch_summary": {
            "files_processed": 1,
            "entities_extracted": 1,
            "warnings_count": 0,
        },
        "results": [
            {
                "file_name": "demo.xlsx",
                "uploaded_file_name": "demo.xlsx",
                "processing_summary": {
                    "entities_extracted": 1,
                    "structured_rows_detected": 2,
                    "warnings_count": 0,
                },
                "acceptance_summary": {"overall_status": "accepted"},
                "extracted_entities": [
                    {
                        "entity_index": 1,
                        "classification": "usable_full",
                        "resolution_metadata": {"confidence": 0.95},
                        "source": {
                            "sheet_name": "Hoja1",
                            "row": 5,
                            "headers": {"descripcion": "Descripcion", "precio_unitario": "Valor Unitario"},
                            "columns": {"descripcion": "B", "precio_unitario": "D"},
                        },
                        "raw_original_columns": {
                            "Descripcion": "Mouse",
                            "Valor Unitario": "1000",
                        },
                        "acceptance": {"reasons": []},
                        "validation": {"warnings": []},
                    }
                ],
                "structured_rows": [
                    {
                        "row_index": 4,
                        "row_role": "group_header",
                        "linked_entity_index": None,
                        "source": {"sheet_name": "Hoja1", "range": "B4:D4"},
                        "raw_data": {"descripcion": "Perifericos"},
                        "notes": ["Detected as structural title/group row"],
                    }
                ],
            }
        ],
    }


def _sample_normalized_payload() -> dict:
    return {
        "module": "normalization",
        "summary": {"rows_total": 1, "ready_rows": 1, "review_rows": 0},
        "rows": [{"normalized_index": 1, "nombre_descripcion": "Mouse", "valor_unitario": "1000"}],
        "display_rows": [{"normalized_index": 1, "nombre_descripcion": "Mouse", "valor_unitario": "1.000"}],
    }


def _sample_budget_payload() -> dict:
    return {
        "module": "budget_study",
        "summary": {"rows_total": 1, "rows_with_reference": 1, "review_rows": 0},
        "rows": [{"row_index": 1, "descripcion": "Mouse", "precio_referencia": "1000"}],
        "display_rows": [{"row_index": 1, "descripcion": "Mouse", "precio_referencia": "1.000"}],
    }


def _sample_benchmark_normalized_payload() -> dict:
    return {
        "module": "normalization",
        "summary": {"rows_total": 1, "ready_rows": 1, "review_rows": 0, "files_processed": 1},
        "rows": [
            {
                "normalized_index": 1,
                "file_name": "demo.xlsx",
                "numero_lote": "A",
                "numero_item": "1",
                "nombre_descripcion": "Mouse USB",
                "descripcion_detallada_ficha_tecnica": "Mouse USB óptico",
                "unidad_medida": "UNIDAD",
                "cantidad": 2,
                "valor_unitario": 5000,
                "trace": {"headers_originales": {}},
            }
        ],
    }


def test_result_store_saves_and_lists_named_payload(tmp_path):
    store = ResultStore(tmp_path)
    summary = store.save(
        name="Prueba toner",
        payload=_sample_batch_payload(),
        normalized_payload=_sample_normalized_payload(),
        benchmark_payload={"module": "benchmark", "rows": []},
        budget_study_payload=_sample_budget_payload(),
    )

    assert summary["name"] == "Prueba toner"
    assert summary["files_processed"] == 1
    assert summary["has_normalized_payload"] is True
    assert summary["has_benchmark_payload"] is True
    assert summary["has_budget_study_payload"] is True

    listed = store.list_saved()
    assert len(listed) == 1
    assert listed[0]["run_id"] == summary["run_id"]

    loaded = store.load(summary["run_id"])
    assert loaded["payload"]["results"][0]["file_name"] == "demo.xlsx"
    assert loaded["normalized_payload"]["module"] == "normalization"
    assert loaded["benchmark_payload"]["module"] == "benchmark"
    assert loaded["budget_study_payload"]["module"] == "budget_study"


def test_benchmark_payload_builds_costs_and_feeds_budget_study():
    class DummyRetriever:
        def collect_candidates(self, query: str):
            return [
                SearchCandidate(
                    query=query,
                    source_name="proveedor-a.co",
                    source_type="proveedor local",
                    url="https://proveedor-a.co/mouse",
                    product_title="Mouse USB óptico",
                    snippet="Mouse USB óptico con precio visible",
                    extracted_price=4200,
                    currency="COP",
                    vat_info="con_iva",
                    unit_basis="unidad",
                    short_note="Coincidencia aparente",
                ),
                SearchCandidate(
                    query=query,
                    source_name="marketplace-b.co",
                    source_type="marketplace",
                    url="https://marketplace-b.co/mouse",
                    product_title="Mouse USB básico",
                    snippet="Mouse USB básico con precio visible",
                    extracted_price=5100,
                    currency="COP",
                    vat_info="no_visible",
                    unit_basis="unidad",
                    short_note="Coincidencia alternativa",
                ),
            ]

    normalized_payload = _sample_benchmark_normalized_payload()
    benchmark_payload = build_benchmark_payload(normalized_payload, retriever=DummyRetriever(), ai_runtime=None)

    assert benchmark_payload["module"] == "benchmark"
    assert benchmark_payload["summary"]["rows_with_cost"] == 1
    assert benchmark_payload["rows"][0]["costo_unitario_mercado"] == 4200
    assert benchmark_payload["rows"][0]["needs_human_review"] is True

    budget_payload = build_budget_study_payload(normalized_payload, benchmark_payload=benchmark_payload)
    assert budget_payload["benchmark_enabled"] is True
    assert budget_payload["summary"]["rows_with_market_cost"] == 1
    assert budget_payload["rows"][0]["costo_unit"] == 4200
    assert budget_payload["rows"][0]["costo_total"] == 8400


def test_benchmark_batch_size_is_capped_to_twenty():
    config = _build_benchmark_config({"benchmark_settings": {"ai_batch_size": 99}})
    assert config.ai_batch_size == 20
    assert _benchmark_batch_size({"benchmark_settings": {"ai_batch_size": 99}}) == 20


def test_merge_benchmark_payloads_keeps_pending_rows_out_of_review_counts():
    normalized_payload = {
        "rows": [
            {"item_uid": "a", "nombre_descripcion": "Mouse", "descripcion_detallada_ficha_tecnica": "", "unidad_medida": "UND", "cantidad": 1, "valor_unitario": 1000},
            {"item_uid": "b", "nombre_descripcion": "Teclado", "descripcion_detallada_ficha_tecnica": "", "unidad_medida": "UND", "cantidad": 1, "valor_unitario": 2000},
        ]
    }
    first_batch_payload = {
        "module": "benchmark",
        "version": "1.0",
        "benchmark_mode": "moderado",
        "columns": [],
        "prepared_rows": [
            {"benchmark_index": 1, "benchmark_code": "BM0001", "item_uid": "a", "descripcion": "Mouse", "unidad_medida": "UND", "cantidad": 1},
        ],
        "rows": [
            {
                "benchmark_index": 1,
                "benchmark_code": "BM0001",
                "item_uid": "a",
                "descripcion": "Mouse",
                "unidad_medida": "UND",
                "cantidad": 1,
                "costo_unitario_mercado": None,
                "needs_human_review": True,
                "compatibility_level": "sin_match",
                "search_status": "not_found",
                "source_summary": "Sin benchmark confiable",
                "observaciones": "No se encontró referencia utilizable.",
                "trace": {"search_status": "not_found"},
            }
        ],
        "summary": {
            "processed_rows": 1,
            "rows_total": 1,
            "global_notes": [],
        },
        "batch_runs": [{"batch_index": 1, "status": "ok"}],
    }
    merged = _merge_benchmark_payloads(
        None,
        first_batch_payload,
        normalized_payload,
        current_batch=1,
        total_batches=2,
        number_format={},
    )

    assert merged["summary"]["processed_rows"] == 1
    assert merged["summary"]["pending_rows"] == 1
    assert merged["summary"]["review_rows"] == 1
    assert merged["summary"]["no_match_rows"] == 1
    assert len(merged["status_rows"]) == 2
    pending = next(row for row in merged["status_rows"] if row["item_uid"] == "b")
    assert pending["benchmark_status"] == "pending"
    assert pending["observaciones"] == ""


def test_merge_benchmark_payloads_recomputes_diagnostic_summary_from_all_rows():
    normalized_payload = {
        "rows": [
            {"item_uid": "a", "nombre_descripcion": "Mouse", "descripcion_detallada_ficha_tecnica": "", "unidad_medida": "UND", "cantidad": 1, "valor_unitario": 1000},
            {"item_uid": "b", "nombre_descripcion": "Teclado", "descripcion_detallada_ficha_tecnica": "", "unidad_medida": "UND", "cantidad": 1, "valor_unitario": 2000},
        ]
    }
    existing_payload = {
        "module": "benchmark",
        "version": "1.0",
        "benchmark_mode": "moderado",
        "columns": [],
        "prepared_rows": [],
        "rows": [
            {
                "benchmark_index": 1,
                "benchmark_code": "BM0001",
                "item_uid": "a",
                "descripcion": "Mouse",
                "unidad_medida": "UND",
                "cantidad": 1,
                "costo_unitario_mercado": 25000,
                "needs_human_review": False,
                "compatibility_level": "equivalente",
                "search_status": "matched",
                "sources_count": 2,
                "sources_usable_count": 1,
                "trace": {"ai_used": True, "source_rescue_used": True, "ai_validation_error": "The read operation timed out"},
            }
        ],
        "summary": {"global_notes": []},
        "batch_runs": [{"batch_index": 1, "status": "ok"}],
    }
    batch_payload = {
        "module": "benchmark",
        "version": "1.0",
        "benchmark_mode": "moderado",
        "columns": [],
        "prepared_rows": [],
        "rows": [
            {
                "benchmark_index": 2,
                "benchmark_code": "BM0002",
                "item_uid": "b",
                "descripcion": "Teclado",
                "unidad_medida": "UND",
                "cantidad": 1,
                "costo_unitario_mercado": None,
                "needs_human_review": True,
                "compatibility_level": "sin_match",
                "search_status": "not_found",
                "sources_count": 1,
                "sources_usable_count": 0,
                "trace": {"ai_used": True, "source_rescue_used": False, "ai_validation_error": ""},
            }
        ],
        "summary": {"global_notes": []},
        "batch_runs": [{"batch_index": 2, "status": "ok"}],
    }

    merged = _merge_benchmark_payloads(
        existing_payload,
        batch_payload,
        normalized_payload,
        current_batch=2,
        total_batches=2,
        number_format={},
    )

    assert merged["summary"]["rows_with_cost"] == 1
    assert merged["summary"]["matched_rows"] == 1
    assert merged["summary"]["not_found_rows"] == 1
    assert merged["summary"]["timeout_rows"] == 1
    assert merged["summary"]["rows_with_usable_sources"] == 1
    assert merged["summary"]["rows_with_discarded_sources"] == 1
    assert merged["summary"]["rescued_rows"] == 1


def test_export_payload_to_excel_creates_workbook_with_data_and_structured_rows():
    content = export_payload_to_excel(_sample_batch_payload())
    workbook = load_workbook(filename=BytesIO(content), data_only=True, read_only=False)

    assert "resumen" in workbook.sheetnames
    assert any(name.startswith("data_") for name in workbook.sheetnames)
    assert any(name.startswith("rows_") for name in workbook.sheetnames)
    data_sheet = workbook[[name for name in workbook.sheetnames if name.startswith("data_")][0]]
    assert data_sheet["A2"].value == 1


def test_export_final_tables_to_excel_creates_only_final_entity_table():
    content = export_final_tables_to_excel(_sample_batch_payload())
    workbook = load_workbook(filename=BytesIO(content), data_only=True, read_only=False)

    assert workbook.sheetnames == ["demo.xlsx"]
    sheet = workbook["demo.xlsx"]
    assert sheet["A1"].value == "entity_index"
    assert sheet["B1"].value == "sheet_name"
    assert sheet["C1"].value == "row"
    assert sheet["D1"].value == "Descripcion"
    assert sheet["E1"].value == "Valor Unitario"
    assert sheet["D2"].value == "Mouse"


def test_normalization_template_route_downloads_workbook():
    client = TestClient(web_app_module.app)

    response = client.get("/api/normalize/template/excel")

    assert response.status_code == 200
    workbook = load_workbook(filename=BytesIO(response.content), data_only=True, read_only=False)
    assert "normalizacion_manual" in workbook.sheetnames
    assert "guia_campos" in workbook.sheetnames


def test_manual_normalization_upload_returns_normalized_payload():
    template = load_workbook(filename=BytesIO(web_app_module.export_normalization_template_workbook()))
    sheet = template["normalizacion_manual"]
    sheet.append(
        [
            "1",
            "L-01",
            "Interruptor sencillo",
            "10A color blanco",
            "UNIDAD",
            "4",
            "18000",
            "sin_iva",
            None,
            "72000",
            "manual.xlsx",
            "Manual",
            "3",
            "Carga manual",
        ]
    )
    buffer = BytesIO()
    template.save(buffer)
    buffer.seek(0)
    client = TestClient(web_app_module.app)

    response = client.post(
        "/api/normalize/manual",
        files={"file": ("manual.xlsx", buffer.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        data={"number_format": '{"decimal_separator": ",", "thousand_separator": ".", "null_label": "null"}'},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["module"] == "normalization"
    assert payload["summary"]["rows_total"] == 1
    assert payload["rows"][0]["trace"]["manual_upload"] is True


def test_normalize_current_route_uses_ai_measured_mode_when_requested(monkeypatch):
    captured: dict[str, object] = {}

    def _fake_normalize(payload, *, ai_provider=None, ai_mode="deterministic"):
        captured["ai_mode"] = ai_mode
        captured["provider_name"] = getattr(ai_provider, "provider_name", None)
        return {
            "module": "normalization",
            "summary": {"rows_total": 1, "ready_rows": 1, "review_rows": 0, "ai_assist": {"rows_adjusted": 1}},
            "rows": [{"normalized_index": 1, "nombre_descripcion": "Mouse", "valor_unitario": 1000, "estado": "ready", "notas": [], "trace": {}}],
        }

    class FakeProvider:
        provider_name = "fake-ai"

    monkeypatch.setattr(web_app_module, "normalize_extraction_payload", _fake_normalize)
    monkeypatch.setattr(web_app_module, "_build_ai_provider", lambda runtime: FakeProvider())
    client = TestClient(web_app_module.app)

    response = client.post(
        "/api/normalize/current",
        json={
            "payload": _sample_batch_payload(),
            "normalization_mode": "ai_measured",
            "ai_available": "true",
            "ai_manual": "true",
            "ai_auto": "true",
            "ai_provider": "deepseek",
            "ai_api_key": "test-key",
            "ai_model": "deepseek-chat",
            "ai_base_url": "https://api.deepseek.com",
        },
    )

    assert response.status_code == 200
    assert captured["ai_mode"] == "ai_measured"
    assert captured["provider_name"] == "fake-ai"
    assert response.json()["summary"]["ai_assist"]["rows_adjusted"] == 1


def test_project_store_creates_and_links_saved_runs(tmp_path):
    result_store = ResultStore(tmp_path / "runs")
    project_store = ProjectStore(tmp_path / "projects")

    project = project_store.create(name="Proyecto toner")
    saved = result_store.save(name="Corrida 1", payload=_sample_batch_payload())
    updated = project_store.attach_saved_run(project_id=project["project_id"], run_id=saved["run_id"])
    record = project_store.load(project["project_id"])

    assert updated["saved_runs"] == 1
    assert record["modules"]["extraction"]["saved_run_ids"] == [saved["run_id"]]


def test_project_store_autonames_from_source_and_avoids_duplicates(tmp_path):
    project_store = ProjectStore(tmp_path / "projects")

    first = project_store.create(source_name="E-SECTOR.pdf")
    second = project_store.create(source_name="E-SECTOR.pdf")

    assert first["name"] == "E-SECTOR"
    assert second["name"] == "E-SECTOR (2)"


def test_create_project_route_allows_empty_project():
    client = TestClient(web_app_module.app)

    response = client.post("/api/projects", json={"name": "Proyecto manual", "source_name": ""})

    assert response.status_code == 200
    payload = response.json()
    assert payload["name"].startswith("Proyecto manual")
    assert payload["source_files"] == 0


def test_create_project_route_initializes_benchmark_settings_from_user_defaults(monkeypatch, tmp_path):
    project_store = ProjectStore(tmp_path / "projects")
    runtime_store = ProjectRuntimeStateStore(tmp_path / "runtime")
    user_settings_store = UserSettingsStore(tmp_path / "settings" / "user_settings.json")
    user_settings_store.save(
        {
            "benchmark": {
                "provider": "gemini",
                "model": "gemini-3-flash-preview",
                "base_url": "https://generativelanguage.googleapis.com",
                "api_key": "secret-key",
                "allow_international_refs": True,
                "allow_marketplace": True,
                "ai_batch_size": 6,
            }
        }
    )

    monkeypatch.setattr(web_app_module, "PROJECT_STORE", project_store)
    monkeypatch.setattr(web_app_module, "PROJECT_RUNTIME_STORE", runtime_store)
    monkeypatch.setattr(web_app_module, "USER_SETTINGS_STORE", user_settings_store)
    client = TestClient(web_app_module.app)

    response = client.post("/api/projects", json={"name": "Proyecto con defaults", "source_name": ""})

    assert response.status_code == 200
    project = response.json()
    runtime = runtime_store.load(project["project_id"])
    assert runtime["benchmark_settings"]["provider"] == "gemini"
    assert runtime["benchmark_settings"]["model"] == "gemini-3-flash-preview"
    assert runtime["benchmark_settings"]["api_key"] == ""
    assert runtime["benchmark_settings"]["ai_batch_size"] == 6


def test_cancel_benchmark_route_marks_project_as_interrupted():
    client = TestClient(web_app_module.app)
    project = client.post("/api/projects", json={"name": "Proyecto benchmark"}).json()
    project_id = project["project_id"]
    web_app_module.PROJECT_RUNTIME_STORE.update(
        project_id,
        {
            "normalized_payload": _sample_normalized_payload(),
            "processing": {"status": "processing", "stage": "Benchmark", "detail": "Procesando lote 1 de 2.", "started_at": "2026-04-20T00:00:00+00:00"},
            "benchmark_job_token": "token-demo",
            "benchmark_cancel_requested": False,
        },
    )

    response = client.post(f"/api/projects/{project_id}/benchmark/cancel")

    assert response.status_code == 200
    payload = response.json()
    assert payload["processing"]["status"] == "ready"
    assert "interrumpido" in payload["processing"]["detail"].lower()


def test_ai_rescue_detection_flags_sparse_result():
    sparse_result = {
        "processing_summary": {
            "entities_extracted": 1,
            "usable_full_entities": 0,
            "usable_partial_entities": 1,
            "warnings_count": 9,
        },
        "acceptance_summary": {"overall_status": "partial_review"},
        "extracted_entities": [
            {
                "raw_data": {
                    "descripcion": "Set de herramientas",
                    "cantidad": 1,
                    "precio_unitario": None,
                    "precio_referencia": None,
                    "valor_total": None,
                }
            }
        ],
    }
    healthy_result = {
        "processing_summary": {
            "entities_extracted": 8,
            "usable_full_entities": 7,
            "usable_partial_entities": 1,
            "warnings_count": 1,
        },
        "acceptance_summary": {"overall_status": "accepted"},
        "extracted_entities": [
            {"raw_data": {"descripcion": f"Item {index}", "precio_unitario": 1000 + index}}
            for index in range(8)
        ],
    }

    assert _is_result_inadequate_for_ai_rescue(sparse_result) is True
    assert _is_result_inadequate_for_ai_rescue(healthy_result) is False
    assert _processing_quality_score(healthy_result) > _processing_quality_score(sparse_result)


def test_project_store_deletes_project_without_touching_saved_runs(tmp_path):
    result_store = ResultStore(tmp_path / "runs")
    project_store = ProjectStore(tmp_path / "projects")

    project = project_store.create(name="Proyecto temporal")
    saved = result_store.save(name="Corrida base", payload=_sample_batch_payload())
    project_store.attach_saved_run(project_id=project["project_id"], run_id=saved["run_id"])

    deleted = project_store.delete(project["project_id"])

    assert deleted["project_id"] == project["project_id"]
    assert result_store.load(saved["run_id"])["name"] == "Corrida base"


def test_ai_settings_store_persists_and_merges_values(tmp_path):
    store = AISettingsStore(tmp_path / "settings" / "ai.json")

    initial = store.load()
    assert initial["ai_provider"] == "deepseek"
    assert initial["ai_available"] is True
    assert initial["ai_auto"] is True
    assert initial["pdf_rescue"]["provider"] == "docling"
    assert initial["pdf_rescue"]["enabled"] is False

    saved = store.save(
        {
            "ai_available": True,
            "ai_manual": False,
            "ai_auto": True,
            "ai_provider": "deepseek",
            "ai_api_key": "secret-key",
            "pdf_rescue": {
                "enabled": True,
                "base_url": "http://docling.local:5001",
                "api_key": "docling-secret",
            },
        }
    )
    assert saved["ai_api_key"] == "secret-key"
    assert saved["pdf_rescue"]["base_url"] == "http://docling.local:5001"
    assert saved["pdf_rescue"]["api_key"] == "docling-secret"

    merged = store.save({"ai_model": "deepseek-chat"})
    assert merged["ai_api_key"] == "secret-key"
    assert merged["ai_model"] == "deepseek-chat"
    assert merged["pdf_rescue"]["base_url"] == "http://docling.local:5001"


def test_number_format_store_persists_and_merges_values(tmp_path):
    store = NumberFormatStore(tmp_path / "settings" / "number_format.json")

    initial = store.load()
    assert initial["decimal_separator"] == ","
    assert initial["thousand_separator"] == ""
    assert initial["hide_decimals"] is True

    saved = store.save(
        {
            "decimal_separator": ".",
            "thousand_separator": ",",
            "hide_decimals": False,
        }
    )
    assert saved["decimal_separator"] == "."
    assert saved["thousand_separator"] == ","
    assert saved["hide_decimals"] is False

    merged = store.save({"null_label": "vacío"})
    assert merged["decimal_separator"] == "."
    assert merged["null_label"] == "vacío"


def test_user_settings_store_persists_nested_sections(tmp_path):
    store = UserSettingsStore(tmp_path / "settings" / "user_settings.json")

    initial = store.load()
    assert initial["regional"]["currency"] == "COP"
    assert initial["regional"]["language"] == "es"
    assert initial["ai"]["ai_provider"] == "deepseek"
    assert initial["benchmark"]["model"] == "gemini-3-flash-preview"
    assert initial["pdf_rescue"]["provider"] == "docling"
    assert initial["pdf_rescue"]["enabled"] is False

    saved = store.save(
        {
            "regional": {
                "country": "Colombia",
                "city": "Medell?n",
                "currency": "COP",
            },
            "user": {
                "first_name": "Ana",
                "company": "CAF",
            },
            "pdf_rescue": {
                "enabled": True,
                "base_url": "http://127.0.0.1:5001",
                "api_key": "local-secret",
            },
        }
    )

    assert saved["regional"]["city"] == "Medell?n"
    assert saved["regional"]["timezone"] == "America/Bogota"
    assert saved["user"]["first_name"] == "Ana"
    assert saved["user"]["company"] == "CAF"
    assert saved["pdf_rescue"]["enabled"] is True
    assert saved["pdf_rescue"]["api_key"] == "local-secret"

    merged = store.save({"ai": {"ai_model": "deepseek-reasoner"}})
    assert merged["user"]["first_name"] == "Ana"
    assert merged["ai"]["ai_model"] == "deepseek-reasoner"
    assert merged["pdf_rescue"]["base_url"] == "http://127.0.0.1:5001"


def test_pdf_rescue_test_endpoint_checks_docling_without_exposing_secret(monkeypatch, tmp_path):
    user_store = UserSettingsStore(tmp_path / "settings" / "user_settings.json")
    monkeypatch.setattr(web_app_module, "USER_SETTINGS_STORE", user_store)

    class FakeDoclingAdapter:
        def __init__(self, settings):
            self.settings = settings

        def healthcheck(self):
            assert self.settings.enabled is True
            assert self.settings.api_key == "docling-secret"
            return {
                "ok": True,
                "status_code": 200,
                "base_url": "http://docling.local:5001/",
                "checked_path": "/openapi.json",
            }

    monkeypatch.setattr(web_app_module, "DoclingPdfAdapter", FakeDoclingAdapter)
    client = TestClient(web_app_module.app)

    response = client.post(
        "/api/pdf-rescue/test",
        json={
            "pdf_rescue": {
                "enabled": True,
                "provider": "docling",
                "base_url": "http://docling.local:5001",
                "api_key": "docling-secret",
            }
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["provider"] == "docling"
    assert payload["pdf_rescue"]["api_key"] == ""
    assert payload["pdf_rescue"]["api_key_configured"] is True


def test_build_ai_runtime_does_not_use_benchmark_gemini_for_pipeline(monkeypatch, tmp_path):
    ai_store = AISettingsStore(tmp_path / "settings" / "ai.json")
    user_store = UserSettingsStore(tmp_path / "settings" / "user_settings.json")
    ai_store.save(
        {
            "ai_available": True,
            "ai_provider": "deepseek",
            "ai_api_key": "",
            "ai_model": "deepseek-chat",
            "ai_base_url": "https://api.deepseek.com",
        }
    )
    user_store.save(
        {
            "benchmark": {
                "provider": "gemini",
                "api_key": "secret-gemini",
                "model": "gemini-3-flash-preview",
                "base_url": "https://generativelanguage.googleapis.com",
            }
        }
    )

    monkeypatch.setattr(web_app_module, "AI_SETTINGS_STORE", ai_store)
    monkeypatch.setattr(web_app_module, "USER_SETTINGS_STORE", user_store)

    runtime = _build_ai_runtime(
        ai_available="true",
        ai_manual="false",
        ai_auto="true",
        ai_provider="deepseek",
        ai_api_key="",
        ai_model="",
        ai_base_url="",
    )

    assert runtime["available"] is False
    assert runtime["provider"] == "deepseek"
    assert runtime["api_key"] == ""
    assert runtime["model"] == "deepseek-chat"
    assert runtime["config_source"] == "request_or_ai_settings"
    assert runtime["requested_provider"] == "deepseek"
    assert runtime["warnings"]
    assert "Benchmark" not in " ".join(runtime["warnings"])

    public_runtime = _public_ai_runtime(runtime)
    assert public_runtime["provider"] == "deepseek"
    assert public_runtime["requested_provider"] == "deepseek"
    assert public_runtime["api_key_configured"] is False
    assert public_runtime["warnings"]
    assert "api_key" not in public_runtime


def test_build_ai_runtime_accepts_gemini_for_pipeline_scope(monkeypatch, tmp_path):
    ai_store = AISettingsStore(tmp_path / "settings" / "ai.json")
    user_store = UserSettingsStore(tmp_path / "settings" / "user_settings.json")
    monkeypatch.setattr(web_app_module, "AI_SETTINGS_STORE", ai_store)
    monkeypatch.setattr(web_app_module, "USER_SETTINGS_STORE", user_store)

    runtime = _build_ai_runtime(
        ai_available="true",
        ai_manual="true",
        ai_auto="false",
        ai_provider="gemini",
        ai_api_key="secret-gemini",
        ai_model="gemini-3-flash-preview",
        ai_base_url="https://generativelanguage.googleapis.com",
    )

    assert runtime["available"] is True
    assert runtime["provider"] == "gemini"
    assert runtime["requested_provider"] == "gemini"
    assert runtime["config_source"] == "request_or_ai_settings"
    assert runtime["warnings"] == []


def test_ai_settings_accepts_gemini_for_pipeline_scope(monkeypatch, tmp_path):
    ai_store = AISettingsStore(tmp_path / "settings" / "ai.json")
    monkeypatch.setattr(web_app_module, "AI_SETTINGS_STORE", ai_store)
    client = TestClient(web_app_module.app)

    response = client.post(
        "/api/ai/settings",
        json={
            "ai_available": True,
            "ai_provider": "gemini",
            "ai_api_key": "secret-gemini",
            "ai_model": "gemini-3-flash-preview",
            "ai_base_url": "https://generativelanguage.googleapis.com",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["ai_provider"] == "gemini"
    assert payload["ai_model"] == "gemini-3-flash-preview"
    assert payload["ai_base_url"] == "https://generativelanguage.googleapis.com"
    assert payload["api_key_configured"] is True
    assert ai_store.load()["ai_api_key"] == "secret-gemini"


def test_build_ai_provider_supports_openai_and_claude(monkeypatch, tmp_path):
    ai_store = AISettingsStore(tmp_path / "settings" / "ai.json")
    monkeypatch.setattr(web_app_module, "AI_SETTINGS_STORE", ai_store)

    openai_runtime = _build_ai_runtime(
        ai_available="true",
        ai_manual="true",
        ai_auto="false",
        ai_provider="openai",
        ai_api_key="secret-openai",
        ai_model="",
        ai_base_url="",
    )
    claude_runtime = _build_ai_runtime(
        ai_available="true",
        ai_manual="true",
        ai_auto="false",
        ai_provider="claude",
        ai_api_key="secret-claude",
        ai_model="",
        ai_base_url="",
    )

    assert openai_runtime["available"] is True
    assert openai_runtime["model"] == "gpt-4o-mini"
    assert web_app_module._build_ai_provider(openai_runtime).provider_name == "openai"
    assert claude_runtime["available"] is True
    assert claude_runtime["model"] == "claude-sonnet-4-20250514"
    assert web_app_module._build_ai_provider(claude_runtime).provider_name == "claude"


def test_normalization_endpoint_reports_ai_unavailable_without_benchmark_fallback(monkeypatch, tmp_path):
    ai_store = AISettingsStore(tmp_path / "settings" / "ai.json")
    user_store = UserSettingsStore(tmp_path / "settings" / "user_settings.json")
    ai_store.save(
        {
            "ai_available": True,
            "ai_provider": "deepseek",
            "ai_api_key": "",
            "ai_model": "deepseek-chat",
            "ai_base_url": "https://api.deepseek.com",
        }
    )
    user_store.save(
        {
            "benchmark": {
                "provider": "gemini",
                "api_key": "secret-gemini",
                "model": "gemini-3-flash-preview",
                "base_url": "https://generativelanguage.googleapis.com",
            }
        }
    )
    monkeypatch.setattr(web_app_module, "AI_SETTINGS_STORE", ai_store)
    monkeypatch.setattr(web_app_module, "USER_SETTINGS_STORE", user_store)
    client = TestClient(web_app_module.app)

    response = client.post(
        "/api/normalize/current",
        json={
            "payload": {"document_type": "pdf", "extracted_entities": []},
            "normalization_mode": "ai_measured",
            "ai_available": "true",
            "ai_manual": "true",
            "ai_auto": "false",
            "ai_provider": "deepseek",
            "ai_api_key": "",
            "ai_model": "deepseek-chat",
            "ai_base_url": "https://api.deepseek.com",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["ai_runtime"]["available"] is False
    assert payload["ai_runtime"]["provider"] == "deepseek"
    assert payload["summary"]["ai_assist"]["requested_mode"] == "ai_measured"
    assert payload["summary"]["ai_assist"]["executed_mode"] == "deterministic"
    assert payload["global_warnings"]
    assert "Benchmark" not in " ".join(payload["global_warnings"])


def test_pdf_ai_first_starts_measured_then_escalates_to_aggressive(monkeypatch, tmp_path):
    sample_file = tmp_path / "demo.pdf"
    sample_file.write_bytes(b"%PDF synthetic")
    baseline = {
        "document_type": "pdf",
        "processing_summary": {"entities_extracted": 1, "usable_full_entities": 0, "usable_partial_entities": 1, "warnings_count": 2},
        "acceptance_summary": {"overall_status": "partial_review"},
        "extracted_entities": [{"raw_data": {"descripcion": "Mouse"}}],
        "processing_log": [],
        "global_warnings": [],
        "lab_metrics": {},
    }
    measured = {
        "document_type": "pdf",
        "processing_summary": {"entities_extracted": 1, "usable_full_entities": 0, "usable_partial_entities": 1, "warnings_count": 1},
        "acceptance_summary": {"overall_status": "partial_review"},
        "extracted_entities": [{"raw_data": {"descripcion": "Mouse"}}],
        "processing_log": [],
        "global_warnings": [],
        "lab_metrics": {},
        "ai_trace": {"used": True, "fallback_mode": "full_extraction"},
    }
    aggressive = {
        "document_type": "pdf",
        "processing_summary": {"entities_extracted": 3, "usable_full_entities": 3, "usable_partial_entities": 0, "warnings_count": 0},
        "acceptance_summary": {"overall_status": "accepted"},
        "extracted_entities": [
            {"raw_data": {"descripcion": "Mouse", "precio_referencia": 1000}},
            {"raw_data": {"descripcion": "Teclado", "precio_referencia": 2000}},
            {"raw_data": {"descripcion": "Monitor", "precio_referencia": 3000}},
        ],
        "processing_log": [],
        "global_warnings": [],
        "lab_metrics": {},
        "ai_trace": {"used": True, "fallback_mode": "full_extraction"},
    }

    class FakePipeline:
        def process(self, path):
            return baseline

    calls = []

    def fake_build_document_pipeline(file_type, ai_runtime=None, pdf_lab_policy="deterministic_focused"):
        assert file_type == "pdf"
        assert pdf_lab_policy == "deterministic_focused"
        return FakePipeline()

    def fake_ai_fallback(**kwargs):
        calls.append(kwargs["requested_policy"])
        return measured if kwargs["requested_policy"] == "ai_measured" else aggressive

    monkeypatch.setattr(web_app_module, "build_document_pipeline", fake_build_document_pipeline)
    monkeypatch.setattr(web_app_module, "_run_full_ai_extraction_fallback", fake_ai_fallback)
    monkeypatch.setattr(web_app_module, "_record_lab_precedent", lambda **kwargs: {"precedent_id": "demo"})

    result = web_app_module._run_pdf_ai_first_extraction(
        temp_path=sample_file,
        ai_runtime={"available": True, "provider": "deepseek", "api_key": "secret", "model": "deepseek-chat", "base_url": "https://api.deepseek.com"},
        pdf_rescue_runtime=None,
        requested_pdf_policy="ai_measured",
        source_name="demo.pdf",
    )

    assert calls == ["ai_measured", "ai_aggressive"]
    assert result["processing_summary"]["entities_extracted"] == 3
    assert result["lab_decision"]["executed_policy"] == "ai_aggressive"
    assert result["ai_verification"]["mode"] == "pdf_ai_first_then_local_check"


def test_docling_pdf_rescue_is_selected_only_when_it_improves_quality(monkeypatch, tmp_path):
    sample_file = tmp_path / "demo.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=300, height=300)
    with sample_file.open("wb") as handle:
        writer.write(handle)
    base_result = {
        "document_type": "pdf",
        "processing_summary": {"entities_extracted": 0, "usable_full_entities": 0, "usable_partial_entities": 0, "warnings_count": 3},
        "acceptance_summary": {"overall_status": "rejected"},
        "extracted_entities": [],
        "global_warnings": [],
        "processing_log": [],
    }

    class FakeDoclingAdapter:
        def __init__(self, settings):
            self.settings = settings

        def extract(self, file_path):
            assert self.settings.enabled is True
            return web_app_module.DoclingExtraction(
                provider="docling",
                status="ok",
                tables=[],
                markdown="| Item | Descripción |\n| --- | --- |\n| 1 | Silla |",
                raw_response={"status": "ok"},
            )

    def fake_build_docling_result(**kwargs):
        return {
            "document_type": "pdf",
            "processing_summary": {"entities_extracted": 2, "usable_full_entities": 2, "usable_partial_entities": 0, "warnings_count": 0},
            "acceptance_summary": {"overall_status": "accepted"},
            "extracted_entities": [
                {"raw_data": {"numero_item": "1", "descripcion": "Silla", "precio_unitario": "1000"}},
                {"raw_data": {"numero_item": "2", "descripcion": "Mesa", "precio_unitario": "2000"}},
            ],
            "pdf_rescue": {"used": True, "provider": "docling"},
        }

    monkeypatch.setattr(web_app_module, "DoclingPdfAdapter", FakeDoclingAdapter)
    monkeypatch.setattr(web_app_module, "_build_pdf_result_from_docling_extraction", fake_build_docling_result)

    result = web_app_module._run_docling_pdf_rescue(
        temp_path=sample_file,
        base_result=base_result,
        pdf_rescue_runtime={"enabled": True, "provider": "docling", "base_url": "http://127.0.0.1:5001"},
        source_name="demo.pdf",
    )

    assert result is not None
    assert result["processing_summary"]["entities_extracted"] == 2
    assert result["pdf_rescue"]["used"] is True


def test_docling_pdf_rescue_switches_auto_ocr_off_when_pdf_has_readable_text(monkeypatch, tmp_path):
    sample_file = tmp_path / "text-rich.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=300, height=300)
    with sample_file.open("wb") as handle:
        writer.write(handle)

    base_result = {
        "document_type": "pdf",
        "pages": [{"page_number": 1, "text_excerpt": "ITEM 1 mouse industrial UND 2 valor unitario 1000 " * 3}],
        "processing_summary": {"entities_extracted": 0, "usable_full_entities": 0, "usable_partial_entities": 0, "warnings_count": 2},
        "acceptance_summary": {"overall_status": "rejected"},
    }

    class FakeDoclingAdapter:
        def __init__(self, settings):
            self.settings = settings

        def extract(self, file_path):
            assert self.settings.ocr_mode == "off"
            return web_app_module.DoclingExtraction(provider="docling", status="ok", tables=[], raw_response={"status": "ok"})

    monkeypatch.setattr(web_app_module, "DoclingPdfAdapter", FakeDoclingAdapter)
    monkeypatch.setattr(
        web_app_module,
        "_build_pdf_result_from_docling_extraction",
        lambda **kwargs: {
            "document_type": "pdf",
            "processing_summary": {"entities_extracted": 1, "usable_full_entities": 1, "usable_partial_entities": 0, "warnings_count": 0},
            "acceptance_summary": {"overall_status": "accepted"},
            "extracted_entities": [{"raw_data": {"descripcion": "Mouse"}}],
            "pdf_rescue": {"used": True, "provider": "docling"},
        },
    )

    result = web_app_module._run_docling_pdf_rescue(
        temp_path=sample_file,
        base_result=base_result,
        pdf_rescue_runtime={"enabled": True, "provider": "docling", "base_url": "http://127.0.0.1:5001", "ocr_mode": "auto"},
        source_name="text-rich.pdf",
    )

    assert result is not None
    assert result["pdf_rescue"]["used"] is True


def test_docling_pdf_rescue_chunks_large_pdfs(monkeypatch, tmp_path):
    sample_file = tmp_path / "large.pdf"
    writer = PdfWriter()
    for _ in range(7):
        writer.add_blank_page(width=300, height=300)
    with sample_file.open("wb") as handle:
        writer.write(handle)

    base_result = {
        "document_type": "pdf",
        "processing_summary": {"entities_extracted": 0, "usable_full_entities": 0, "usable_partial_entities": 0, "warnings_count": 4},
        "acceptance_summary": {"overall_status": "rejected"},
        "pages": [],
    }
    calls = {"count": 0}
    captured = {}

    class FakeDoclingAdapter:
        def __init__(self, settings):
            self.settings = settings

        def extract(self, file_path):
            calls["count"] += 1
            return web_app_module.DoclingExtraction(
                provider="docling",
                status="ok",
                tables=[
                    web_app_module.DoclingTable(
                        table_id=f"chunk-{calls['count']}",
                        rows=[["ITEM", "DESCRIPCION"], [str(calls["count"]), "Mesa"]],
                        page_number=1,
                    )
                ],
                raw_response={"status": "ok"},
            )

    def fake_build_docling_result(**kwargs):
        extraction = kwargs["extraction"]
        captured["metadata"] = dict(extraction.metadata)
        return {
            "document_type": "pdf",
            "processing_summary": {"entities_extracted": 2, "usable_full_entities": 2, "usable_partial_entities": 0, "warnings_count": 0},
            "acceptance_summary": {"overall_status": "accepted"},
            "extracted_entities": [{"raw_data": {"descripcion": "Mesa"}}],
            "pdf_rescue": {"used": True, "provider": "docling"},
        }

    monkeypatch.setattr(web_app_module, "DoclingPdfAdapter", FakeDoclingAdapter)
    monkeypatch.setattr(web_app_module, "_build_pdf_result_from_docling_extraction", fake_build_docling_result)

    result = web_app_module._run_docling_pdf_rescue(
        temp_path=sample_file,
        base_result=base_result,
        pdf_rescue_runtime={"enabled": True, "provider": "docling", "base_url": "http://127.0.0.1:5001", "ocr_mode": "on"},
        source_name="large.pdf",
    )

    assert result is not None
    assert calls["count"] == 4
    assert captured["metadata"]["chunked"] is True
    assert captured["metadata"]["chunks_total"] == 4


def test_docling_pdf_rescue_retries_failed_chunk_as_single_pages(monkeypatch, tmp_path):
    sample_file = tmp_path / "retry.pdf"
    writer = PdfWriter()
    for _ in range(2):
        writer.add_blank_page(width=300, height=300)
    with sample_file.open("wb") as handle:
        writer.write(handle)

    base_result = {
        "document_type": "pdf",
        "processing_summary": {"entities_extracted": 0, "usable_full_entities": 0, "usable_partial_entities": 0, "warnings_count": 4},
        "acceptance_summary": {"overall_status": "rejected"},
        "pages": [],
    }
    calls = {"count": 0}
    captured = {}

    class FakeDoclingAdapter:
        def __init__(self, settings):
            self.settings = settings

        def extract(self, file_path):
            calls["count"] += 1
            page_count = len(PdfReader(str(file_path)).pages)
            if page_count > 1:
                raise RuntimeError("slow chunk")
            return web_app_module.DoclingExtraction(
                provider="docling",
                status="ok",
                tables=[
                    web_app_module.DoclingTable(
                        table_id=f"page-{calls['count']}",
                        rows=[["ITEM", "DESCRIPCION"], [str(calls["count"]), "Mesa"]],
                        page_number=1,
                    )
                ],
                raw_response={"status": "ok"},
            )

    def fake_build_docling_result(**kwargs):
        extraction = kwargs["extraction"]
        captured["metadata"] = dict(extraction.metadata)
        return {
            "document_type": "pdf",
            "processing_summary": {"entities_extracted": 2, "usable_full_entities": 2, "usable_partial_entities": 0, "warnings_count": 0},
            "acceptance_summary": {"overall_status": "accepted"},
            "extracted_entities": [{"raw_data": {"descripcion": "Mesa"}}],
            "pdf_rescue": {"used": True, "provider": "docling"},
        }

    monkeypatch.setattr(web_app_module, "DoclingPdfAdapter", FakeDoclingAdapter)
    monkeypatch.setattr(web_app_module, "_build_pdf_result_from_docling_extraction", fake_build_docling_result)

    result = web_app_module._run_docling_pdf_rescue(
        temp_path=sample_file,
        base_result=base_result,
        pdf_rescue_runtime={"enabled": True, "provider": "docling", "base_url": "http://127.0.0.1:5001", "ocr_mode": "on"},
        source_name="retry.pdf",
    )

    assert result is not None
    assert calls["count"] == 3
    assert captured["metadata"]["chunked"] is True
    assert captured["metadata"]["successful_chunks"] == 2


def test_lab_page_keeps_ai_enabled_for_standard_and_advanced_without_visible_key():
    html = render_lab_page()

    assert "ai_available: true" in html
    assert "ai_manual: true" in html
    assert 'ai_provider: ai.ai_provider || ""' in html
    assert 'const enabled = mode !== "deterministic";' in html
    assert "renderAiRuntimeNotice" in html
    assert "Advertencia IA" in html
    assert "Puedes usar DeepSeek, Gemini, OpenAI o Claude para extracción/normalización" in html
    assert '<option value="openai">OpenAI</option>' in html
    assert '<option value="claude">Claude</option>' in html
    assert "Rescate PDF con Docling" in html
    assert "testLabPdfRescueConnection" in html
    assert "lab-pdf-rescue-enabled" in html


def test_user_page_shows_pipeline_ai_scope_and_runtime_warning_renderer():
    html = render_user_page()

    assert "Configuración IA de extracción y normalización" in html
    assert "Puedes usar DeepSeek, Gemini, OpenAI o Claude para extracción/normalización" in html
    assert '<option value="openai">OpenAI</option>' in html
    assert '<option value="claude">Claude</option>' in html
    assert "renderAiRuntimeNotice" in html
    assert "Advertencia IA" in html
    assert "Rescate PDF con Docling" in html
    assert "testPdfRescueConnection" in html
    assert "pdf-rescue-enabled" in html


def test_ai_full_extraction_fallback_keeps_deterministic_result_when_provider_errors(monkeypatch, tmp_path):
    sample_file = tmp_path / "demo.xlsx"
    sample_file.write_bytes(b"fake")

    class FailingProvider:
        def extract_items(self, request_payload):
            raise RuntimeError("503 temporary overload")

    monkeypatch.setattr(web_app_module, "_build_ai_provider", lambda ai_runtime: FailingProvider())
    monkeypatch.setattr(
        web_app_module,
        "_build_ai_rescue_source_context",
        lambda **kwargs: {"sheets": [{"sheet_name": "Hoja1", "rows_excerpt": ["R1: ITEM | DESCRIPCION | VALOR"]}]},
    )
    base_result = {
        "processing_summary": {"entities_extracted": 0},
        "acceptance_summary": {"overall_status": "rejected"},
        "ai_trace": {"used": False, "providers": [], "message": "No se usó IA en este archivo.", "decisions": []},
        "global_warnings": [],
        "processing_log": [],
    }

    result = _run_full_ai_extraction_fallback(
        pipeline_file_type="excel",
        temp_path=sample_file,
        ai_runtime={"available": True, "provider": "gemini", "api_key": "secret"},
        requested_policy="ai_aggressive",
        source_name="demo.xlsx",
        base_result=base_result,
    )

    assert result is None
    assert "fallback_error" in base_result["ai_trace"]
    assert "AI rescue failed" in base_result["global_warnings"][-1]


def test_ai_full_extraction_fallback_skips_pdf_without_text_context(monkeypatch, tmp_path):
    sample_file = tmp_path / "demo.pdf"
    sample_file.write_bytes(b"fake")

    class DummyProvider:
        provider_name = "gemini"

        def extract_items(self, request_payload):
            raise AssertionError("extract_items should not be called when there is no readable PDF text")

    monkeypatch.setattr(web_app_module, "_build_ai_provider", lambda ai_runtime: DummyProvider())
    monkeypatch.setattr(
        web_app_module,
        "_build_ai_rescue_source_context",
        lambda **kwargs: {"pages": [], "pipeline_hints": {"processing_summary": {"entities_extracted": 0}}},
    )
    base_result = {
        "processing_summary": {"entities_extracted": 0},
        "acceptance_summary": {"overall_status": "rejected"},
        "ai_trace": {"used": False, "providers": [], "message": "No se usó IA en este archivo.", "decisions": []},
        "global_warnings": [],
        "processing_log": [],
    }

    result = _run_full_ai_extraction_fallback(
        pipeline_file_type="pdf",
        temp_path=sample_file,
        ai_runtime={"available": True, "provider": "gemini", "api_key": "secret"},
        requested_policy="ai_measured",
        source_name="demo.pdf",
        base_result=base_result,
    )

    assert result is None
    assert base_result["ai_trace"]["fallback_skipped"] == "no_text_context"
    assert "AI rescue skipped" in base_result["global_warnings"][-1]


def test_ai_full_extraction_fallback_keeps_real_provider_name_in_trace(monkeypatch, tmp_path):
    sample_file = tmp_path / "demo.pdf"
    sample_file.write_bytes(b"fake")

    class DummyProvider:
        provider_name = "gemini"

        def extract_items(self, request_payload):
            return type(
                "DummyExtractionResponse",
                (),
                {
                    "items": (
                        type(
                            "DummyItem",
                            (),
                            {
                                "numero_item": "1",
                                "numero_lote": None,
                                "descripcion": "Mouse industrial",
                                "ficha_tecnica": None,
                                "unidad": "UND",
                                "cantidad": 2,
                                "precio_unitario": None,
                                "precio_referencia": None,
                                "valor_total": None,
                                "tipo_valor_unitario": None,
                                "source_ref": "P1",
                                "confidence": 0.91,
                                "notes": ("recuperado por gemini",),
                            },
                        )(),
                    ),
                    "notes": ("ok",),
                },
            )()

    monkeypatch.setattr(web_app_module, "_build_ai_provider", lambda ai_runtime: DummyProvider())
    monkeypatch.setattr(
        web_app_module,
        "_build_ai_rescue_source_context",
        lambda **kwargs: {"pages": [{"page_number": 1, "text_excerpt": "ITEM 1 Mouse industrial UND 2"}]},
    )
    base_result = {
        "processing_summary": {"entities_extracted": 0},
        "acceptance_summary": {"overall_status": "rejected"},
        "ai_trace": {"used": False, "providers": [], "message": "No se usó IA en este archivo.", "decisions": []},
        "global_warnings": [],
        "processing_log": [],
        "pages": [],
        "sections": [],
        "sheets": [],
    }

    result = _run_full_ai_extraction_fallback(
        pipeline_file_type="pdf",
        temp_path=sample_file,
        ai_runtime={"available": True, "provider": "gemini", "api_key": "secret"},
        requested_policy="ai_measured",
        source_name="demo.pdf",
        base_result=base_result,
    )

    assert result is not None
    assert result["ai_trace"]["providers"] == ["gemini"]
    assert result["extracted_entities"][0]["resolution_metadata"]["provider"] == "gemini"


def test_ai_full_extraction_fallback_marks_empty_ai_response(monkeypatch, tmp_path):
    sample_file = tmp_path / "demo.pdf"
    sample_file.write_bytes(b"fake")

    class DummyProvider:
        provider_name = "gemini"

        def extract_items(self, request_payload):
            return type("DummyExtractionResponse", (), {"items": tuple(), "notes": ("sin hallazgos",)})()

    monkeypatch.setattr(web_app_module, "_build_ai_provider", lambda ai_runtime: DummyProvider())
    monkeypatch.setattr(
        web_app_module,
        "_build_ai_rescue_source_context",
        lambda **kwargs: {"pages": [{"page_number": 1, "text_excerpt": "contenido ambiguo"}]},
    )
    base_result = {
        "processing_summary": {"entities_extracted": 0},
        "acceptance_summary": {"overall_status": "rejected"},
        "ai_trace": {"used": False, "providers": [], "message": "No se usó IA en este archivo.", "decisions": []},
        "global_warnings": [],
        "processing_log": [],
    }

    result = _run_full_ai_extraction_fallback(
        pipeline_file_type="pdf",
        temp_path=sample_file,
        ai_runtime={"available": True, "provider": "gemini", "api_key": "secret"},
        requested_policy="ai_aggressive",
        source_name="demo.pdf",
        base_result=base_result,
    )

    assert result is None
    assert base_result["ai_trace"]["fallback_empty"] is True
    assert base_result["ai_trace"]["providers"] == ["gemini"]
    assert "no recuperó filas utilizables" in base_result["ai_trace"]["message"].lower()


def test_ai_full_extraction_fallback_retries_pdf_with_reduced_context_after_timeout(monkeypatch, tmp_path):
    sample_file = tmp_path / "demo.pdf"
    sample_file.write_bytes(b"fake")
    calls = []

    class DummyProvider:
        provider_name = "gemini"

        def extract_items(self, request_payload):
            calls.append(len(request_payload.source_context.get("pages") or []))
            if len(calls) == 1:
                raise RuntimeError("The read operation timed out")
            return type(
                "DummyExtractionResponse",
                (),
                {
                    "items": (
                        type(
                            "DummyItem",
                            (),
                            {
                                "numero_item": "1",
                                "numero_lote": None,
                                "descripcion": "Router industrial",
                                "ficha_tecnica": None,
                                "unidad": "UND",
                                "cantidad": 1,
                                "precio_unitario": None,
                                "precio_referencia": None,
                                "valor_total": None,
                                "tipo_valor_unitario": None,
                                "source_ref": "P1",
                                "confidence": 0.89,
                                "notes": ("recuperado tras retry",),
                            },
                        )(),
                    ),
                    "notes": ("ok",),
                },
            )()

    monkeypatch.setattr(web_app_module, "_build_ai_provider", lambda ai_runtime: DummyProvider())
    monkeypatch.setattr(
        web_app_module,
        "_build_ai_rescue_source_context",
        lambda **kwargs: {
            "document_hint": {"page_count": 9},
            "pages": [{"page_number": index, "text_excerpt": f"Página {index}"} for index in range(1, 8)],
            "pipeline_hints": {"sections": [{"page_number": index, "title": f"Sección {index}"} for index in range(1, 8)]},
        },
    )
    base_result = {
        "processing_summary": {"entities_extracted": 0},
        "acceptance_summary": {"overall_status": "rejected"},
        "ai_trace": {"used": False, "providers": [], "message": "No se usó IA en este archivo.", "decisions": []},
        "global_warnings": [],
        "processing_log": [],
        "pages": [],
        "sections": [],
        "sheets": [],
    }

    result = _run_full_ai_extraction_fallback(
        pipeline_file_type="pdf",
        temp_path=sample_file,
        ai_runtime={"available": True, "provider": "gemini", "api_key": "secret"},
        requested_policy="ai_measured",
        source_name="demo.pdf",
        base_result=base_result,
    )

    assert result is not None
    assert calls == [7, 4]
    assert result["ai_trace"]["providers"] == ["gemini"]
    assert "reduced pdf context" in result["extracted_entities"][0]["resolution_metadata"]["notes"][-1].lower()


def test_pdf_ai_source_context_is_compacted_for_sections_and_pages(monkeypatch, tmp_path):
    sample_file = tmp_path / "demo.pdf"
    sample_file.write_bytes(b"fake")

    class DummyPage:
        def __init__(self, page_number: int, text: str):
            self.page_number = page_number
            self.text = text
            self.blocks = []

    class DummyDocument:
        file_name = "demo.pdf"
        page_count = 20
        pages = [DummyPage(index, f"Texto de prueba página {index} " * 220) for index in range(1, 21)]

    monkeypatch.setattr(web_app_module.NativePDFReader, "read", lambda self, path: DummyDocument())
    result = {
        "processing_summary": {"entities_extracted": 0},
        "acceptance_summary": {"overall_status": "rejected"},
        "sections": [
            {"section_id": f"s{idx}", "page_number": idx, "title": f"Sección {idx}", "score": 0.8, "matched_keywords": ["mercado", "ítems"]}
            for idx in range(1, 21)
        ],
        "pages": [
            {
                "page_number": idx,
                "sheet_name": f"Página {idx}",
                "warnings": ["w1", "w2"],
                "detected_regions": [
                    {"table_id": f"t{idx}", "classification": "usable_partial", "section_title": "Detalle", "columns": {"descripcion": {}, "cantidad": {}}, "warnings": ["sin economía"]}
                ],
            }
            for idx in range(1, 21)
        ],
        "processing_log": [{"stage": "pdf", "message": "ok"} for _ in range(30)],
    }

    payload = web_app_module._build_pdf_ai_source_context(sample_file, result)

    assert len(payload["pages"]) < 20
    assert len(payload["pipeline_hints"]["sections"]) == 12
    assert len(payload["pipeline_hints"]["pages_summary"]) == 12
    assert set(payload["pipeline_hints"]["pages_summary"][0]["regions"][0].keys()) == {
        "table_id",
        "classification",
        "section_title",
        "columns",
        "warnings",
    }


def test_start_project_benchmark_upgrades_legacy_gemini_model(monkeypatch, tmp_path):
    project_store = ProjectStore(tmp_path / "projects")
    runtime_store = ProjectRuntimeStateStore(tmp_path / "runtime")
    user_settings_store = UserSettingsStore(tmp_path / "settings" / "user_settings.json")
    user_settings_store.save(
        {
            "benchmark": {
                "provider": "gemini",
                "model": "gemini-3-flash-preview",
                "base_url": "https://generativelanguage.googleapis.com",
                "api_key": "secret-key",
                "ai_batch_size": 6,
            }
        }
    )
    project = project_store.create(name="Proyecto legacy gemini")
    runtime_store.save(
        project["project_id"],
        {
            "normalized_payload": _sample_normalized_payload(),
            "benchmark_settings": {
                "provider": "gemini",
                "model": "gemini-2.0-flash",
                "base_url": "https://generativelanguage.googleapis.com",
                "api_key": "",
            },
        },
    )

    captured_settings = {}

    def _fake_ensure(project_id, benchmark_settings=None):
        captured_settings["project_id"] = project_id
        captured_settings["settings"] = benchmark_settings
        return {"running": True, "processing": {"status": "processing", "stage": "Benchmark"}}

    monkeypatch.setattr(web_app_module, "PROJECT_STORE", project_store)
    monkeypatch.setattr(web_app_module, "PROJECT_RUNTIME_STORE", runtime_store)
    monkeypatch.setattr(web_app_module, "USER_SETTINGS_STORE", user_settings_store)
    monkeypatch.setattr(web_app_module, "_ensure_benchmark_job", _fake_ensure)
    client = TestClient(web_app_module.app)

    response = client.post(
        f"/api/projects/{project['project_id']}/benchmark/start",
        json={
            "normalized_payload": _sample_normalized_payload(),
            "benchmark_settings": {
                "provider": "gemini",
                "model": "gemini-2.0-flash",
                "base_url": "https://generativelanguage.googleapis.com",
                "api_key": "",
            },
        },
    )

    assert response.status_code == 200
    assert captured_settings["project_id"] == project["project_id"]
    assert captured_settings["settings"]["model"] == "gemini-3-flash-preview"
    runtime = runtime_store.load(project["project_id"])
    assert runtime["benchmark_settings"]["model"] == "gemini-3-flash-preview"


def test_fx_summary_endpoint_returns_official_payload(monkeypatch):
    class DummySummary:
        def to_dict(self):
            return {
                "target_currency": "COP",
                "supported": True,
                "rate_date": "2026-04-19",
                "usd_to_target": "4000",
                "eur_to_target": "4500",
                "source_label": "Fuente oficial de prueba",
                "source_urls": ["https://example.com"],
                "notes": ["Tasa de prueba"],
            }

    monkeypatch.setattr(web_app_module, "fetch_fx_summary", lambda currency="COP": DummySummary())
    client = TestClient(web_app_module.app)

    response = client.get("/api/fx/summary", params={"currency": "cop"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["target_currency"] == "COP"
    assert payload["usd_to_target"] == "4000"
    assert payload["source_label"] == "Fuente oficial de prueba"


def test_resolve_document_engine_prefers_explicit_choice_and_auto_detects_pdf():
    assert _resolve_document_engine(".pdf", "auto") == "pdf"
    assert _resolve_document_engine(".xlsx", "auto") == "excel"


def test_user_page_includes_processing_indicators_and_sync_function():
    html = render_user_page()

    assert 'id="quick-processing-indicator"' in html
    assert 'id="workspace-processing-slot"' in html
    assert 'id="project-processing-summary"' in html
    assert "function syncWorkspaceSectionAfterPipeline()" in html
    assert "function confirmWorkspaceReset" in html
    assert "normalized_payload" in html
    assert "function renderWorkspaceNavButton" in html
    assert 'data-workspace-nav="${section}"' in html
    assert 'id="benchmark-root"' in html
    assert "Todavía no hay una corrida de extracción visible en este proyecto." in html
    assert "formatAiState(payload?.ai_runtime || {})" in html
    assert 'project.runtime.processing.status === "processing" && runtimeStageKey === "benchmark"' in html
    assert "stopBenchmarkStatusPolling(project.project_id);" in html
    assert _resolve_document_engine(".pdf", "excel") == "excel"


def test_agent_page_includes_project_bootstrap_and_actions():
    html = render_agent_page("demo-project")

    assert "Operación por agente IA" in html
    assert "const INITIAL_AGENT_PROJECT = \"demo-project\"" in html
    assert "Reprocesar proyecto" in html
    assert "IA Estándar" in html
    assert "IA Avanzada" in html


def test_agent_routes_return_html(monkeypatch, tmp_path):
    project_store = ProjectStore(tmp_path / "projects")
    result_store = ResultStore(tmp_path / "runs")
    project = project_store.create(name="Proyecto agente")
    saved = result_store.save(name="Corrida agente", payload=_sample_batch_payload())
    project_store.attach_saved_run(project_id=project["project_id"], run_id=saved["run_id"])

    monkeypatch.setattr(web_app_module, "PROJECT_STORE", project_store)
    monkeypatch.setattr(web_app_module, "RESULT_STORE", result_store)
    client = TestClient(web_app_module.app)

    base_response = client.get("/agent")
    project_response = client.get(f"/agent/{project['project_id']}")

    assert base_response.status_code == 200
    assert "Operación por agente IA" in base_response.text
    assert project_response.status_code == 200
    assert project["project_id"] in project_response.text


def test_pipeline_state_endpoint_allows_clearing_runtime_payloads(monkeypatch, tmp_path):
    project_store = ProjectStore(tmp_path / "projects")
    runtime_store = ProjectRuntimeStateStore(tmp_path / "runtime")
    project = project_store.create(name="Proyecto runtime")
    runtime_store.save(
        project["project_id"],
        {
            "normalized_payload": _sample_normalized_payload(),
            "benchmark_payload": {"module": "benchmark", "rows": [{"item_uid": "x"}]},
            "budget_payload": _sample_budget_payload(),
            "processing": {"status": "processing", "stage": "Benchmark", "detail": "En curso"},
        },
    )

    monkeypatch.setattr(web_app_module, "PROJECT_STORE", project_store)
    monkeypatch.setattr(web_app_module, "PROJECT_RUNTIME_STORE", runtime_store)
    client = TestClient(web_app_module.app)

    response = client.post(
        f"/api/projects/{project['project_id']}/pipeline-state",
        json={"benchmark_payload": None, "budget_payload": None},
    )

    assert response.status_code == 200
    state = response.json()["state"]
    assert state["benchmark_payload"] is None
    assert state["budget_payload"] is None
    persisted = runtime_store.load(project["project_id"])
    assert persisted["benchmark_payload"] is None
    assert persisted["budget_payload"] is None


def test_benchmark_status_restarts_stale_processing_job(monkeypatch, tmp_path):
    project_store = ProjectStore(tmp_path / "projects")
    runtime_store = ProjectRuntimeStateStore(tmp_path / "runtime")
    project = project_store.create(name="Proyecto benchmark")
    runtime_store.save(
        project["project_id"],
        {
            "normalized_payload": {
                "module": "normalization",
                "rows": [{"item_uid": "item-001", "nombre_descripcion": "Mouse", "valor_unitario": 1000}],
                "summary": {"rows_total": 1},
            },
            "benchmark_payload": {
                "module": "benchmark",
                "rows": [],
                "summary": {"rows_total": 1, "processed_rows": 0},
            },
            "processing": {"status": "processing", "stage": "Benchmark", "detail": "Buscando referencias de mercado."},
            "benchmark_settings": {"provider": "disabled", "ai_batch_size": 10},
        },
    )

    monkeypatch.setattr(web_app_module, "PROJECT_STORE", project_store)
    monkeypatch.setattr(web_app_module, "PROJECT_RUNTIME_STORE", runtime_store)
    monkeypatch.setattr(web_app_module, "_is_benchmark_job_running", lambda project_id: False)
    resumed_snapshot = {
        "running": True,
        "processing": {"status": "processing", "stage": "Benchmark", "detail": "Procesando lote 1 de 1."},
        "summary": {"benchmark_summary": {"processed_rows": 0, "rows_total": 1}},
    }
    monkeypatch.setattr(web_app_module, "_ensure_benchmark_job", lambda project_id, benchmark_settings=None: resumed_snapshot)
    client = TestClient(web_app_module.app)

    response = client.get(f"/api/projects/{project['project_id']}/benchmark/status")

    assert response.status_code == 200
    assert response.json() == resumed_snapshot


def test_benchmark_status_does_not_restart_without_normalized_rows(monkeypatch, tmp_path):
    project_store = ProjectStore(tmp_path / "projects")
    runtime_store = ProjectRuntimeStateStore(tmp_path / "runtime")
    project = project_store.create(name="Proyecto vacío")
    runtime_store.save(
        project["project_id"],
        {
            "normalized_payload": {
                "module": "normalization",
                "rows": [],
                "summary": {"rows_total": 0},
            },
            "benchmark_payload": None,
            "processing": {"status": "processing", "stage": "Benchmark", "detail": "Buscando referencias de mercado."},
            "benchmark_settings": {"provider": "disabled", "ai_batch_size": 10},
        },
    )

    monkeypatch.setattr(web_app_module, "PROJECT_STORE", project_store)
    monkeypatch.setattr(web_app_module, "PROJECT_RUNTIME_STORE", runtime_store)
    ensure_calls = []

    def _fake_ensure(project_id, benchmark_settings=None):
      ensure_calls.append(project_id)
      return {"running": True}

    monkeypatch.setattr(web_app_module, "_is_benchmark_job_running", lambda project_id: False)
    monkeypatch.setattr(web_app_module, "_ensure_benchmark_job", _fake_ensure)
    client = TestClient(web_app_module.app)

    response = client.get(f"/api/projects/{project['project_id']}/benchmark/status")

    assert response.status_code == 200
    assert ensure_calls == []


def test_ensure_benchmark_job_marks_processing_immediately(monkeypatch, tmp_path):
    project_store = ProjectStore(tmp_path / "projects")
    runtime_store = ProjectRuntimeStateStore(tmp_path / "runtime")
    project = project_store.create(name="Proyecto benchmark inmediato")
    runtime_store.save(
        project["project_id"],
        {
            "normalized_payload": {
                "module": "normalization",
                "rows": [{"item_uid": "item-001", "nombre_descripcion": "Mouse", "valor_unitario": 1000}],
                "summary": {"rows_total": 1},
            },
            "processing": {"status": "ready", "stage": "Normalización", "detail": "Listo"},
        },
    )

    class FakeThread:
        def __init__(self, target=None, args=(), daemon=None, name=None):
            self.target = target
            self.args = args
            self.daemon = daemon
            self.name = name
            self.started = False

        def start(self):
            self.started = True

        def is_alive(self):
            return self.started

    monkeypatch.setattr(web_app_module, "PROJECT_STORE", project_store)
    monkeypatch.setattr(web_app_module, "PROJECT_RUNTIME_STORE", runtime_store)
    monkeypatch.setattr(web_app_module.threading, "Thread", FakeThread)
    monkeypatch.setattr(web_app_module, "_BENCHMARK_JOB_THREADS", {})
    monkeypatch.setattr(web_app_module, "_BENCHMARK_CANCEL_FLAGS", {})

    snapshot = web_app_module._ensure_benchmark_job(project["project_id"], {"provider": "disabled", "ai_batch_size": 1})

    assert snapshot["processing"]["status"] == "processing"
    assert snapshot["processing"]["stage"] == "Benchmark"
    assert snapshot["running"] is True


def test_ensure_benchmark_job_resumes_with_next_pending_batch_number(monkeypatch, tmp_path):
    project_store = ProjectStore(tmp_path / "projects")
    runtime_store = ProjectRuntimeStateStore(tmp_path / "runtime")
    project = project_store.create(name="Proyecto benchmark reanudado")
    runtime_store.save(
        project["project_id"],
        {
            "normalized_payload": {
                "module": "normalization",
                "rows": [
                    {"item_uid": "item-001", "nombre_descripcion": "Mouse", "valor_unitario": 1000},
                    {"item_uid": "item-002", "nombre_descripcion": "Teclado", "valor_unitario": 2000},
                ],
                "summary": {"rows_total": 2},
            },
            "benchmark_payload": {
                "summary": {"processed_rows": 1},
                "rows": [{"item_uid": "item-001", "benchmark_code": "BM0001"}],
            },
            "processing": {"status": "ready", "stage": "Benchmark", "detail": "Parcial"},
        },
    )

    class FakeThread:
        def __init__(self, target=None, args=(), daemon=None, name=None):
            self.started = False

        def start(self):
            self.started = True

        def is_alive(self):
            return self.started

    monkeypatch.setattr(web_app_module, "PROJECT_STORE", project_store)
    monkeypatch.setattr(web_app_module, "PROJECT_RUNTIME_STORE", runtime_store)
    monkeypatch.setattr(web_app_module.threading, "Thread", FakeThread)
    monkeypatch.setattr(web_app_module, "_BENCHMARK_JOB_THREADS", {})
    monkeypatch.setattr(web_app_module, "_BENCHMARK_CANCEL_FLAGS", {})

    snapshot = web_app_module._ensure_benchmark_job(project["project_id"], {"provider": "disabled", "ai_batch_size": 1})

    assert snapshot["benchmark_progress"]["current_batch"] == 2
    assert "lote 2 de 2" in snapshot["benchmark_progress"]["detail"].lower()


def test_benchmark_job_end_to_end_batches_ai_results_and_feeds_budget(monkeypatch, tmp_path):
    project_store = ProjectStore(tmp_path / "projects")
    runtime_store = ProjectRuntimeStateStore(tmp_path / "runtime")
    result_store = ResultStore(tmp_path / "runs")
    precedent_store = LabPrecedentStore(tmp_path / "precedents")
    project = project_store.create(name="Proyecto benchmark E2E")

    normalized_rows = []
    for idx in range(1, 26):
        normalized_rows.append(
            {
                "normalized_index": idx,
                "item_uid": f"item-{idx:03d}",
                "file_name": "synthetic.xlsx",
                "numero_lote": "L-01",
                "numero_item": str(idx),
                "nombre_descripcion": f"Producto sintetico {idx}",
                "descripcion_detallada_ficha_tecnica": f"Ficha tecnica sintetica {idx}",
                "unidad_medida": "UND",
                "cantidad": 2 if idx % 5 else 3,
                "valor_unitario": 10000 + idx,
                "tipo_valor_unitario": "sin_iva",
                "trace": {"headers_originales": {"descripcion": "Descripcion"}},
            }
        )
    normalized_payload = {
        "module": "normalization",
        "summary": {"rows_total": 25, "ready_rows": 25, "review_rows": 0, "files_processed": 1},
        "rows": normalized_rows,
        "display_rows": normalized_rows,
    }
    runtime_store.save(project["project_id"], {"normalized_payload": normalized_payload})

    class DummyRetriever:
        def collect_candidates(self, query: str):
            return [
                SearchCandidate(
                    query=query,
                    source_name="seed-source.co",
                    source_type="proveedor local",
                    url="https://seed-source.co/item",
                    product_title="Seed item",
                    snippet="Precio $ 12.345",
                    extracted_price=12345,
                    currency="COP",
                    vat_info="con_iva",
                    unit_basis="unidad",
                    short_note="seed",
                )
            ]

    class DummyFxSummary:
        target_currency = "COP"
        usd_to_target = 4000.0
        eur_to_target = 4500.0
        source_label = "synthetic"
        source_urls = []
        notes = []
        rate_date = "2026-04-21"
        supported = True

    class DummyAIResponse:
        def __init__(self, content: str):
            self.provider_name = "mock-ai"
            self.model = "mock-model"
            self.content = content
            self.metadata = {}

    def _make_ai_item(item: dict[str, object], *, use_usd: bool = False) -> dict[str, object]:
        index = int(item["numero_item"])
        if index % 9 == 0:
            return {
                "item_uid": item["item_uid"],
                "benchmark_code": item["benchmark_code"],
                "numero_item": item["numero_item"],
                "search_status": "partial",
                "tipo_ficha": "mixta",
                "marca_o_linea_detectada": None,
                "segmento_comercial_detectado": "industrial profesional",
                "requisito_critico": "capacidad equivalente",
                "senales_de_cierre": ["presentacion parcial"],
                "estrategia_busqueda": "equivalente_controlado",
                "lectura_comercial": "requiere reserva",
                "compatibility_level": "aproximado",
                "source_summary": "Solo referencia parcial",
                "observaciones": "Fuente utilizable con reserva",
                "alerts": ["equivalencia parcial"],
                "risks": ["revisar presentacion"],
                "missing_critical_data": [],
                "inconsistencies_detected": [],
                "confidence": 0.55,
                "needs_human_review": True,
                "audit": {
                    "decision_summary": "coincidencia parcial",
                    "decisive_signals": ["descripcion general"],
                    "selection_reason": "sin fuente exacta",
                    "equivalence_note": "equivalencia aproximada",
                    "rejected_interpretations": [],
                    "unresolved_doubts": ["capacidad exacta"],
                    "market_scope": "local",
                    "search_terms_used": [str(item["descripcion"])[:30]],
                },
                "sources": [
                    {
                        "source_name": "proveedor-parcial.co",
                        "source_type": "proveedor local",
                        "url": f"https://proveedor-parcial.co/{item['item_uid']}",
                        "product_title": f"Producto parcial {index}",
                        "brand_detected": None,
                        "model_detected": None,
                        "price_found": 14000 + index,
                        "currency": "COP",
                        "vat_info": "con_iva",
                        "unit_basis": "unidad",
                        "package_basis": "unidad",
                        "compatibility": "aproximado",
                        "usable_for_pricing": True,
                        "pricing_recommendation": "usar_con_reserva",
                        "rejection_reason": None,
                        "is_marketplace": False,
                        "is_international": False,
                        "condition_note": "nuevo",
                        "presentation_note": "homologable",
                        "short_note": "parcial",
                    }
                ],
            }

        sources = [
            {
                "source_name": "proveedor-local.co",
                "source_type": "proveedor local",
                "url": f"https://proveedor-local.co/{item['item_uid']}",
                "product_title": f"Producto local {index}",
                "brand_detected": None,
                "model_detected": None,
                "price_found": 12000 + index,
                "currency": "COP",
                "vat_info": "con_iva",
                "unit_basis": "unidad",
                "package_basis": "unidad",
                "compatibility": "equivalente",
                "usable_for_pricing": not use_usd,
                "pricing_recommendation": "no_usar" if use_usd else "usar",
                "rejection_reason": "priorizar fuente exacta internacional" if use_usd else None,
                "is_marketplace": False,
                "is_international": False,
                "condition_note": "nuevo",
                "presentation_note": "igual",
                "short_note": "local",
            }
        ]
        if use_usd:
            sources.insert(
                0,
                {
                    "source_name": "amazon.com",
                    "source_type": "internacional",
                    "url": f"https://amazon.com/{item['item_uid']}",
                    "product_title": f"Producto amazon {index}",
                    "brand_detected": None,
                    "model_detected": None,
                    "price_found": 25,
                    "currency": "USD",
                    "vat_info": "no_visible",
                    "unit_basis": "unidad",
                    "package_basis": "unidad",
                    "compatibility": "exacto",
                    "usable_for_pricing": True,
                    "pricing_recommendation": "usar",
                    "rejection_reason": None,
                    "is_marketplace": True,
                    "is_international": True,
                    "condition_note": "nuevo",
                    "presentation_note": "igual",
                    "short_note": "internacional",
                },
            )
        return {
            "item_uid": item["item_uid"],
            "benchmark_code": item["benchmark_code"],
            "numero_item": item["numero_item"],
            "search_status": "matched",
            "tipo_ficha": "abierta",
            "marca_o_linea_detectada": None,
            "segmento_comercial_detectado": "industrial profesional",
            "requisito_critico": "cumplimiento funcional",
            "senales_de_cierre": [],
            "estrategia_busqueda": "equivalente_industrial",
            "lectura_comercial": "consumible industrial",
            "compatibility_level": "exacto" if use_usd else "equivalente",
            "source_summary": "Se encontraron fuentes comparables",
            "observaciones": "Benchmark sintetico valido",
            "alerts": [],
            "risks": [],
            "missing_critical_data": [],
            "inconsistencies_detected": [],
            "confidence": 0.86,
            "needs_human_review": False,
            "audit": {
                "decision_summary": "referencias comparables",
                "decisive_signals": ["descripcion", "unidad"],
                "selection_reason": "mejor precio viable",
                "equivalence_note": "equivalente razonable",
                "rejected_interpretations": [],
                "unresolved_doubts": [],
                "market_scope": "mixto" if use_usd else "local",
                "search_terms_used": [str(item["descripcion"])[:30]],
            },
            "sources": sources,
        }

    calls = []

    def fake_invoke(*, settings, system_prompt, user_payload):
        items = list(user_payload.get("items") or [])
        calls.append(
            {
                "count": len(items),
                "uids": [item.get("item_uid") for item in items],
                "has_candidates": [bool(item.get("candidates")) for item in items],
            }
        )
        payload = {
            "items": [
                _make_ai_item(item, use_usd=(len(calls) == 1 and index == 0))
                for index, item in enumerate(items)
            ],
            "global_notes": ["synthetic benchmark"],
        }
        return DummyAIResponse(json.dumps(payload))

    monkeypatch.setattr(web_app_module, "PROJECT_STORE", project_store)
    monkeypatch.setattr(web_app_module, "PROJECT_RUNTIME_STORE", runtime_store)
    monkeypatch.setattr(web_app_module, "RESULT_STORE", result_store)
    monkeypatch.setattr(web_app_module, "LAB_PRECEDENT_STORE", precedent_store)
    monkeypatch.setattr(web_app_module, "_BENCHMARK_JOB_THREADS", {})
    monkeypatch.setattr(web_app_module, "_BENCHMARK_CANCEL_FLAGS", {})
    monkeypatch.setattr(benchmark_service, "_build_search_retriever", lambda config: DummyRetriever())
    monkeypatch.setattr(benchmark_service, "fetch_fx_summary", lambda currency="COP": DummyFxSummary())
    benchmark_service._cached_fx_summary.cache_clear()
    monkeypatch.setattr(benchmark_service, "invoke_benchmark_ai_batch", fake_invoke)

    client = TestClient(web_app_module.app)

    start = client.post(
        f"/api/projects/{project['project_id']}/benchmark/start",
        json={
            "normalized_payload": normalized_payload,
            "benchmark_settings": {
                "provider": "deepseek",
                "api_key": "synthetic-key",
                "model": "deepseek-chat",
                "base_url": "https://api.deepseek.com",
                "ai_batch_size": 20,
                "allow_marketplace": True,
                "allow_international_refs": True,
                "import_markup_percent": 30,
            },
        },
    )

    assert start.status_code == 200
    assert start.json()["processing"]["status"] == "processing"

    final_snapshot = None
    for _ in range(120):
        response = client.get(f"/api/projects/{project['project_id']}/benchmark/status")
        assert response.status_code == 200
        snapshot = response.json()
        summary = (snapshot.get("summary") or {}).get("benchmark_summary") or {}
        if not snapshot.get("running") and summary.get("processed_rows") == 25:
            final_snapshot = snapshot
            break
        time.sleep(0.05)

    assert final_snapshot is not None

    benchmark_payload = final_snapshot["benchmark_payload"]
    assert benchmark_payload["summary"]["ai_resolved_rows"] == 25
    assert benchmark_payload["summary"]["fallback_rows"] == 0
    assert benchmark_payload["summary"]["processed_rows"] == 25
    assert benchmark_payload["summary"]["rows_total"] == 25
    assert benchmark_payload["summary"]["pending_rows"] == 0
    assert len(calls) == 2
    assert calls[0]["count"] == 20
    assert calls[1]["count"] == 5
    assert all(calls[0]["has_candidates"])

    usd_row = next(row for row in benchmark_payload["rows"] if row["item_uid"] == "item-001")
    assert usd_row["compatibility_level"] == "exacto"
    assert usd_row["trace"]["ai_used"] is True
    assert any(source.get("is_international") for source in usd_row["sources"])

    partial_row = next(row for row in benchmark_payload["rows"] if row["item_uid"] == "item-009")
    assert partial_row["search_status"] == "partial"
    assert partial_row["needs_human_review"] is True
    assert partial_row["costo_unitario_mercado"] == 14009.0

    budget_response = client.post(
        "/api/budget-study/current",
        json={
            "normalized_payload": normalized_payload,
            "benchmark_payload": benchmark_payload,
        },
    )

    assert budget_response.status_code == 200
    budget_payload = budget_response.json()
    assert budget_payload["summary"]["rows_total"] == 25
    assert budget_payload["summary"]["rows_with_market_cost"] >= 24


def test_project_runtime_state_store_retries_permission_error_once(monkeypatch, tmp_path):
    store = ProjectRuntimeStateStore(tmp_path / "runtime")
    original_replace = Path.replace
    attempts = {"count": 0}

    def flaky_replace(self, target):
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise PermissionError("temporary lock")
        return original_replace(self, target)

    monkeypatch.setattr(Path, "replace", flaky_replace)

    saved = store.save("project-demo", {"processing": {"status": "processing", "stage": "Benchmark"}})

    assert saved["processing"]["stage"] == "Benchmark"
    loaded = store.load("project-demo")
    assert loaded["processing"]["status"] == "processing"
    assert attempts["count"] >= 2


def test_project_runtime_state_store_retries_permission_error_on_load(monkeypatch, tmp_path):
    store = ProjectRuntimeStateStore(tmp_path / "runtime")
    saved = store.save("project-demo", {"processing": {"status": "processing", "stage": "Benchmark"}})
    target_path = tmp_path / "runtime" / "project-demo.json"
    original_read_text = Path.read_text
    attempts = {"count": 0}

    def flaky_read_text(self, *args, **kwargs):
        if self == target_path and attempts["count"] == 0:
            attempts["count"] += 1
            raise PermissionError("temporary read lock")
        return original_read_text(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", flaky_read_text)

    loaded = store.load("project-demo")

    assert loaded["processing"]["stage"] == "Benchmark"
    assert attempts["count"] == 1


def test_project_runtime_state_store_retries_permission_error_on_delete(monkeypatch, tmp_path):
    store = ProjectRuntimeStateStore(tmp_path / "runtime")
    store.save("project-demo", {"processing": {"status": "processing", "stage": "Benchmark"}})
    target_path = tmp_path / "runtime" / "project-demo.json"
    original_unlink = Path.unlink
    attempts = {"count": 0}

    def flaky_unlink(self, *args, **kwargs):
        if self == target_path and attempts["count"] == 0:
            attempts["count"] += 1
            raise PermissionError("temporary delete lock")
        return original_unlink(self, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", flaky_unlink)

    store.delete("project-demo")

    assert attempts["count"] == 1
    assert not target_path.exists()


def test_reprocess_clears_downstream_runtime_before_rebuilding(monkeypatch, tmp_path):
    project_store = ProjectStore(tmp_path / "projects")
    runtime_store = ProjectRuntimeStateStore(tmp_path / "runtime")
    project = project_store.create(name="Proyecto reproceso")
    source_path = tmp_path / "demo.xlsx"
    source_path.write_bytes(b"demo")
    runtime_store.save(
        project["project_id"],
        {
            "normalized_payload": _sample_normalized_payload(),
            "benchmark_payload": {"module": "benchmark", "rows": [{"item_uid": "x"}]},
            "budget_payload": _sample_budget_payload(),
            "processing": {"status": "processing", "stage": "Benchmark", "detail": "En curso"},
        },
    )

    monkeypatch.setattr(project_store, "iter_source_file_paths", lambda project_id: [(source_path, "demo.xlsx")])
    monkeypatch.setattr(web_app_module, "PROJECT_STORE", project_store)
    monkeypatch.setattr(web_app_module, "PROJECT_RUNTIME_STORE", runtime_store)
    monkeypatch.setattr(
        web_app_module,
        "_process_document_with_policy",
        lambda **kwargs: {
            "file_name": "demo.xlsx",
            "uploaded_file_name": "demo.xlsx",
            "processing_summary": {"entities_extracted": 1},
            "acceptance_summary": {"overall_status": "accepted"},
            "extracted_entities": [{"entity_index": 1}],
        },
    )

    client = TestClient(web_app_module.app)
    response = client.post(f"/api/projects/{project['project_id']}/reprocess", json={})

    assert response.status_code == 200
    persisted = runtime_store.load(project["project_id"])
    assert persisted["normalized_payload"] is None
    assert persisted["benchmark_payload"] is None
    assert persisted["budget_payload"] is None
    assert persisted["benchmark_cancel_requested"] is True
    assert persisted["benchmark_job_token"] is None
    assert persisted["processing"]["stage"] == "Extracción"


def test_pdf_escalation_keeps_deterministic_when_quality_is_good():
    decision = _decide_pdf_escalation(
        {
            "processing_summary": {
                "entities_extracted": 100,
                "usable_full_entities": 97,
                "usable_partial_entities": 3,
                "warnings_count": 3,
            },
            "acceptance_summary": {"overall_status": "accepted"},
        }
    )

    assert decision["target_policy"] == "deterministic_focused"


def test_pdf_escalation_moves_to_measured_for_moderate_issues():
    decision = _decide_pdf_escalation(
        {
            "processing_summary": {
                "entities_extracted": 20,
                "usable_full_entities": 15,
                "usable_partial_entities": 5,
                "warnings_count": 5,
            },
            "acceptance_summary": {"overall_status": "partial_review"},
        }
    )

    assert decision["target_policy"] == "ai_measured"


def test_pdf_escalation_moves_to_aggressive_for_poor_quality():
    decision = _decide_pdf_escalation(
        {
            "processing_summary": {
                "entities_extracted": 10,
                "usable_full_entities": 3,
                "usable_partial_entities": 7,
                "warnings_count": 14,
            },
            "acceptance_summary": {"overall_status": "partial_review"},
        }
    )

    assert decision["target_policy"] == "ai_aggressive"


def test_lab_precedent_store_appends_and_lists_recent(tmp_path):
    store = LabPrecedentStore(tmp_path / "lab")

    first = store.append({"file_name": "uno.pdf", "executed_policy": "ai_measured"})
    second = store.append({"file_name": "dos.pdf", "executed_policy": "ai_aggressive"})
    listed = store.list_recent()

    assert listed[0]["file_name"] == "dos.pdf"
    assert listed[1]["file_name"] == "uno.pdf"
    assert first["logged_at"]
    assert second["logged_at"]


def test_lab_shortfall_and_delta_are_human_readable():
    before = {
        "processing_summary": {
            "entities_extracted": 10,
            "usable_full_entities": 6,
            "usable_partial_entities": 4,
            "warnings_count": 5,
        },
        "acceptance_summary": {"overall_status": "partial_review"},
        "lab_metrics": {"processing_seconds": 2.4},
    }
    after = {
        "processing_summary": {
            "entities_extracted": 10,
            "usable_full_entities": 9,
            "usable_partial_entities": 1,
            "warnings_count": 1,
        },
        "acceptance_summary": {"overall_status": "accepted"},
        "lab_metrics": {"processing_seconds": 2.9},
    }
    decision = {"reasons": ["La calidad fue insuficiente para aceptar solo la corrida determinística."]}

    reasons = _explain_deterministic_shortfall(before, decision)
    delta = _describe_policy_delta(before, after)

    assert any("entidades parciales" in item.lower() for item in reasons)
    assert any("warnings" in item.lower() for item in reasons)
    assert any("entidades útiles" in item.lower() for item in delta)
    assert any("tiempo" in item.lower() for item in delta)


def test_excel_ai_comparison_helpers_are_conservative():
    assert _should_compare_excel_against_deterministic({"available": True, "manual_mode": True, "auto_mode": False}) is True
    assert _should_compare_excel_against_deterministic({"available": True, "manual_mode": False, "auto_mode": True}) is True
    assert _should_compare_excel_against_deterministic({"available": True, "manual_mode": False, "auto_mode": False}) is False
    assert _disabled_ai_runtime()["available"] is False
