from __future__ import annotations

import html
import json
import tempfile
import threading
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import Body, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from pypdf import PdfReader, PdfWriter

from docpipe.ai.contracts import AIExtractionRequest, AIResolutionRequest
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
from docpipe.application.excel_pipeline import ExcelDocumentPipeline
from docpipe.benchmark.ai_providers import (
    BenchmarkAISettings,
    benchmark_provider_defaults,
    invoke_benchmark_ai_batch,
    provider_model_choices,
)
from docpipe.benchmark.service import (
    DEFAULT_BENCHMARK_CONFIG,
    BenchmarkConfig,
    _parse_json_object,
    build_benchmark_payload,
    format_benchmark_payload,
)
from docpipe.budget_study.service import build_budget_study_payload, format_budget_study_payload
from docpipe.core.config import load_pipeline_config
from docpipe.core.exceptions import PipelineError
from docpipe.core.logging import PipelineLogger
from docpipe.core.models import CellData, PipelineArtifacts, SheetData, SheetSummary
from docpipe.core.utils import compact_text, parse_number_like
from docpipe.excel.detection.table_detector import detect_regions_with_diagnostics
from docpipe.excel.extraction.entity_extractor import EntityExtractor
from docpipe.excel.readers.factory import WorkbookReaderFactory
from docpipe.normalization.service import (
    build_manual_normalized_payload,
    format_normalized_payload,
    normalize_extraction_payload,
    parse_manual_normalization_workbook,
)
from docpipe.application.result_serializer import serialize_sheet_summary
from docpipe.validation.validators import ValidationEngine
from docpipe.pdf.docling_adapter import DoclingExtraction, DoclingPdfAdapter, DoclingSettings, DoclingTable
from docpipe.pdf.models import PDFDocumentData
from docpipe.pdf.pdf_pipeline import PDFDocumentPipeline
from docpipe.pdf.readers.native_reader import NativePDFReader
from docpipe.pdf.result_serializer import serialize_pdf_pipeline_result
from docpipe.web.ai_settings_store import AISettingsStore
from docpipe.web.exporter import (
    export_benchmark_table_to_excel,
    export_budget_study_workbook,
    export_final_tables_to_excel,
    export_normalization_template_workbook,
    export_normalized_table_to_excel,
    export_payload_to_excel,
)
from docpipe.web.fx_service import fetch_fx_summary
from docpipe.web.lab_log_store import LabPrecedentStore
from docpipe.web.number_format_store import NumberFormatStore
from docpipe.web.project_store import ProjectStore
from docpipe.web.project_runtime_state_store import ProjectRuntimeStateStore
from docpipe.web.runtime_store import ResultStore
from docpipe.web.user_settings_store import UserSettingsStore
from docpipe.web.agent_ui import render_agent_page
from docpipe.web.lab_ui import render_lab_page
from docpipe.web.user_ui import render_user_page


BASE_DIR = Path(__file__).resolve().parents[3]
DEFAULT_CONFIG_PATH = BASE_DIR / "config" / "excel_items.rules.json"
PDF_CONFIG_PATH = BASE_DIR / "config" / "pdf_items.rules.json"
RESULT_STORE = ResultStore(BASE_DIR / ".runtime-results")
PROJECT_STORE = ProjectStore(BASE_DIR / ".runtime-projects")
AI_SETTINGS_STORE = AISettingsStore(BASE_DIR / ".runtime-settings" / "ai.json")
NUMBER_FORMAT_STORE = NumberFormatStore(BASE_DIR / ".runtime-settings" / "number_format.json")
LAB_PRECEDENT_STORE = LabPrecedentStore(BASE_DIR / ".runtime-lab-logs")
USER_SETTINGS_STORE = UserSettingsStore(BASE_DIR / ".runtime-settings" / "user_settings.json")
PROJECT_RUNTIME_STORE = ProjectRuntimeStateStore(BASE_DIR / ".runtime-project-state")

_BENCHMARK_JOB_LOCK = threading.RLock()
_BENCHMARK_JOB_THREADS: dict[str, threading.Thread] = {}
_BENCHMARK_CANCEL_FLAGS: dict[str, threading.Event] = {}

app = FastAPI(title="Document Pipeline Excel/PDF UI", version="1.1.0")

_LEGACY_BENCHMARK_MODELS: dict[str, set[str]] = {
    "gemini": {
        "gemini-2.0-flash",
        "gemini-2.0-flash-lite",
    }
}


_PIPELINE_AI_PROVIDER_DEFAULTS: dict[str, dict[str, str]] = {
    "deepseek": {
        "model": "deepseek-chat",
        "base_url": "https://api.deepseek.com",
    },
    "gemini": {
        "model": "gemini-3-flash-preview",
        "base_url": "https://generativelanguage.googleapis.com",
    },
    "openai": {
        "model": "gpt-4o-mini",
        "base_url": "https://api.openai.com/v1",
    },
    "claude": {
        "model": "claude-sonnet-4-20250514",
        "base_url": "https://api.anthropic.com/v1",
    },
    "disabled": {
        "model": "",
        "base_url": "",
    },
}


_PIPELINE_AI_PROVIDER_LABELS: dict[str, str] = {
    "deepseek": "DeepSeek",
    "gemini": "Gemini",
    "openai": "OpenAI",
    "claude": "Claude",
    "disabled": "Sin IA",
}


_PDF_RESCUE_DEFAULTS: dict[str, Any] = {
    "enabled": False,
    "provider": "docling",
    "base_url": "http://127.0.0.1:5001",
    "api_key": "",
    "timeout_seconds": 120,
    "ocr_mode": "auto",
    "table_mode": "accurate",
}
_DOCLING_DIRECT_MAX_PAGES_TEXT = 5
_DOCLING_CHUNK_PAGES_TEXT = 4
_DOCLING_DIRECT_MAX_PAGES_OCR = 1
_DOCLING_CHUNK_PAGES_OCR = 2


def _normalize_benchmark_provider_name(value: Any, default: str = "gemini") -> str:
    provider = str(value or default).strip().lower()
    return provider or default


def _normalize_pipeline_ai_provider_name(value: Any, default: str = "deepseek") -> str:
    provider = str(value or default).strip().lower()
    return provider if provider in _PIPELINE_AI_PROVIDER_DEFAULTS else default


def _pipeline_ai_provider_defaults(provider: Any) -> dict[str, str]:
    normalized = _normalize_pipeline_ai_provider_name(provider, default="disabled")
    return dict(_PIPELINE_AI_PROVIDER_DEFAULTS.get(normalized) or _PIPELINE_AI_PROVIDER_DEFAULTS["disabled"])


def _sanitize_pdf_rescue_settings(payload: dict[str, Any] | None, *, current: dict[str, Any] | None = None) -> dict[str, Any]:
    source = {**_PDF_RESCUE_DEFAULTS, **(current or {}), **(payload or {})}
    provider = str(source.get("provider") or "docling").strip().lower()
    if provider not in {"docling", "disabled"}:
        provider = "docling"
    if provider == "disabled":
        source["enabled"] = False
    timeout_seconds = _intish(source.get("timeout_seconds"), default=int(_PDF_RESCUE_DEFAULTS["timeout_seconds"]))
    timeout_seconds = min(max(timeout_seconds, 15), 300)
    ocr_mode = str(source.get("ocr_mode") or "auto").strip().lower()
    if ocr_mode not in {"auto", "on", "force", "off"}:
        ocr_mode = "auto"
    table_mode = str(source.get("table_mode") or "accurate").strip().lower()
    if table_mode not in {"accurate", "fast"}:
        table_mode = "accurate"
    return {
        "enabled": _boolish(source.get("enabled"), default=False) and provider != "disabled",
        "provider": provider,
        "base_url": str(source.get("base_url") or _PDF_RESCUE_DEFAULTS["base_url"]).strip() or _PDF_RESCUE_DEFAULTS["base_url"],
        "api_key": str(source.get("api_key") or "").strip(),
        "timeout_seconds": timeout_seconds,
        "ocr_mode": ocr_mode,
        "table_mode": table_mode,
    }


def _public_pdf_rescue_settings(settings: dict[str, Any] | None) -> dict[str, Any]:
    sanitized = _sanitize_pdf_rescue_settings(settings or {})
    return {
        **sanitized,
        "api_key_configured": bool(sanitized.get("api_key")),
        "api_key": "",
    }


def _build_docling_settings(settings: dict[str, Any] | None) -> DoclingSettings:
    sanitized = _sanitize_pdf_rescue_settings(settings or {})
    return DoclingSettings(
        enabled=bool(sanitized.get("enabled")),
        base_url=str(sanitized.get("base_url") or _PDF_RESCUE_DEFAULTS["base_url"]),
        api_key=str(sanitized.get("api_key") or ""),
        timeout_seconds=int(sanitized.get("timeout_seconds") or _PDF_RESCUE_DEFAULTS["timeout_seconds"]),
        ocr_mode=str(sanitized.get("ocr_mode") or "auto"),
        table_mode=str(sanitized.get("table_mode") or "accurate"),
    )


def _build_pdf_rescue_runtime(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    saved = AI_SETTINGS_STORE.load().get("pdf_rescue", {})
    incoming = dict(payload or {})
    nested = incoming.get("pdf_rescue") if isinstance(incoming.get("pdf_rescue"), dict) else {}
    flat = {
        "enabled": incoming.get("pdf_rescue_enabled", nested.get("enabled")),
        "provider": incoming.get("pdf_rescue_provider", nested.get("provider")),
        "base_url": incoming.get("docling_base_url", nested.get("base_url")),
        "api_key": incoming.get("docling_api_key", nested.get("api_key")),
        "timeout_seconds": incoming.get("docling_timeout_seconds", nested.get("timeout_seconds")),
        "ocr_mode": incoming.get("docling_ocr_mode", nested.get("ocr_mode")),
        "table_mode": incoming.get("docling_table_mode", nested.get("table_mode")),
    }
    cleaned_flat = {key: value for key, value in flat.items() if value is not None}
    return _sanitize_pdf_rescue_settings(cleaned_flat, current=saved if isinstance(saved, dict) else {})


def _resolve_pipeline_ai_model(provider: str, requested_model: Any = "", saved_model: Any = "", saved_provider: Any = "") -> str:
    if provider == "disabled":
        return ""
    normalized_provider = _normalize_pipeline_ai_provider_name(provider, default="deepseek")
    saved_provider_name = _normalize_pipeline_ai_provider_name(saved_provider, default="disabled")
    defaults = _pipeline_ai_provider_defaults(normalized_provider)
    requested = str(requested_model or "").strip()
    saved = str(saved_model or "").strip() if saved_provider_name == normalized_provider else ""
    stale_default_models = {
        str(values.get("model") or "").strip()
        for key, values in _PIPELINE_AI_PROVIDER_DEFAULTS.items()
        if key != normalized_provider and str(values.get("model") or "").strip()
    }
    if requested and requested not in stale_default_models:
        return requested
    if saved:
        return saved
    return str(defaults.get("model") or "").strip()


def _resolve_pipeline_ai_base_url(provider: str, requested_base_url: Any = "", saved_base_url: Any = "", saved_provider: Any = "") -> str:
    if provider == "disabled":
        return ""
    normalized_provider = _normalize_pipeline_ai_provider_name(provider, default="deepseek")
    saved_provider_name = _normalize_pipeline_ai_provider_name(saved_provider, default="disabled")
    defaults = _pipeline_ai_provider_defaults(normalized_provider)
    requested = str(requested_base_url or "").strip()
    saved = str(saved_base_url or "").strip() if saved_provider_name == normalized_provider else ""
    stale_default_urls = {
        str(values.get("base_url") or "").strip()
        for key, values in _PIPELINE_AI_PROVIDER_DEFAULTS.items()
        if key != normalized_provider and str(values.get("base_url") or "").strip()
    }
    if requested and requested not in stale_default_urls:
        return requested
    if saved:
        return saved
    return str(defaults.get("base_url") or "").strip()


def _resolve_benchmark_model(provider: str, requested_model: Any = "", saved_model: Any = "") -> str:
    normalized_provider = _normalize_benchmark_provider_name(provider)
    legacy_models = _LEGACY_BENCHMARK_MODELS.get(normalized_provider, set())
    candidate_model = str(requested_model or "").strip()
    fallback_model = str(saved_model or "").strip()
    if candidate_model and candidate_model not in legacy_models:
        return candidate_model
    if fallback_model and fallback_model not in legacy_models:
        return fallback_model
    return str(benchmark_provider_defaults(normalized_provider).get("model") or "").strip()


def _sanitize_project_benchmark_settings(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    saved = dict(USER_SETTINGS_STORE.load().get("benchmark") or {})
    incoming = dict(payload or {})
    provider = _normalize_benchmark_provider_name(incoming.get("provider") or saved.get("provider") or "gemini")
    defaults = benchmark_provider_defaults(provider)
    saved_provider = _normalize_benchmark_provider_name(saved.get("provider") or provider)
    saved_for_provider = saved if saved_provider == provider else {}
    alternate_countries = _listish(
        incoming.get("alternate_countries"),
        default=saved.get("alternate_countries", DEFAULT_BENCHMARK_CONFIG.alternate_countries),
    )
    return {
        "provider": provider,
        "api_key": str(incoming.get("api_key") or "").strip(),
        "model": _resolve_benchmark_model(provider, incoming.get("model"), saved_for_provider.get("model")),
        "base_url": str(
            incoming.get("base_url")
            or saved_for_provider.get("base_url")
            or defaults.get("base_url")
            or ""
        ).strip(),
        "country_focus": str(
            incoming.get("country_focus")
            or saved.get("country_focus")
            or DEFAULT_BENCHMARK_CONFIG.country_focus
        ),
        "alternate_countries": list(alternate_countries),
        "allow_international_refs": _boolish(
            incoming.get("allow_international_refs"),
            default=bool(saved.get("allow_international_refs", DEFAULT_BENCHMARK_CONFIG.allow_international_refs)),
        ),
        "import_markup_percent": _floatish(
            incoming.get("import_markup_percent"),
            default=float(saved.get("import_markup_percent", DEFAULT_BENCHMARK_CONFIG.import_markup_percent)),
        ),
        "allow_marketplace": _boolish(
            incoming.get("allow_marketplace"),
            default=bool(saved.get("allow_marketplace", DEFAULT_BENCHMARK_CONFIG.allow_marketplace)),
        ),
        "minimum_compatibility": str(
            incoming.get("minimum_compatibility")
            or saved.get("minimum_compatibility")
            or DEFAULT_BENCHMARK_CONFIG.minimum_compatibility
        ),
        "confidence_threshold": _floatish(
            incoming.get("confidence_threshold"),
            default=float(saved.get("confidence_threshold", DEFAULT_BENCHMARK_CONFIG.confidence_threshold)),
        ),
        "ai_batch_size": max(
            1,
            min(
                20,
                _intish(
                    incoming.get("ai_batch_size"),
                    default=int(saved.get("ai_batch_size", DEFAULT_BENCHMARK_CONFIG.ai_batch_size)),
                ),
            ),
        ),
        "target_sources_per_item": _intish(
            incoming.get("target_sources_per_item"),
            default=int(saved.get("target_sources_per_item", DEFAULT_BENCHMARK_CONFIG.target_sources_per_item)),
        ),
    }


def build_excel_pipeline(
    ai_runtime: dict[str, Any] | None = None,
    *,
    lab_policy: str = "deterministic_focused",
) -> ExcelDocumentPipeline:
    raw_config = json.loads(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))
    provider = None
    normalized_policy = (lab_policy or "deterministic_focused").strip().lower()
    if ai_runtime and ai_runtime.get("available"):
        manual_mode = bool(ai_runtime.get("manual_mode"))
        auto_mode = bool(ai_runtime.get("auto_mode"))
        if normalized_policy in {"ai_measured", "ai_aggressive"}:
            manual_mode = True
            auto_mode = True
        raw_config["ai_assist"] = {
            **raw_config.get("ai_assist", {}),
            "enabled": True,
            "enable_header_resolution": manual_mode,
            "enable_auto_reliability_assist": auto_mode,
        }
        if normalized_policy == "ai_measured":
            raw_config["ai_assist"]["minimum_confidence_for_manual_review"] = min(
                float(raw_config["ai_assist"].get("minimum_confidence_for_manual_review", 0.7)),
                0.55,
            )
        elif normalized_policy == "ai_aggressive":
            raw_config["ai_assist"]["minimum_confidence_for_manual_review"] = min(
                float(raw_config["ai_assist"].get("minimum_confidence_for_manual_review", 0.7)),
                0.35,
            )
            raw_config["ai_assist"]["auto_reliability_warning_codes"] = [
                "missing_required_fields",
                "missing_economic_fields",
                "low_header_confidence",
                "ambiguous_candidates",
            ]
        provider = _build_ai_provider(ai_runtime)
    config = load_pipeline_config(data=raw_config)
    return ExcelDocumentPipeline(config=config, ai_provider=provider, lab_policy=lab_policy)


def build_pdf_pipeline(
    ai_runtime: dict[str, Any] | None = None,
    *,
    lab_policy: str = "deterministic_focused",
) -> PDFDocumentPipeline:
    raw_config = json.loads(PDF_CONFIG_PATH.read_text(encoding="utf-8"))
    provider = None
    normalized_policy = (lab_policy or "deterministic_focused").strip().lower()
    if ai_runtime and ai_runtime.get("available"):
        manual_mode = bool(ai_runtime.get("manual_mode"))
        auto_mode = bool(ai_runtime.get("auto_mode"))
        if normalized_policy in {"ai_measured", "ai_aggressive"}:
            manual_mode = True
            auto_mode = True
        raw_config["ai_assist"] = {
            **raw_config.get("ai_assist", {}),
            "enabled": True,
            "enable_header_resolution": manual_mode,
            "enable_auto_reliability_assist": auto_mode,
        }
        if normalized_policy == "ai_measured":
            raw_config["ai_assist"]["minimum_confidence_for_manual_review"] = min(
                float(raw_config["ai_assist"].get("minimum_confidence_for_manual_review", 0.7)),
                0.55,
            )
        elif normalized_policy == "ai_aggressive":
            raw_config["ai_assist"]["minimum_confidence_for_manual_review"] = min(
                float(raw_config["ai_assist"].get("minimum_confidence_for_manual_review", 0.7)),
                0.35,
            )
            raw_config["ai_assist"]["auto_reliability_warning_codes"] = [
                "missing_required_fields",
                "missing_economic_fields",
                "low_header_confidence",
                "ambiguous_candidates",
            ]
        provider = _build_ai_provider(ai_runtime)
    config = load_pipeline_config(data=raw_config)
    return PDFDocumentPipeline(config=config, ai_provider=provider, lab_policy=lab_policy)


def build_document_pipeline(
    file_type: str,
    ai_runtime: dict[str, Any] | None = None,
    *,
    pdf_lab_policy: str = "deterministic_focused",
) -> Any:
    return (
        build_pdf_pipeline(ai_runtime=ai_runtime, lab_policy=pdf_lab_policy)
        if file_type == "pdf"
        else build_excel_pipeline(ai_runtime=ai_runtime, lab_policy=pdf_lab_policy)
    )


def build_pipeline(ai_runtime: dict[str, Any] | None = None) -> ExcelDocumentPipeline:
    return build_excel_pipeline(ai_runtime=ai_runtime)


def _build_ai_provider(ai_runtime: dict[str, Any]) -> Any | None:
    if not ai_runtime.get("available"):
        return None
    provider_name = str(ai_runtime.get("provider") or "").strip().lower()
    api_key = str(ai_runtime.get("api_key") or "").strip()
    if not api_key:
        return None
    if provider_name == "deepseek":
        return DeepSeekAIProvider(
            DeepSeekSettings(
                api_key=api_key,
                model=str(ai_runtime.get("model") or "deepseek-chat"),
                base_url=str(ai_runtime.get("base_url") or "https://api.deepseek.com"),
                timeout_seconds=30,
            )
        )
    if provider_name == "gemini":
        return GeminiAIProvider(
            GeminiSettings(
                api_key=api_key,
                model=str(ai_runtime.get("model") or "gemini-3-flash-preview"),
                base_url=str(ai_runtime.get("base_url") or "https://generativelanguage.googleapis.com"),
                timeout_seconds=30,
            )
        )
    if provider_name == "openai":
        return OpenAIAIProvider(
            OpenAISettings(
                api_key=api_key,
                model=str(ai_runtime.get("model") or "gpt-4o-mini"),
                base_url=str(ai_runtime.get("base_url") or "https://api.openai.com/v1"),
                timeout_seconds=30,
            )
        )
    if provider_name == "claude":
        return ClaudeAIProvider(
            ClaudeSettings(
                api_key=api_key,
                model=str(ai_runtime.get("model") or "claude-sonnet-4-20250514"),
                base_url=str(ai_runtime.get("base_url") or "https://api.anthropic.com/v1"),
                timeout_seconds=30,
            )
        )
    return None


def _count_entities_with_economic_signal(result: dict[str, Any]) -> int:
    count = 0
    for entity in result.get("extracted_entities", []) or []:
        raw_data = entity.get("raw_data") or {}
        if any(
            raw_data.get(field) not in (None, "", 0, 0.0)
            for field in ("precio_unitario", "precio_referencia", "valor_total")
        ):
            count += 1
    return count


def _is_result_inadequate_for_ai_rescue(result: dict[str, Any]) -> bool:
    summary = result.get("processing_summary") or {}
    acceptance = result.get("acceptance_summary") or {}
    status = str(acceptance.get("overall_status") or "")
    entities = int(summary.get("entities_extracted", 0) or 0)
    full_entities = int(summary.get("usable_full_entities", 0) or 0)
    partial_entities = int(summary.get("usable_partial_entities", 0) or 0)
    warnings = int(summary.get("warnings_count", 0) or 0)
    economic_entities = _count_entities_with_economic_signal(result)
    if entities == 0:
        return True
    if status == "rejected":
        return True
    if full_entities == 0 and partial_entities <= 3:
        return True
    if warnings >= 8 and full_entities == 0:
        return True
    if economic_entities == 0 and full_entities <= 1:
        return True
    return False


def _processing_quality_score(result: dict[str, Any]) -> float:
    summary = result.get("processing_summary") or {}
    acceptance = result.get("acceptance_summary") or {}
    status = str(acceptance.get("overall_status") or "")
    entities = int(summary.get("entities_extracted", 0) or 0)
    full_entities = int(summary.get("usable_full_entities", 0) or 0)
    partial_entities = int(summary.get("usable_partial_entities", 0) or 0)
    warnings = int(summary.get("warnings_count", 0) or 0)
    economic_entities = _count_entities_with_economic_signal(result)
    status_bonus = {"accepted": 12.0, "partial_review": 4.0, "rejected": 0.0}.get(status, 0.0)
    return (
        full_entities * 10.0
        + partial_entities * 4.0
        + economic_entities * 3.0
        + entities * 0.5
        + status_bonus
        - warnings * 1.25
    )


def _result_has_docling_rescue(result: dict[str, Any]) -> bool:
    rescue = result.get("pdf_rescue") or {}
    return bool(rescue.get("used") and rescue.get("provider") == "docling")


def _pdf_result_has_readable_text(result: dict[str, Any]) -> bool:
    for page in result.get("pages") or []:
        excerpt = compact_text(page.get("text_excerpt") or page.get("text") or "")
        if len(excerpt) >= 60:
            return True
    return False


def _resolve_docling_settings_for_result(
    base_result: dict[str, Any],
    pdf_rescue_runtime: dict[str, Any],
) -> DoclingSettings:
    settings = _build_docling_settings(pdf_rescue_runtime)
    if settings.ocr_mode == "auto":
        effective_mode = "off" if _pdf_result_has_readable_text(base_result) else "on"
        settings = replace(settings, ocr_mode=effective_mode)
    return settings


def _offset_docling_extraction_pages(extraction: DoclingExtraction, page_offset: int) -> DoclingExtraction:
    if page_offset <= 0:
        return extraction
    tables = [
        DoclingTable(
            table_id=table.table_id,
            rows=table.rows,
            page_number=(table.page_number + page_offset) if table.page_number is not None else None,
            source_format=table.source_format,
            caption=table.caption,
            metadata=dict(table.metadata),
        )
        for table in extraction.tables
    ]
    metadata = dict(extraction.metadata)
    metadata["page_offset"] = page_offset
    return DoclingExtraction(
        provider=extraction.provider,
        status=extraction.status,
        tables=tables,
        markdown=extraction.markdown,
        text=extraction.text,
        errors=list(extraction.errors),
        raw_response=dict(extraction.raw_response),
        metadata=metadata,
    )


def _split_pdf_for_docling(temp_path: Path, *, chunk_pages: int) -> list[tuple[Path, int]]:
    reader = PdfReader(str(temp_path))
    total_pages = len(reader.pages)
    chunks: list[tuple[Path, int]] = []
    for start in range(0, total_pages, max(chunk_pages, 1)):
        writer = PdfWriter()
        end = min(start + max(chunk_pages, 1), total_pages)
        for page_index in range(start, end):
            writer.add_page(reader.pages[page_index])
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as handle:
            writer.write(handle)
            chunk_path = Path(handle.name)
        chunks.append((chunk_path, start))
    return chunks


def _docling_chunk_strategy(settings: DoclingSettings) -> tuple[int, int]:
    if settings.ocr_mode in {"on", "force"}:
        return _DOCLING_DIRECT_MAX_PAGES_OCR, _DOCLING_CHUNK_PAGES_OCR
    return _DOCLING_DIRECT_MAX_PAGES_TEXT, _DOCLING_CHUNK_PAGES_TEXT


def _merge_docling_chunk_results(
    extractions: list[DoclingExtraction],
    *,
    chunked: bool,
    chunks_total: int,
    effective_ocr_mode: str,
) -> DoclingExtraction:
    tables: list[DoclingTable] = []
    markdown_parts: list[str] = []
    text_parts: list[str] = []
    errors: list[str] = []
    raw_chunks: list[dict[str, Any]] = []
    successful_chunks = 0

    for extraction in extractions:
        tables.extend(extraction.tables)
        if extraction.markdown:
            markdown_parts.append(extraction.markdown)
        if extraction.text:
            text_parts.append(extraction.text)
        errors.extend(extraction.errors)
        raw_chunks.append(extraction.raw_response)
        if extraction.tables:
            successful_chunks += 1

    status = "success" if successful_chunks else "error"
    return DoclingExtraction(
        provider="docling",
        status=status,
        tables=tables,
        markdown="\n\n".join(part for part in markdown_parts if part),
        text="\n\n".join(part for part in text_parts if part),
        errors=errors,
        raw_response={
            "status": status,
            "chunked": chunked,
            "chunks_total": chunks_total,
            "successful_chunks": successful_chunks,
            "chunks": raw_chunks,
        },
        metadata={
            "chunked": chunked,
            "chunks_total": chunks_total,
            "successful_chunks": successful_chunks,
            "effective_ocr_mode": effective_ocr_mode,
        },
    )


def _extract_docling_chunk_with_fallback(
    adapter: DoclingPdfAdapter,
    settings: DoclingSettings,
    chunk_path: Path,
    *,
    page_offset: int,
    chunk_number: int,
) -> list[DoclingExtraction]:
    try:
        extraction = adapter.extract(chunk_path)
        extraction = _offset_docling_extraction_pages(extraction, page_offset)
        extraction.raw_response = {
            "chunk_number": chunk_number,
            "page_offset": page_offset,
            "status": extraction.status,
            "tables_detected": len(extraction.tables),
            "raw_response": extraction.raw_response,
        }
        return [extraction]
    except Exception as exc:
        page_count = len(PdfReader(str(chunk_path)).pages)
        if page_count <= 1:
            return [
                DoclingExtraction(
                    provider="docling",
                    status="error",
                    tables=[],
                    errors=[f"Chunk {chunk_number} failed: {exc}"],
                    raw_response={
                        "chunk_number": chunk_number,
                        "page_offset": page_offset,
                        "status": "error",
                        "error": str(exc),
                    },
                    metadata={"page_offset": page_offset},
                )
            ]

        nested_results: list[DoclingExtraction] = []
        nested_chunks = _split_pdf_for_docling(chunk_path, chunk_pages=1)
        try:
            for nested_index, (nested_path, nested_offset) in enumerate(nested_chunks, start=1):
                nested_results.extend(
                    _extract_docling_chunk_with_fallback(
                        adapter,
                        settings,
                        nested_path,
                        page_offset=page_offset + nested_offset,
                        chunk_number=int(f"{chunk_number}{nested_index}"),
                    )
                )
        finally:
            for nested_path, _ in nested_chunks:
                if nested_path.exists():
                    nested_path.unlink(missing_ok=True)
        return nested_results


def _run_docling_extract(settings: DoclingSettings, temp_path: Path) -> DoclingExtraction:
    adapter = DoclingPdfAdapter(settings)
    page_count = len(PdfReader(str(temp_path)).pages)
    direct_max_pages, chunk_pages = _docling_chunk_strategy(settings)
    if page_count <= direct_max_pages:
        try:
            extraction = adapter.extract(temp_path)
            extraction.metadata.setdefault("chunked", False)
            extraction.metadata.setdefault("chunks_total", 1)
            extraction.metadata.setdefault("successful_chunks", 1 if extraction.tables else 0)
            extraction.metadata.setdefault("effective_ocr_mode", settings.ocr_mode)
            return extraction
        except Exception:
            if page_count <= 1:
                raise
            chunk_pages = 1
    else:
        chunk_pages = max(chunk_pages, 1)

    chunk_paths = _split_pdf_for_docling(temp_path, chunk_pages=chunk_pages)
    chunk_results: list[DoclingExtraction] = []
    try:
        for chunk_number, (chunk_path, page_offset) in enumerate(chunk_paths, start=1):
            chunk_results.extend(
                _extract_docling_chunk_with_fallback(
                    adapter,
                    settings,
                    chunk_path,
                    page_offset=page_offset,
                    chunk_number=chunk_number,
                )
            )
    finally:
        for chunk_path, _ in chunk_paths:
            if chunk_path.exists():
                chunk_path.unlink(missing_ok=True)

    return _merge_docling_chunk_results(
        chunk_results,
        chunked=True,
        chunks_total=len(chunk_results),
        effective_ocr_mode=settings.ocr_mode,
    )


def _run_docling_pdf_rescue(
    *,
    temp_path: Path,
    base_result: dict[str, Any],
    pdf_rescue_runtime: dict[str, Any],
    source_name: str,
) -> dict[str, Any] | None:
    settings = _resolve_docling_settings_for_result(base_result, pdf_rescue_runtime)
    if not settings.enabled:
        return None
    try:
        extraction = _run_docling_extract(settings, temp_path)
    except Exception as exc:
        _annotate_docling_rescue_failure(base_result, pdf_rescue_runtime, str(exc))
        return None
    result = _build_pdf_result_from_docling_extraction(
        temp_path=temp_path,
        source_name=source_name,
        extraction=extraction,
        pdf_rescue_runtime=pdf_rescue_runtime,
        base_result=base_result,
    )
    if _processing_quality_score(result) <= _processing_quality_score(base_result):
        _annotate_docling_rescue_not_selected(base_result, result, pdf_rescue_runtime)
        return None
    return result


def _annotate_docling_rescue_failure(base_result: dict[str, Any], pdf_rescue_runtime: dict[str, Any], error: str) -> None:
    if not _sanitize_pdf_rescue_settings(pdf_rescue_runtime).get("enabled"):
        return
    base_result["pdf_rescue"] = {
        "enabled": True,
        "provider": "docling",
        "attempted": True,
        "used": False,
        "selected": False,
        "status": "error",
        "base_url": str(pdf_rescue_runtime.get("base_url") or _PDF_RESCUE_DEFAULTS["base_url"]),
        "error": error,
    }
    base_result["global_warnings"] = [
        *(base_result.get("global_warnings") or []),
        f"Docling Serve no pudo rescatar este PDF: {error}",
    ]
    base_result["processing_log"] = [
        *(base_result.get("processing_log") or []),
        {
            "stage": "pdf_docling_rescue",
            "level": "warning",
            "message": "Docling Serve fue solicitado como rescate PDF, pero falló.",
            "context": {"error": error},
        },
    ]


def _annotate_docling_rescue_not_selected(
    base_result: dict[str, Any],
    rescue_result: dict[str, Any],
    pdf_rescue_runtime: dict[str, Any],
) -> None:
    rescue = rescue_result.get("pdf_rescue") or {}
    base_result["pdf_rescue"] = {
        **rescue,
        "selected": False,
        "used": False,
        "status": "not_better_than_current",
        "current_score": round(_processing_quality_score(base_result), 4),
        "rescue_score": round(_processing_quality_score(rescue_result), 4),
    }
    base_result["processing_log"] = [
        *(base_result.get("processing_log") or []),
        {
            "stage": "pdf_docling_rescue",
            "level": "info",
            "message": "Docling Serve respondió, pero no mejoró la extracción actual.",
            "context": {
                "current_score": round(_processing_quality_score(base_result), 4),
                "rescue_score": round(_processing_quality_score(rescue_result), 4),
                "tables_detected": rescue.get("tables_detected", 0),
            },
        },
    ]


def _build_pdf_result_from_docling_extraction(
    *,
    temp_path: Path,
    source_name: str,
    extraction: DoclingExtraction,
    pdf_rescue_runtime: dict[str, Any],
    base_result: dict[str, Any],
) -> dict[str, Any]:
    document = NativePDFReader().read(temp_path)
    page_summaries = [
        SheetSummary(
            sheet_name=f"Página {page.page_number}",
            sheet_index=page.page_number - 1,
            status="processed",
            detected_regions=[],
            warnings=[],
        )
        for page in document.pages
    ]
    if not page_summaries:
        page_summaries = [SheetSummary(sheet_name="Página 1", sheet_index=0, status="processed")]

    config = load_pipeline_config(data=json.loads(PDF_CONFIG_PATH.read_text(encoding="utf-8")))
    validation_engine = ValidationEngine()
    entity_extractor = EntityExtractor(validation_engine=validation_engine)
    entity_configs_by_type = {entity.entity_type: entity for entity in config.entities}
    extracted_entities = []
    structured_rows = []
    global_warnings: list[str] = []
    logger = PipelineLogger()
    logger.info(
        "pdf_docling_rescue",
        "Docling Serve returned candidate tables",
        tables=len(extraction.tables),
        status=extraction.status,
    )
    entity_counter = 1
    for table_index, table in enumerate(extraction.tables, start=1):
        sheet = _sheet_from_docling_table(table, table_index)
        if not sheet.rows:
            continue
        regions, diagnostics = detect_regions_with_diagnostics(sheet, config.entities)
        page_summary = _page_summary_for_docling_table(page_summaries, table)
        if not regions:
            warning = f"Docling tabla {table.table_id}: no se detectaron encabezados compatibles."
            page_summary.warnings.append(warning)
            logger.warning("pdf_docling_rescue", warning, table_id=table.table_id)
            continue
        for region in regions:
            page_summary.detected_regions.append(_docling_region_payload(region, table, diagnostics))
            if region.usability.classification == "not_usable":
                continue
            entity_config = entity_configs_by_type[region.entity_type]
            entities, rows = entity_extractor.extract(
                sheet=sheet,
                region=region,
                entity_config=entity_config,
                start_index=entity_counter,
            )
            for entity in entities:
                entity.source.metadata.update(
                    {
                        "pdf_rescue_provider": "docling",
                        "docling_table_id": table.table_id,
                        "docling_source_format": table.source_format,
                        "docling_page_number": table.page_number,
                    }
                )
            for row in rows:
                row.source.metadata.update(
                    {
                        "pdf_rescue_provider": "docling",
                        "docling_table_id": table.table_id,
                        "docling_source_format": table.source_format,
                        "docling_page_number": table.page_number,
                    }
                )
            extracted_entities.extend(entities)
            structured_rows.extend(rows)
            entity_counter += len(entities)
            logger.info(
                "pdf_docling_rescue",
                "Entities extracted from Docling table",
                table_id=table.table_id,
                entities=len(entities),
                classification=region.usability.classification,
            )
    if not extracted_entities:
        global_warnings.append("Docling Serve respondió, pero no produjo ítems utilizables para la matriz.")
    validation_engine.annotate_duplicates(extracted_entities, entity_configs_by_type)
    result = serialize_pdf_pipeline_result(
        document=PDFDocumentData(
            file_name=source_name or document.file_name,
            file_path=document.file_path,
            extension=document.extension,
            size_bytes=document.size_bytes,
            page_count=document.page_count,
            metadata=document.metadata,
            pages=document.pages,
        ),
        page_summaries=page_summaries,
        sections=[],
        extracted_entities=extracted_entities,
        structured_rows=structured_rows,
        global_warnings=global_warnings,
        processing_log=logger.events,
        lab_metrics={
            "policy": "docling_rescue",
            "processing_seconds": None,
            "pages_scanned": document.page_count,
            "sections_detected": 0,
            "raw_table_candidates": len(extraction.tables),
            "merged_table_candidates": len(extraction.tables),
            "base_score": round(_processing_quality_score(base_result), 4),
        },
    )
    result["pdf_rescue"] = {
        "enabled": True,
        "provider": "docling",
        "attempted": True,
        "used": True,
        "selected": True,
        "status": extraction.status,
        "base_url": str(pdf_rescue_runtime.get("base_url") or _PDF_RESCUE_DEFAULTS["base_url"]),
        "tables_detected": len(extraction.tables),
        "entities_extracted": len(extracted_entities),
        "markdown_available": bool(extraction.markdown),
        "text_available": bool(extraction.text),
        "errors": extraction.errors,
        "raw_response": extraction.raw_response,
        "chunked": bool(extraction.metadata.get("chunked")),
        "chunks_total": int(extraction.metadata.get("chunks_total", 1) or 1),
        "successful_chunks": int(extraction.metadata.get("successful_chunks", 0) or 0),
        "effective_ocr_mode": extraction.metadata.get("effective_ocr_mode"),
    }
    result["global_warnings"] = [
        *(result.get("global_warnings") or []),
        "Extracción PDF rescatada con Docling Serve." if extracted_entities else "Docling Serve no mejoró la extracción PDF.",
    ]
    result["processing_log"] = [
        *(result.get("processing_log") or []),
        {
            "stage": "pdf_docling_rescue",
            "level": "info",
            "message": "Resultado candidato construido desde tablas de Docling Serve.",
            "context": result["pdf_rescue"],
        },
    ]
    return result


def _sheet_from_docling_table(table: DoclingTable, table_index: int) -> SheetData:
    rows = []
    for row_number, values in enumerate(table.rows, start=1):
        rows.append(
            [
                CellData(row=row_number, column_index=column_index, value=value)
                for column_index, value in enumerate(values, start=1)
            ]
        )
    return SheetData(
        name=f"Docling tabla {table_index}",
        index=table_index - 1,
        rows=rows,
    )


def _page_summary_for_docling_table(page_summaries: list[SheetSummary], table: DoclingTable) -> SheetSummary:
    page_number = table.page_number or 1
    index = min(max(page_number - 1, 0), len(page_summaries) - 1)
    return page_summaries[index]


def _docling_region_payload(region, table: DoclingTable, diagnostics: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "range": region.range,
        "region_type": "docling_table",
        "entity_type": region.entity_type,
        "confidence": round(region.confidence, 4),
        "classification": region.usability.classification,
        "acceptance": region.usability.to_dict(),
        "header_row": region.header_row,
        "columns": {
            binding.field_name: {
                "column": binding.column_letter,
                "header_text": binding.header_text,
                "confidence": round(binding.confidence, 4),
                "matched_alias": binding.matched_alias,
            }
            for binding in region.columns
        },
        "warnings": region.warnings,
        "section_title": "Docling Serve",
        "table_id": table.table_id,
        "source_pages": [table.page_number] if table.page_number else [],
        "ai_assist": {"used": False, "provider": None, "mode": None, "notes": [], "decisions": []},
        "pdf_rescue": {
            "provider": "docling",
            "source_format": table.source_format,
            "caption": table.caption,
        },
        "candidate_diagnostics": diagnostics[:10],
    }


def _truncate_text(value: str, limit: int) -> str:
    compacted = compact_text(value)
    if len(compacted) <= limit:
        return compacted
    return compacted[: max(limit - 3, 0)] + "..."


def _build_excel_ai_source_context(temp_path: Path, result: dict[str, Any]) -> dict[str, Any]:
    workbook = WorkbookReaderFactory().get_reader(temp_path).read(temp_path)
    sheets_payload: list[dict[str, Any]] = []
    total_chars = 0
    char_budget = 24000
    for sheet in workbook.sheets:
        row_lines: list[str] = []
        non_empty_rows = 0
        for row_cells in sheet.rows:
            values = [compact_text(cell.value) for cell in row_cells if not cell.hidden and compact_text(cell.value)]
            if not values:
                continue
            non_empty_rows += 1
            line = f"R{row_cells[0].row}: " + " | ".join(_truncate_text(value, 80) for value in values[:10])
            if total_chars + len(line) > char_budget:
                break
            row_lines.append(line)
            total_chars += len(line)
        if row_lines:
            sheets_payload.append(
                {
                    "sheet_name": sheet.name,
                    "sheet_index": sheet.index,
                    "non_empty_rows": non_empty_rows,
                    "merged_ranges": sheet.merged_ranges[:20],
                    "rows_excerpt": row_lines,
                }
            )
        if total_chars >= char_budget:
            break
    return {
        "workbook_hint": {
            "sheet_count": len(workbook.sheets),
            "file_name": workbook.file_name,
        },
        "sheets": sheets_payload,
        "pipeline_hints": {
            "processing_summary": result.get("processing_summary", {}),
            "acceptance_summary": result.get("acceptance_summary", {}),
            "detected_sheets": result.get("sheets", []),
            "processing_log_tail": (result.get("processing_log") or [])[-20:],
        },
    }


def _build_pdf_ai_source_context(temp_path: Path, result: dict[str, Any], *, requested_policy: str = "ai_measured") -> dict[str, Any]:
    document = NativePDFReader().read(temp_path)
    page_entries: list[dict[str, Any]] = []
    total_chars = 0
    normalized_policy = (requested_policy or "ai_measured").strip().lower()
    char_budget = 34000 if normalized_policy == "ai_aggressive" else 22000
    per_page_limit = 3000 if normalized_policy == "ai_aggressive" else 2200
    block_limit = 14 if normalized_policy == "ai_aggressive" else 10
    pages_by_number = {page.page_number: page for page in document.pages}
    ordered_page_numbers = _ordered_pdf_pages_for_ai_context(document, result, requested_policy=normalized_policy)
    for page_number in ordered_page_numbers:
        page = pages_by_number.get(page_number)
        if page is None:
            continue
        text = _truncate_text(page.text or "", per_page_limit)
        if not text:
            continue
        if total_chars + len(text) > char_budget:
            break
        page_entries.append(
            {
                "page_number": page.page_number,
                "text_excerpt": text,
                "top_blocks": [
                    {
                        "block_id": block.block_id,
                        "text": _truncate_text(block.text, 260),
                    }
                    for block in page.blocks[:block_limit]
                ],
            }
        )
        total_chars += len(text)
    return {
        "document_hint": {
            "page_count": document.page_count,
            "file_name": document.file_name,
        },
        "pages": page_entries,
        "pipeline_hints": {
            "processing_summary": result.get("processing_summary", {}),
            "acceptance_summary": result.get("acceptance_summary", {}),
            "sections": _compact_pdf_sections_for_ai(result.get("sections", [])),
            "pages_summary": _compact_pdf_page_summaries_for_ai(result.get("pages", [])),
            "processing_log_tail": (result.get("processing_log") or [])[-20:],
        },
    }


def _ordered_pdf_pages_for_ai_context(document, result: dict[str, Any], *, requested_policy: str) -> list[int]:
    page_count = int(getattr(document, "page_count", 0) or 0)
    all_pages = list(range(1, page_count + 1))
    focus_pages: list[int] = []
    lab_metrics = result.get("lab_metrics") or {}
    for value in lab_metrics.get("focus_pages") or []:
        try:
            page_number = int(value)
        except (TypeError, ValueError):
            continue
        if 1 <= page_number <= page_count and page_number not in focus_pages:
            focus_pages.append(page_number)
    priority_tokens = (
        "estudio de mercado",
        "cotizacion",
        "cotización",
        "presupuesto",
        "precio",
        "valor",
        "anexo",
        "ficha",
        "especificaciones",
        "analisis economico",
        "análisis económico",
    )
    for section in result.get("sections") or []:
        title = str(section.get("title") or "").strip().lower()
        matched = " ".join(str(item) for item in (section.get("matched_keywords") or [])).lower()
        if not any(token in title or token in matched for token in priority_tokens):
            continue
        try:
            page_number = int(section.get("page_number") or 0)
        except (TypeError, ValueError):
            continue
        window = 10 if requested_policy == "ai_aggressive" else 6
        for candidate in range(page_number, min(page_count, page_number + window) + 1):
            if candidate not in focus_pages:
                focus_pages.append(candidate)
    return focus_pages + [page for page in all_pages if page not in focus_pages]


def _compact_pdf_sections_for_ai(sections: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    compacted: list[dict[str, Any]] = []
    for section in sections or []:
        compacted.append(
            {
                "section_id": section.get("section_id"),
                "page_number": section.get("page_number"),
                "title": _truncate_text(str(section.get("title") or ""), 180),
                "score": section.get("score"),
                "matched_keywords": list(section.get("matched_keywords") or [])[:5],
            }
        )
        if len(compacted) >= 12:
            break
    return compacted


def _compact_pdf_page_summaries_for_ai(pages: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    compacted: list[dict[str, Any]] = []
    for page in pages or []:
        regions = list(page.get("detected_regions") or [])
        compacted.append(
            {
                "page_number": page.get("page_number"),
                "sheet_name": page.get("sheet_name"),
                "warnings": list(page.get("warnings") or [])[:5],
                "regions": [
                    {
                        "table_id": region.get("table_id"),
                        "classification": region.get("classification"),
                        "section_title": _truncate_text(str(region.get("section_title") or ""), 160),
                        "columns": list((region.get("columns") or {}).keys())[:8],
                        "warnings": list(region.get("warnings") or [])[:3],
                    }
                    for region in regions[:4]
                ],
            }
        )
        if len(compacted) >= 12:
            break
    return compacted


def _build_ai_rescue_source_context(
    *,
    pipeline_file_type: str,
    temp_path: Path,
    result: dict[str, Any],
    requested_policy: str = "ai_measured",
) -> dict[str, Any]:
    if pipeline_file_type == "pdf":
        return _build_pdf_ai_source_context(temp_path, result, requested_policy=requested_policy)
    return _build_excel_ai_source_context(temp_path, result)


def _minimize_pdf_ai_source_context_for_retry(source_context: dict[str, Any]) -> dict[str, Any]:
    pages = list(source_context.get("pages") or [])
    pipeline_hints = dict(source_context.get("pipeline_hints") or {})
    return {
        "document_hint": dict(source_context.get("document_hint") or {}),
        "pages": pages[:4],
        "pipeline_hints": {
            "processing_summary": pipeline_hints.get("processing_summary", {}),
            "acceptance_summary": pipeline_hints.get("acceptance_summary", {}),
            "sections": list(pipeline_hints.get("sections") or [])[:4],
            "pages_summary": list(pipeline_hints.get("pages_summary") or [])[:4],
            "processing_log_tail": list(pipeline_hints.get("processing_log_tail") or [])[-8:],
            "retry_hint": "reduced_pdf_context_after_timeout",
        },
    }


def _is_ai_timeout_like_error(error: Exception) -> bool:
    message = str(error or "").lower()
    return "timed out" in message or "timeout" in message or "read operation timed out" in message


def _coerce_ai_item_to_entity(
    *,
    item: dict[str, Any],
    file_name: str,
    document_type: str,
    entity_index: int,
    provider_name: str,
) -> dict[str, Any]:
    numero_item = compact_text(item.get("numero_item")) or None
    numero_lote = compact_text(item.get("numero_lote")) or None
    descripcion = compact_text(item.get("descripcion"))
    ficha_tecnica = compact_text(item.get("ficha_tecnica")) or None
    unidad = compact_text(item.get("unidad")) or None
    tipo_valor = compact_text(item.get("tipo_valor_unitario")).lower().replace("-", "_") or None
    if tipo_valor not in {"sin_iva", "con_iva"}:
        tipo_valor = None
    quantity = parse_number_like(item.get("cantidad"))
    precio_unitario = parse_number_like(item.get("precio_unitario"))
    precio_referencia = parse_number_like(item.get("precio_referencia"))
    valor_total = parse_number_like(item.get("valor_total"))
    notes = [compact_text(note) for note in (item.get("notes") or []) if compact_text(note)]
    confidence = float(item.get("confidence", 0.5) or 0.5)
    source_ref = compact_text(item.get("source_ref")) or f"ai_rescue_row_{entity_index}"
    classification = "usable_full" if descripcion and any(value is not None for value in (precio_unitario, precio_referencia, valor_total)) else "usable_partial"
    return {
        "entity_type": "item",
        "entity_index": entity_index,
        "source": {
            "sheet_name": "AI Rescue",
            "sheet_index": 0,
            "header_row": 0,
            "row": entity_index,
            "columns": {
                "numero_item": "A",
                "descripcion": "B",
                "ficha_tecnica": "C",
                "unidad": "D",
                "cantidad": "E",
                "precio_unitario": "F",
                "precio_referencia": "G",
                "valor_total": "H",
            },
            "headers": {
                "numero_item": "numero_item",
                "descripcion": "descripcion",
                "ficha_tecnica": "ficha_tecnica",
                "unidad": "unidad",
                "cantidad": "cantidad",
                "precio_unitario": "precio_unitario",
                "precio_referencia": "precio_referencia",
                "valor_total": "valor_total",
            },
            "cells": [],
            "range": source_ref,
            "metadata": {
                "extraction_clues": {
                    "ai_full_extraction_fallback": True,
                    "source_ref": source_ref,
                }
            },
        },
        "raw_data": {
            "numero_item": numero_item,
            "numero_lote": numero_lote,
            "descripcion": descripcion,
            "ficha_tecnica": ficha_tecnica,
            "unidad": unidad,
            "cantidad": quantity,
            "precio_unitario": precio_unitario,
            "precio_referencia": precio_referencia,
            "valor_total": valor_total,
            "tipo_valor_unitario": tipo_valor,
        },
        "raw_original_columns": {
            "numero_item": numero_item,
            "descripcion": descripcion,
            "ficha_tecnica": ficha_tecnica,
            "unidad": unidad,
            "cantidad": quantity,
            "precio_unitario": precio_unitario,
            "precio_referencia": precio_referencia,
            "valor_total": valor_total,
        },
        "mapped_data": {},
        "applied_rules": ["ai_full_extraction_fallback"],
        "classification": classification,
        "acceptance": {
            "classification": classification,
            "ready_for_following_stage": True,
            "score": round(max(min(confidence, 1.0), 0.0), 4),
            "reasons": notes,
        },
        "validation": {
            "status": "valid" if descripcion else "invalid",
            "errors": [] if descripcion else [{"code": "missing_description", "message": "AI rescue row missing description."}],
            "warnings": [{"code": "ai_rescue_used", "message": note} for note in notes],
        },
        "resolution_metadata": {
            "mode": "ai_full_extraction_fallback",
            "confidence": round(max(min(confidence, 1.0), 0.0), 4),
            "provider": provider_name,
            "notes": notes,
        },
    }


def _build_ai_rescue_result(
    *,
    pipeline_file_type: str,
    temp_path: Path,
    source_name: str,
    response: dict[str, Any],
    base_result: dict[str, Any],
    requested_policy: str,
    provider_name: str,
) -> dict[str, Any]:
    entities = [
        _coerce_ai_item_to_entity(
            item=item,
            file_name=source_name,
            document_type=pipeline_file_type,
            entity_index=index,
            provider_name=provider_name,
        )
        for index, item in enumerate(response.get("items") or [], start=1)
        if compact_text((item or {}).get("descripcion"))
    ]
    usable_full = sum(1 for entity in entities if entity.get("classification") == "usable_full")
    usable_partial = sum(1 for entity in entities if entity.get("classification") == "usable_partial")
    warnings_count = sum(len((entity.get("validation") or {}).get("warnings") or []) for entity in entities)
    overall_status = "accepted" if usable_full else "partial_review" if entities else "rejected"
    return {
        "document_type": pipeline_file_type,
        "file_name": source_name,
        "uploaded_file_name": source_name,
        "file_metadata": {
            "extension": temp_path.suffix.lower(),
            "path": str(temp_path),
            "size_bytes": temp_path.stat().st_size,
        },
        "processing_summary": {
            "entities_extracted": len(entities),
            "structured_rows_detected": 0,
            "warnings_count": warnings_count,
            "usable_full_entities": usable_full,
            "usable_partial_entities": usable_partial,
            "rescue_mode": "ai_full_extraction_fallback",
        },
        "acceptance_summary": {
            "overall_status": overall_status,
            "accepted_files": 1 if overall_status == "accepted" else 0,
            "partial_files": 1 if overall_status == "partial_review" else 0,
            "rejected_files": 1 if overall_status == "rejected" else 0,
        },
        "sheets": base_result.get("sheets", []),
        "pages": base_result.get("pages", []),
        "sections": base_result.get("sections", []),
        "structured_rows": [],
        "extracted_entities": entities,
        "ai_trace": {
            "used": True,
            "providers": [provider_name],
            "message": f"Se activó extracción total por IA ({provider_name}) para reconstruir los ítems del documento.",
            "decisions": [],
            "fallback_mode": "full_extraction",
        },
        "global_warnings": list(base_result.get("global_warnings") or []),
        "processing_log": [
            *(base_result.get("processing_log") or []),
            {
                "stage": "ai_rescue",
                "level": "warning",
                "message": "Se activó extracción total por IA para reconstruir los ítems del documento.",
                "context": {
                    "policy": requested_policy,
                    "provider": provider_name,
                    "items_recovered": len(entities),
                    "notes": list(response.get("notes") or []),
                },
            },
        ],
    }


def _run_full_ai_extraction_fallback(
    *,
    pipeline_file_type: str,
    temp_path: Path,
    ai_runtime: dict[str, Any],
    requested_policy: str,
    source_name: str,
    base_result: dict[str, Any],
) -> dict[str, Any] | None:
    provider = _build_ai_provider(ai_runtime)
    if provider is None:
        return None
    source_context = _build_ai_rescue_source_context(
        pipeline_file_type=pipeline_file_type,
        temp_path=temp_path,
        result=base_result,
        requested_policy=requested_policy,
    )
    if pipeline_file_type == "pdf" and not (source_context.get("pages") or []):
        ai_trace = dict(base_result.get("ai_trace") or {})
        ai_trace["used"] = bool(ai_trace.get("used"))
        ai_trace["fallback_skipped"] = "no_text_context"
        ai_trace["message"] = "Se omitió el rescate IA porque el PDF no expuso texto legible para análisis."
        base_result["ai_trace"] = ai_trace
        base_result["global_warnings"] = [
            *(base_result.get("global_warnings") or []),
            "AI rescue skipped: PDF without readable text context.",
        ]
        base_result["processing_log"] = [
            *(base_result.get("processing_log") or []),
            {
                "stage": "ai_rescue",
                "level": "info",
                "message": "Se omitió extracción total de rescate por IA porque el PDF no entregó texto legible.",
                "context": {
                    "policy": requested_policy,
                    "provider": getattr(provider, "provider_name", "ai"),
                },
            },
        ]
        return None
    def _build_request_payload(context: dict[str, Any]) -> AIExtractionRequest:
        return AIExtractionRequest(
            document_type=pipeline_file_type,
            file_name=source_name,
            policy=requested_policy,
            target_fields=(
                "numero_item",
                "numero_lote",
                "descripcion",
                "ficha_tecnica",
                "unidad",
                "cantidad",
                "precio_unitario",
                "precio_referencia",
                "valor_total",
                "tipo_valor_unitario",
            ),
            system_hints={
                "current_processing_summary": base_result.get("processing_summary", {}),
                "current_acceptance_summary": base_result.get("acceptance_summary", {}),
                "current_ai_trace": base_result.get("ai_trace", {}),
                "fallback_goal": "Improve extraction coverage while staying compatible with normalization.",
            },
            source_context=context,
        )

    request_payload = _build_request_payload(source_context)
    try:
        response = provider.extract_items(request_payload)
    except Exception as exc:
        retry_used = False
        if pipeline_file_type == "pdf" and _is_ai_timeout_like_error(exc):
            reduced_source_context = _minimize_pdf_ai_source_context_for_retry(source_context)
            if reduced_source_context != source_context:
                try:
                    response = provider.extract_items(_build_request_payload(reduced_source_context))
                    retry_used = True
                except Exception as retry_exc:
                    exc = retry_exc
        else:
            response = None
        if retry_used:
            payload = {
                "items": [
                    {
                        "numero_item": item.numero_item,
                        "numero_lote": item.numero_lote,
                        "descripcion": item.descripcion,
                        "ficha_tecnica": item.ficha_tecnica,
                        "unidad": item.unidad,
                        "cantidad": item.cantidad,
                        "precio_unitario": item.precio_unitario,
                        "precio_referencia": item.precio_referencia,
                        "valor_total": item.valor_total,
                        "tipo_valor_unitario": item.tipo_valor_unitario,
                        "source_ref": item.source_ref,
                        "confidence": item.confidence,
                        "notes": [*item.notes, "AI rescue retried with reduced PDF context after timeout."],
                    }
                    for item in response.items
                ],
                "notes": [*response.notes, "Retry with reduced PDF context after timeout."],
            }
            return _build_ai_rescue_result(
                pipeline_file_type=pipeline_file_type,
                temp_path=temp_path,
                source_name=source_name,
                response=payload,
                base_result=base_result,
                requested_policy=requested_policy,
                provider_name=getattr(provider, "provider_name", "ai"),
            )
        provider_name = getattr(provider, "provider_name", "ai")
        ai_trace = dict(base_result.get("ai_trace") or {})
        ai_trace["used"] = bool(ai_trace.get("used"))
        ai_trace["fallback_error"] = str(exc)
        ai_trace["message"] = (
            f"La extracción total de rescate por IA ({provider_name}) falló y se conservó el resultado determinístico."
        )
        base_result["ai_trace"] = ai_trace
        base_result["global_warnings"] = [*(base_result.get("global_warnings") or []), f"AI rescue failed: {exc}"]
        base_result["processing_log"] = [
            *(base_result.get("processing_log") or []),
            {
                "stage": "ai_rescue",
                "level": "warning",
                "message": "La extracción total de rescate por IA falló; se conserva la corrida determinística.",
                "context": {
                    "policy": requested_policy,
                    "provider": provider_name,
                    "error": str(exc),
                },
            },
        ]
        return None
    if not response.items:
        provider_name = getattr(provider, "provider_name", "ai")
        ai_trace = dict(base_result.get("ai_trace") or {})
        ai_trace["used"] = False
        ai_trace["fallback_empty"] = True
        ai_trace["message"] = (
            f"La extracción total de rescate por IA ({provider_name}) no recuperó filas utilizables."
        )
        ai_trace["providers"] = [provider_name]
        base_result["ai_trace"] = ai_trace
        base_result["processing_log"] = [
            *(base_result.get("processing_log") or []),
            {
                "stage": "ai_rescue",
                "level": "info",
                "message": "La extracción total de rescate por IA no recuperó filas utilizables.",
                "context": {
                    "policy": requested_policy,
                    "provider": provider_name,
                },
            },
        ]
        return None
    payload = {
        "items": [
            {
                "numero_item": item.numero_item,
                "numero_lote": item.numero_lote,
                "descripcion": item.descripcion,
                "ficha_tecnica": item.ficha_tecnica,
                "unidad": item.unidad,
                "cantidad": item.cantidad,
                "precio_unitario": item.precio_unitario,
                "precio_referencia": item.precio_referencia,
                "valor_total": item.valor_total,
                "tipo_valor_unitario": item.tipo_valor_unitario,
                "source_ref": item.source_ref,
                "confidence": item.confidence,
                "notes": list(item.notes),
            }
            for item in response.items
        ],
        "notes": list(response.notes),
    }
    return _build_ai_rescue_result(
        pipeline_file_type=pipeline_file_type,
        temp_path=temp_path,
        source_name=source_name,
        response=payload,
        base_result=base_result,
        requested_policy=requested_policy,
        provider_name=getattr(provider, "provider_name", "ai"),
    )


def _attach_pdf_ai_first_verification(
    result: dict[str, Any],
    *,
    deterministic_result: dict[str, Any],
    attempts: list[dict[str, Any]],
    selected_policy: str,
) -> dict[str, Any]:
    result["ai_verification"] = {
        "mode": "pdf_ai_first_then_local_check",
        "selected_policy": selected_policy,
        "deterministic_score": round(_processing_quality_score(deterministic_result), 4),
        "selected_score": round(_processing_quality_score(result), 4),
        "deterministic_summary": _build_processing_snapshot(deterministic_result),
        "selected_summary": _build_processing_snapshot(result),
        "attempts": attempts,
    }
    result["processing_log"] = [
        *(result.get("processing_log") or []),
        {
            "stage": "pdf_ai_first_verification",
            "level": "info",
            "message": "PDF procesado con estrategia IA-first y verificación local determinística.",
            "context": result["ai_verification"],
        },
    ]
    return result


def _run_pdf_ai_first_extraction(
    *,
    temp_path: Path,
    ai_runtime: dict[str, Any],
    pdf_rescue_runtime: dict[str, Any] | None,
    requested_pdf_policy: str,
    source_name: str,
) -> dict[str, Any]:
    baseline_pipeline = build_document_pipeline("pdf", ai_runtime=_disabled_ai_runtime(), pdf_lab_policy="deterministic_focused")
    deterministic_result = baseline_pipeline.process(temp_path)
    ai_requested = requested_pdf_policy in {"ai_measured", "ai_aggressive"}
    ai_runtime_available = bool(ai_runtime.get("available"))
    if not ai_runtime_available:
        docling_result = _run_docling_pdf_rescue(
            temp_path=temp_path,
            base_result=deterministic_result,
            pdf_rescue_runtime=pdf_rescue_runtime or {},
            source_name=source_name,
        )
        if docling_result is not None:
            docling_result["lab_decision"] = {
                "requested_policy": requested_pdf_policy,
                "executed_policy": "docling_rescue",
                "auto_escalated": False,
                "reasons": [
                    "Se pidió IA-first para PDF, no había IA configurada, pero Docling Serve rescató tablas como servicio externo."
                ],
            }
            _attach_ai_runtime_warnings(docling_result, ai_runtime, ai_requested=ai_requested)
            return docling_result
        deterministic_result["lab_decision"] = {
            "requested_policy": requested_pdf_policy,
            "executed_policy": "deterministic_only",
            "auto_escalated": False,
            "reasons": [
                "Se pidió IA-first para PDF, pero no hay un proveedor de extracción/normalización configurado y disponible; se conserva la extracción local."
            ],
        }
        _attach_ai_runtime_warnings(deterministic_result, ai_runtime, ai_requested=ai_requested)
        return deterministic_result

    attempts: list[dict[str, Any]] = []
    candidates: list[tuple[str, dict[str, Any]]] = [("deterministic_focused", deterministic_result)]
    docling_result = None
    if _is_result_inadequate_for_ai_rescue(deterministic_result):
        docling_result = _run_docling_pdf_rescue(
            temp_path=temp_path,
            base_result=deterministic_result,
            pdf_rescue_runtime=pdf_rescue_runtime or {},
            source_name=source_name,
        )
        if docling_result is not None:
            candidates.append(("docling_rescue", docling_result))

    measured_result = _run_full_ai_extraction_fallback(
        pipeline_file_type="pdf",
        temp_path=temp_path,
        ai_runtime=ai_runtime,
        requested_policy="ai_measured",
        source_name=source_name,
        base_result=deepcopy(deterministic_result),
    )
    if measured_result is not None:
        candidates.append(("ai_measured", measured_result))
        attempts.append(
            {
                "policy": "ai_measured",
                "score": round(_processing_quality_score(measured_result), 4),
                "summary": _build_processing_snapshot(measured_result),
                "inadequate": _is_result_inadequate_for_ai_rescue(measured_result),
            }
        )
    else:
        attempts.append({"policy": "ai_measured", "score": None, "summary": None, "inadequate": True})

    should_try_aggressive = (
        requested_pdf_policy == "ai_aggressive"
        or measured_result is None
        or _is_result_inadequate_for_ai_rescue(measured_result)
        or _processing_quality_score(measured_result) <= _processing_quality_score(deterministic_result)
    )
    if should_try_aggressive:
        aggressive_result = _run_full_ai_extraction_fallback(
            pipeline_file_type="pdf",
            temp_path=temp_path,
            ai_runtime=ai_runtime,
            requested_policy="ai_aggressive",
            source_name=source_name,
            base_result=deepcopy(deterministic_result),
        )
        if aggressive_result is not None:
            candidates.append(("ai_aggressive", aggressive_result))
            attempts.append(
                {
                    "policy": "ai_aggressive",
                    "score": round(_processing_quality_score(aggressive_result), 4),
                    "summary": _build_processing_snapshot(aggressive_result),
                    "inadequate": _is_result_inadequate_for_ai_rescue(aggressive_result),
                }
            )
        else:
            attempts.append({"policy": "ai_aggressive", "score": None, "summary": None, "inadequate": True})

    selected_before_docling_retry = max(candidates, key=lambda item: _processing_quality_score(item[1]))
    if (
        docling_result is None
        and _is_result_inadequate_for_ai_rescue(selected_before_docling_retry[1])
        and not _result_has_docling_rescue(selected_before_docling_retry[1])
    ):
        docling_result = _run_docling_pdf_rescue(
            temp_path=temp_path,
            base_result=selected_before_docling_retry[1],
            pdf_rescue_runtime=pdf_rescue_runtime or {},
            source_name=source_name,
        )
        if docling_result is not None:
            candidates.append(("docling_rescue", docling_result))

    selected_policy, selected_result = max(candidates, key=lambda item: _processing_quality_score(item[1]))
    ai_selected = selected_policy.startswith("ai_")
    selected_result["lab_decision"] = {
        "requested_policy": requested_pdf_policy,
        "executed_policy": selected_policy if (ai_selected or selected_policy == "docling_rescue") else "deterministic_only",
        "auto_escalated": selected_policy == "ai_aggressive" and requested_pdf_policy != "ai_aggressive",
        "reasons": [
            "PDF ejecutado con estrategia IA-first: se intentó IA media, se escaló a IA avanzada si fue necesario y se verificó contra la extracción local.",
            f"Resultado seleccionado: {selected_policy}. Score local={round(_processing_quality_score(deterministic_result), 4)}, score seleccionado={round(_processing_quality_score(selected_result), 4)}.",
        ],
    }
    _attach_pdf_ai_first_verification(
        selected_result,
        deterministic_result=deterministic_result,
        attempts=attempts,
        selected_policy=selected_policy,
    )
    if ai_selected:
        precedent = _record_lab_precedent(
            source_name=source_name,
            document_type="pdf",
            trigger_mode="pdf_ai_first",
            deterministic_result=deterministic_result,
            final_result=selected_result,
            lab_decision=selected_result["lab_decision"],
        )
        selected_result["lab_precedent"] = precedent
    _attach_ai_runtime_warnings(selected_result, ai_runtime, ai_requested=ai_requested)
    return selected_result


def _process_document_with_policy(
    *,
    pipeline_file_type: str,
    temp_path: Path,
    ai_runtime: dict[str, Any],
    pdf_rescue_runtime: dict[str, Any] | None = None,
    requested_pdf_policy: str,
    source_name: str,
) -> dict[str, Any]:
    if pipeline_file_type != "pdf":
        baseline_result = None
        normalized_policy = (requested_pdf_policy or "deterministic_focused").strip().lower()
        ai_requested = normalized_policy in {"ai_measured", "ai_aggressive"}
        ai_runtime_available = bool(ai_runtime.get("available"))
        if normalized_policy in {"ai_measured", "ai_aggressive"} and _should_compare_excel_against_deterministic(ai_runtime):
            baseline_pipeline = build_document_pipeline(
                pipeline_file_type,
                ai_runtime=_disabled_ai_runtime(),
                pdf_lab_policy=requested_pdf_policy,
            )
            baseline_result = baseline_pipeline.process(temp_path)
        pipeline = build_document_pipeline(pipeline_file_type, ai_runtime=ai_runtime, pdf_lab_policy=requested_pdf_policy)
        result = pipeline.process(temp_path)
        ai_used = bool((result.get("ai_trace") or {}).get("used"))
        if normalized_policy in {"ai_measured", "ai_aggressive"} and _is_result_inadequate_for_ai_rescue(result):
            rescue_result = _run_full_ai_extraction_fallback(
                pipeline_file_type=pipeline_file_type,
                temp_path=temp_path,
                ai_runtime=ai_runtime,
                requested_policy=normalized_policy,
                source_name=source_name,
                base_result=result,
            )
            if rescue_result is not None and _processing_quality_score(rescue_result) > _processing_quality_score(result):
                result = rescue_result
                ai_used = True
        result["lab_decision"] = {
            "requested_policy": normalized_policy if normalized_policy in {"ai_measured", "ai_aggressive"} else ("excel_ai_assist" if ai_used else "deterministic_only"),
            "executed_policy": (
                "ai_full_extraction_fallback"
                if (result.get("ai_trace") or {}).get("fallback_mode") == "full_extraction"
                else "deterministic_only"
                if ai_requested and not ai_runtime_available
                else normalized_policy
                if normalized_policy in {"ai_measured", "ai_aggressive"}
                else ("excel_ai_assist" if ai_used else "deterministic_only")
            ),
            "auto_escalated": False,
            "reasons": (
                ["Se activó extracción total de rescate por IA porque el resultado inicial fue insuficiente."]
                if (result.get("ai_trace") or {}).get("fallback_mode") == "full_extraction"
                else ["Se pidió ayuda de IA para extracción, pero no había un proveedor de extracción configurado y disponible; la corrida se ejecutó de forma determinística."]
                if ai_requested and not ai_runtime_available
                else [f"La corrida Excel utilizó política {normalized_policy} con asistencia IA en headers o selección semántica."]
                if ai_used
                else [f"Excel corrió con política {normalized_policy}, pero no requirió o no tuvo asistencia IA efectiva."]
            ),
        }
        if baseline_result is not None and ai_used:
            precedent = _record_lab_precedent(
                source_name=source_name,
                document_type="excel",
                trigger_mode="excel_ai_assist",
                deterministic_result=baseline_result,
                final_result=result,
                lab_decision=result["lab_decision"],
            )
            result["lab_precedent"] = precedent
        _attach_ai_runtime_warnings(result, ai_runtime, ai_requested=ai_requested)
        return result

    if requested_pdf_policy != "auto_quality":
        if requested_pdf_policy in {"ai_measured", "ai_aggressive"}:
            return _run_pdf_ai_first_extraction(
                temp_path=temp_path,
                ai_runtime=ai_runtime,
                pdf_rescue_runtime=pdf_rescue_runtime,
                requested_pdf_policy=requested_pdf_policy,
                source_name=source_name,
            )
        baseline_result = None
        ai_requested = requested_pdf_policy in {"ai_measured", "ai_aggressive"}
        ai_runtime_available = bool(ai_runtime.get("available"))
        if requested_pdf_policy in {"ai_measured", "ai_aggressive"}:
            baseline_pipeline = build_document_pipeline("pdf", ai_runtime=ai_runtime, pdf_lab_policy="deterministic_focused")
            baseline_result = baseline_pipeline.process(temp_path)
        pipeline = build_document_pipeline("pdf", ai_runtime=ai_runtime, pdf_lab_policy=requested_pdf_policy)
        result = pipeline.process(temp_path)
        if _is_result_inadequate_for_ai_rescue(result):
            docling_result = _run_docling_pdf_rescue(
                temp_path=temp_path,
                base_result=result,
                pdf_rescue_runtime=pdf_rescue_runtime or {},
                source_name=source_name,
            )
            if docling_result is not None:
                result = docling_result
        if requested_pdf_policy in {"ai_measured", "ai_aggressive"} and _is_result_inadequate_for_ai_rescue(result):
            rescue_result = _run_full_ai_extraction_fallback(
                pipeline_file_type="pdf",
                temp_path=temp_path,
                ai_runtime=ai_runtime,
                requested_policy=requested_pdf_policy,
                source_name=source_name,
                base_result=result,
            )
            if rescue_result is not None and _processing_quality_score(rescue_result) > _processing_quality_score(result):
                result = rescue_result
        result["lab_decision"] = {
            "requested_policy": requested_pdf_policy,
            "executed_policy": (
                "ai_full_extraction_fallback"
                if (result.get("ai_trace") or {}).get("fallback_mode") == "full_extraction"
                else "deterministic_only"
                if ai_requested and not ai_runtime_available
                else requested_pdf_policy
            ),
            "auto_escalated": False,
            "reasons": (
                ["Se activó extracción total de rescate por IA porque el resultado inicial fue insuficiente."]
                if (result.get("ai_trace") or {}).get("fallback_mode") == "full_extraction"
                else ["Se pidió ayuda de IA para extracción, pero no había un proveedor de extracción configurado y disponible; la corrida se ejecutó de forma determinística."]
                if ai_requested and not ai_runtime_available
                else [f"Manual lab policy {requested_pdf_policy} selected."]
            ),
        }
        if baseline_result is not None:
            precedent = _record_lab_precedent(
                source_name=source_name,
                document_type="pdf",
                trigger_mode="manual",
                deterministic_result=baseline_result,
                final_result=result,
                lab_decision=result["lab_decision"],
            )
            result["lab_precedent"] = precedent
        _attach_ai_runtime_warnings(result, ai_runtime, ai_requested=ai_requested)
        return result

    focused_pipeline = build_document_pipeline("pdf", ai_runtime=ai_runtime, pdf_lab_policy="deterministic_focused")
    focused_result = focused_pipeline.process(temp_path)
    escalation = _decide_pdf_escalation(focused_result)
    if escalation["target_policy"] == "deterministic_focused":
        docling_result = _run_docling_pdf_rescue(
            temp_path=temp_path,
            base_result=focused_result,
            pdf_rescue_runtime=pdf_rescue_runtime or {},
            source_name=source_name,
        )
        if docling_result is not None:
            docling_result["lab_decision"] = {
                "requested_policy": requested_pdf_policy,
                "executed_policy": "docling_rescue",
                "auto_escalated": True,
                "reasons": [
                    *list(escalation.get("reasons") or []),
                    "Docling Serve mejoró el resultado enfocado y fue seleccionado como rescate PDF.",
                ],
            }
            return docling_result
        focused_result["lab_decision"] = {
            "requested_policy": requested_pdf_policy,
            "executed_policy": "deterministic_focused",
            "auto_escalated": False,
            "reasons": escalation["reasons"],
        }
        return focused_result

    if escalation["target_policy"] in {"ai_measured", "ai_aggressive"}:
        escalated_result = _run_pdf_ai_first_extraction(
            temp_path=temp_path,
            ai_runtime=ai_runtime,
            pdf_rescue_runtime=pdf_rescue_runtime,
            requested_pdf_policy=escalation["target_policy"],
            source_name=source_name,
        )
    else:
        rerun_pipeline = build_document_pipeline("pdf", ai_runtime=ai_runtime, pdf_lab_policy=escalation["target_policy"])
        escalated_result = rerun_pipeline.process(temp_path)
    previous_decision = dict(escalated_result.get("lab_decision") or {})
    escalated_result["lab_decision"] = {
        "requested_policy": requested_pdf_policy,
        "executed_policy": previous_decision.get("executed_policy") or escalation["target_policy"],
        "auto_escalated": True,
        "reasons": [
            *list(escalation.get("reasons") or []),
            *list(previous_decision.get("reasons") or []),
        ],
    }
    precedent = _record_lab_precedent(
        source_name=source_name,
        document_type="pdf",
        trigger_mode="auto",
        deterministic_result=focused_result,
        final_result=escalated_result,
        lab_decision=escalated_result["lab_decision"],
    )
    escalated_result["lab_precedent"] = precedent
    _attach_ai_runtime_warnings(
        escalated_result,
        ai_runtime,
        ai_requested=escalation["target_policy"] in {"ai_measured", "ai_aggressive"},
    )
    return escalated_result


def _attach_ai_runtime_warnings(result: dict[str, Any], ai_runtime: dict[str, Any], *, ai_requested: bool) -> None:
    if not ai_requested:
        return
    warnings = [compact_text(warning) for warning in (ai_runtime.get("warnings") or []) if compact_text(warning)]
    if not warnings:
        return
    existing = list(result.get("global_warnings") or [])
    for warning in warnings:
        if warning not in existing:
            existing.append(warning)
    result["global_warnings"] = existing
    lab_decision = result.setdefault("lab_decision", {})
    reasons = list(lab_decision.get("reasons") or [])
    for warning in warnings:
        if warning not in reasons:
            reasons.append(warning)
    lab_decision["reasons"] = reasons
    result["processing_log"] = [
        *(result.get("processing_log") or []),
        {
            "stage": "ai_configuration",
            "level": "warning",
            "message": "Advertencia de configuración IA para esta corrida.",
            "context": {
                "requested_provider": ai_runtime.get("requested_provider"),
                "effective_provider": ai_runtime.get("provider"),
                "config_source": ai_runtime.get("config_source"),
                "warnings": warnings,
            },
        },
    ]


def _record_lab_precedent(
    *,
    source_name: str,
    document_type: str,
    trigger_mode: str,
    deterministic_result: dict[str, Any],
    final_result: dict[str, Any],
    lab_decision: dict[str, Any],
) -> dict[str, Any]:
    precedent = {
        "precedent_id": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"),
        "file_name": source_name,
        "document_type": document_type,
        "trigger_mode": trigger_mode,
        "requested_policy": lab_decision.get("requested_policy"),
        "executed_policy": lab_decision.get("executed_policy"),
        "deterministic_summary": _build_processing_snapshot(deterministic_result),
        "final_summary": _build_processing_snapshot(final_result),
        "why_deterministic_fell_short": _explain_deterministic_shortfall(deterministic_result, lab_decision),
        "what_changed_after_ai": _describe_policy_delta(deterministic_result, final_result),
        "ai_trace_used": bool((final_result.get("ai_trace") or {}).get("used")),
        "ai_trace_message": (final_result.get("ai_trace") or {}).get("message") or "No se registró intervención IA concreta.",
    }
    return LAB_PRECEDENT_STORE.append(precedent)


def _should_compare_excel_against_deterministic(ai_runtime: dict[str, Any]) -> bool:
    return bool(ai_runtime.get("available")) and bool(ai_runtime.get("manual_mode") or ai_runtime.get("auto_mode"))


def _disabled_ai_runtime() -> dict[str, Any]:
    return {
        "available": False,
        "manual_mode": False,
        "auto_mode": False,
        "provider": "disabled",
        "api_key": "",
        "model": "",
        "base_url": "",
    }


def _build_processing_snapshot(result: dict[str, Any]) -> dict[str, Any]:
    summary = result.get("processing_summary", {})
    lab_metrics = result.get("lab_metrics", {})
    return {
        "overall_status": (result.get("acceptance_summary") or {}).get("overall_status"),
        "entities_extracted": summary.get("entities_extracted", 0),
        "usable_full_entities": summary.get("usable_full_entities", 0),
        "usable_partial_entities": summary.get("usable_partial_entities", 0),
        "warnings_count": summary.get("warnings_count", 0),
        "processing_seconds": lab_metrics.get("processing_seconds"),
        "pages_scanned": lab_metrics.get("pages_scanned"),
        "policy": lab_metrics.get("policy"),
    }


def _explain_deterministic_shortfall(result: dict[str, Any], lab_decision: dict[str, Any]) -> list[str]:
    summary = result.get("processing_summary", {})
    reasons = list(lab_decision.get("reasons") or [])
    partials = int(summary.get("usable_partial_entities", 0))
    warnings = int(summary.get("warnings_count", 0))
    total = max(int(summary.get("entities_extracted", 0)), 1)
    full_ratio = int(summary.get("usable_full_entities", 0)) / total

    if partials:
        reasons.append(f"La corrida determinística dejó {partials} entidades parciales.")
    if warnings:
        reasons.append(f"La corrida determinística emitió {warnings} warnings relevantes.")
    if full_ratio < 0.85:
        reasons.append(f"La cobertura full cayó a {full_ratio:.2%}, por debajo del umbral del laboratorio.")
    if not reasons:
        reasons.append("Se ejecutó política IA manual aunque la base determinística no registró fallo crítico.")
    return reasons


def _describe_policy_delta(before: dict[str, Any], after: dict[str, Any]) -> list[str]:
    before_summary = before.get("processing_summary", {})
    after_summary = after.get("processing_summary", {})
    deltas = [
        (
            "Entidades útiles",
            int(after_summary.get("usable_full_entities", 0)) - int(before_summary.get("usable_full_entities", 0)),
        ),
        (
            "Entidades parciales",
            int(after_summary.get("usable_partial_entities", 0)) - int(before_summary.get("usable_partial_entities", 0)),
        ),
        (
            "Warnings",
            int(after_summary.get("warnings_count", 0)) - int(before_summary.get("warnings_count", 0)),
        ),
    ]
    notes = []
    for label, delta in deltas:
        if delta == 0:
            notes.append(f"{label}: sin cambio frente a la corrida determinística.")
        elif label == "Warnings":
            notes.append(f"{label}: {'disminuyeron' if delta < 0 else 'aumentaron'} en {abs(delta)}.")
        elif label == "Entidades parciales":
            notes.append(f"{label}: {'disminuyeron' if delta < 0 else 'aumentaron'} en {abs(delta)}.")
        else:
            notes.append(f"{label}: {'aumentaron' if delta > 0 else 'disminuyeron'} en {abs(delta)}.")

    before_seconds = (before.get("lab_metrics") or {}).get("processing_seconds")
    after_seconds = (after.get("lab_metrics") or {}).get("processing_seconds")
    if before_seconds is not None and after_seconds is not None:
        delta_seconds = round(float(after_seconds) - float(before_seconds), 4)
        if delta_seconds == 0:
            notes.append("Tiempo: sin cambio medible.")
        else:
            notes.append(f"Tiempo: {'aumentó' if delta_seconds > 0 else 'disminuyó'} en {abs(delta_seconds)} s.")
    return notes


def _resolve_number_format(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    saved = NUMBER_FORMAT_STORE.load()
    if not isinstance(payload, dict):
        return saved
    requested = payload.get("number_format")
    if not isinstance(requested, dict):
        return saved
    return {
        **saved,
        **{key: value for key, value in requested.items() if value is not None},
    }


def _resolve_normalized_payload(payload: dict[str, Any]) -> dict[str, Any]:
    normalized_payload = payload.get("normalized_payload")
    if isinstance(normalized_payload, dict) and normalized_payload.get("module") == "normalization":
        return normalized_payload
    stored_payload = payload.get("payload")
    if not isinstance(stored_payload, dict):
        raise HTTPException(status_code=400, detail="No hay un resultado válido para construir el módulo derivado")
    return format_normalized_payload(
        normalize_extraction_payload(stored_payload),
        _resolve_number_format(payload),
    )


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse(
        render_user_page(),
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "Expires": "0",
        },
    )


@app.get("/agent", response_class=HTMLResponse)
def agent_index() -> HTMLResponse:
    return HTMLResponse(
        render_agent_page(),
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "Expires": "0",
        },
    )


@app.get("/agent/{project_id}", response_class=HTMLResponse)
def agent_project_index(project_id: str) -> HTMLResponse:
    return HTMLResponse(
        render_agent_page(project_id),
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "Expires": "0",
        },
    )


@app.get("/admin", response_class=HTMLResponse)
def admin_index() -> HTMLResponse:
    return HTMLResponse(
        render_lab_page(),
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "Expires": "0",
        },
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/config")
def read_config() -> JSONResponse:
    return JSONResponse(json.loads(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8")))


@app.get("/api/ai/settings")
def read_ai_settings() -> JSONResponse:
    saved = AI_SETTINGS_STORE.load()
    return JSONResponse(
        {
            **saved,
            "api_key_configured": bool(saved.get("ai_api_key")),
            "ai_api_key": "",
            "pdf_rescue": _public_pdf_rescue_settings(saved.get("pdf_rescue") if isinstance(saved.get("pdf_rescue"), dict) else {}),
        }
    )


@app.get("/api/number-format/settings")
def read_number_format_settings() -> JSONResponse:
    return JSONResponse(NUMBER_FORMAT_STORE.load())


@app.get("/api/user-settings")
def read_user_settings() -> JSONResponse:
    saved = USER_SETTINGS_STORE.load()
    ai_settings = dict(saved.get("ai") or {})
    benchmark_settings = dict(saved.get("benchmark") or {})
    pdf_rescue_settings = dict(saved.get("pdf_rescue") or {})
    return JSONResponse(
        {
            **saved,
            "ai": {
                **ai_settings,
                "api_key_configured": bool(ai_settings.get("ai_api_key")),
                "ai_api_key": "",
            },
            "benchmark": {
                **benchmark_settings,
                "api_key_configured": bool(benchmark_settings.get("api_key")),
                "api_key": "",
            },
            "pdf_rescue": _public_pdf_rescue_settings(pdf_rescue_settings),
        }
    )


@app.post("/api/user-settings")
def save_user_settings(payload: dict[str, Any] = Body(...)) -> JSONResponse:
    current = USER_SETTINGS_STORE.load()
    ai_payload = dict(payload.get("ai") or {})
    benchmark_payload = dict(payload.get("benchmark") or {})
    pdf_rescue_payload = dict(payload.get("pdf_rescue") or {})
    regional_payload = dict(payload.get("regional") or {})
    user_payload = dict(payload.get("user") or {})

    decimal_separator = str(regional_payload.get("decimal_separator") or current["regional"].get("decimal_separator") or ",")
    thousand_separator = str(regional_payload.get("thousand_separator") or current["regional"].get("thousand_separator") or "")
    if decimal_separator not in {",", "."}:
        raise HTTPException(status_code=400, detail="El separador decimal debe ser ',' o '.'.")
    if thousand_separator not in {"", ".", ","}:
        raise HTTPException(status_code=400, detail="El separador de miles debe ser vacío, '.' o ','.")
    if thousand_separator and thousand_separator == decimal_separator:
        raise HTTPException(status_code=400, detail="Los separadores decimal y de miles no pueden ser iguales.")

    ai_provider = _normalize_pipeline_ai_provider_name(
        ai_payload.get("ai_provider") or current["ai"].get("ai_provider", "deepseek"),
        default="disabled",
    )
    current_ai_provider = _normalize_pipeline_ai_provider_name(current["ai"].get("ai_provider", "disabled"), default="disabled")
    api_key = str(ai_payload.get("ai_api_key", "")).strip()
    if ai_provider == "disabled":
        api_key = ""
    stored_api_key = current["ai"].get("ai_api_key", "") if current_ai_provider == ai_provider else ""
    ai_model = _resolve_pipeline_ai_model(
        ai_provider,
        ai_payload.get("ai_model"),
        current["ai"].get("ai_model"),
        current_ai_provider,
    )
    ai_base_url = _resolve_pipeline_ai_base_url(
        ai_provider,
        ai_payload.get("ai_base_url"),
        current["ai"].get("ai_base_url"),
        current_ai_provider,
    )
    benchmark_api_key = str(benchmark_payload.get("api_key", "")).strip()
    current_pdf_rescue = current.get("pdf_rescue") if isinstance(current.get("pdf_rescue"), dict) else {}
    pdf_rescue_provider = str(pdf_rescue_payload.get("provider") or current_pdf_rescue.get("provider") or "docling").strip().lower()
    docling_api_key = str(pdf_rescue_payload.get("api_key", "")).strip()
    stored_docling_api_key = current_pdf_rescue.get("api_key", "") if pdf_rescue_provider == current_pdf_rescue.get("provider", "docling") else ""
    pdf_rescue_settings = _sanitize_pdf_rescue_settings(
        {
            **pdf_rescue_payload,
            "provider": pdf_rescue_provider,
            "api_key": docling_api_key or stored_docling_api_key,
        },
        current=current_pdf_rescue,
    )
    saved = USER_SETTINGS_STORE.save(
        {
            "ai": {
                "ai_available": _boolish(ai_payload.get("ai_available", current["ai"].get("ai_available", True))),
                "ai_manual": _boolish(ai_payload.get("ai_manual", current["ai"].get("ai_manual", False))),
                "ai_auto": _boolish(ai_payload.get("ai_auto", current["ai"].get("ai_auto", True))),
                "ai_provider": ai_provider,
                "ai_api_key": "" if ai_provider == "disabled" else (api_key or stored_api_key),
                "ai_model": ai_model,
                "ai_base_url": ai_base_url,
            },
            "benchmark": {
                "provider": _normalize_benchmark_provider_name(
                    benchmark_payload.get("provider") or current["benchmark"].get("provider", "gemini")
                ),
                "api_key": benchmark_api_key or current["benchmark"].get("api_key", ""),
                "model": _resolve_benchmark_model(
                    _normalize_benchmark_provider_name(
                        benchmark_payload.get("provider") or current["benchmark"].get("provider", "gemini")
                    ),
                    benchmark_payload.get("model"),
                    current["benchmark"].get("model"),
                ),
                "base_url": str(
                    benchmark_payload.get("base_url")
                    or current["benchmark"].get("base_url")
                    or benchmark_provider_defaults(str(benchmark_payload.get("provider") or current["benchmark"].get("provider", "gemini"))).get("base_url", "")
                ),
                "country_focus": str(benchmark_payload.get("country_focus") or current["benchmark"].get("country_focus", "Colombia")),
                "alternate_countries": _listish(
                    benchmark_payload.get("alternate_countries"),
                    default=current["benchmark"].get("alternate_countries", []),
                ),
                "allow_international_refs": _boolish(
                    benchmark_payload.get("allow_international_refs", current["benchmark"].get("allow_international_refs", False))
                ),
                "import_markup_percent": _floatish(
                    benchmark_payload.get("import_markup_percent"),
                    default=float(current["benchmark"].get("import_markup_percent", 30.0)),
                ),
                "allow_marketplace": _boolish(
                    benchmark_payload.get("allow_marketplace", current["benchmark"].get("allow_marketplace", True))
                ),
                "minimum_compatibility": str(
                    benchmark_payload.get("minimum_compatibility")
                    or current["benchmark"].get("minimum_compatibility", "equivalente")
                ),
                "confidence_threshold": _floatish(
                    benchmark_payload.get("confidence_threshold"),
                    default=float(current["benchmark"].get("confidence_threshold", 0.55)),
                ),
                "ai_batch_size": _intish(
                    benchmark_payload.get("ai_batch_size"),
                    default=int(current["benchmark"].get("ai_batch_size", 10)),
                ),
                "target_sources_per_item": _intish(
                    benchmark_payload.get("target_sources_per_item"),
                    default=int(current["benchmark"].get("target_sources_per_item", 3)),
                ),
            },
            "pdf_rescue": pdf_rescue_settings,
            "regional": {
                "country": str(regional_payload.get("country") or current["regional"].get("country", "")),
                "state": str(regional_payload.get("state") or current["regional"].get("state", "")),
                "city": str(regional_payload.get("city") or current["regional"].get("city", "")),
                "currency": str(regional_payload.get("currency") or current["regional"].get("currency", "COP")),
                "timezone": str(regional_payload.get("timezone") or current["regional"].get("timezone", "America/Bogota")),
                "language": str(regional_payload.get("language") or current["regional"].get("language", "es")),
                "decimal_separator": decimal_separator,
                "thousand_separator": thousand_separator,
                "null_label": str(regional_payload.get("null_label") or current["regional"].get("null_label", "null")),
                "hide_decimals": _boolish(regional_payload.get("hide_decimals", current["regional"].get("hide_decimals", True))),
            },
            "user": {
                "first_name": str(user_payload.get("first_name") or current["user"].get("first_name", "")),
                "last_name": str(user_payload.get("last_name") or current["user"].get("last_name", "")),
                "company": str(user_payload.get("company") or current["user"].get("company", "")),
                "email": str(user_payload.get("email") or current["user"].get("email", "")),
            },
        }
    )
    AI_SETTINGS_STORE.save(saved["ai"])
    AI_SETTINGS_STORE.save({"pdf_rescue": saved.get("pdf_rescue", {})})
    NUMBER_FORMAT_STORE.save(
        {
            "decimal_separator": saved["regional"]["decimal_separator"],
            "thousand_separator": saved["regional"]["thousand_separator"],
            "null_label": saved["regional"]["null_label"],
            "hide_decimals": saved["regional"]["hide_decimals"],
        }
    )
    return JSONResponse(
        {
            **saved,
            "ai": {
                **saved["ai"],
                "api_key_configured": bool(saved["ai"].get("ai_api_key")),
                "ai_api_key": "",
            },
            "benchmark": {
                **saved["benchmark"],
                "api_key_configured": bool(saved["benchmark"].get("api_key")),
                "api_key": "",
            },
            "pdf_rescue": _public_pdf_rescue_settings(saved.get("pdf_rescue") if isinstance(saved.get("pdf_rescue"), dict) else {}),
        }
    )


@app.post("/api/pdf-rescue/test")
def test_pdf_rescue_connection(payload: dict[str, Any] = Body(...)) -> JSONResponse:
    pdf_rescue_payload = dict(payload.get("pdf_rescue") or payload or {})
    current = USER_SETTINGS_STORE.load().get("pdf_rescue", {})
    settings_payload = _sanitize_pdf_rescue_settings(pdf_rescue_payload, current=current if isinstance(current, dict) else {})
    if not settings_payload.get("enabled"):
        raise HTTPException(status_code=400, detail="Activa Docling Serve antes de probar el rescate PDF.")
    if settings_payload.get("provider") != "docling":
        raise HTTPException(status_code=400, detail="Por ahora el rescate PDF soporta Docling Serve.")
    adapter = DoclingPdfAdapter(_build_docling_settings(settings_payload))
    status = adapter.healthcheck()
    if not status.get("ok"):
        reason = status.get("error") or status.get("status_code") or "sin respuesta"
        raise HTTPException(
            status_code=400,
            detail=f"No fue posible conectar con Docling Serve en {status.get('base_url')}: {reason}",
        )
    return JSONResponse(
        {
            "ok": True,
            "provider": "docling",
            "base_url": status.get("base_url"),
            "checked_path": status.get("checked_path"),
            "status_code": status.get("status_code"),
            "pdf_rescue": _public_pdf_rescue_settings(settings_payload),
        }
    )


@app.post("/api/benchmark/models")
def list_benchmark_models(payload: dict[str, Any] = Body(...)) -> JSONResponse:
    saved = USER_SETTINGS_STORE.load().get("benchmark", {})
    benchmark_payload = dict(payload.get("benchmark") or payload.get("benchmark_settings") or payload or {})
    provider = str(benchmark_payload.get("provider") or saved.get("provider") or "gemini")
    defaults = benchmark_provider_defaults(provider)
    api_key = str(benchmark_payload.get("api_key") or saved.get("api_key") or "")
    base_url = str(benchmark_payload.get("base_url") or saved.get("base_url") or defaults.get("base_url") or "")
    models = provider_model_choices(provider, api_key=api_key, base_url=base_url)
    return JSONResponse(
        {
            "provider": provider,
            "models": models,
            "recommended_model": defaults.get("model", ""),
        }
    )


@app.post("/api/benchmark/test")
def test_benchmark_ai_connection(payload: dict[str, Any] = Body(...)) -> JSONResponse:
    benchmark_runtime = _build_benchmark_ai_runtime(payload)
    if not benchmark_runtime.get("available"):
        raise HTTPException(status_code=400, detail="Configura proveedor y API key en Benchmark IA antes de probar.")

    settings = BenchmarkAISettings(
        provider=str(benchmark_runtime["provider"]),
        api_key=str(benchmark_runtime["api_key"]),
        model=str(benchmark_runtime["model"]),
        base_url=str(benchmark_runtime["base_url"]),
    )
    system_prompt = (
        "Actúa como analista de compras en una microprueba de benchmark. "
        "Devuelve solo JSON válido con: ok (boolean), market_note (string corto), "
        "suggested_unit_cost (number o null), confidence (number entre 0 y 1), "
        "sources (lista corta de objetos con title y url). "
        "Si el proveedor soporta búsqueda web, intenta ubicar una referencia breve en Colombia. "
        "No escribas texto fuera del JSON."
    )
    user_payload = {
        "task": "micro_benchmark_connectivity_check",
        "item": {
            "item_uid": "TEST-BM-0001",
            "descripcion": "Guantes de nitrilo caja x 100",
            "unidad_medida": "CAJA",
            "cantidad": 1,
            "precio_referencia_entidad": 35000,
            "pais_objetivo": "Colombia",
        },
    }
    try:
        response = invoke_benchmark_ai_batch(
            settings=settings,
            system_prompt=system_prompt,
            user_payload=user_payload,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"No fue posible conectar Benchmark IA: {exc}") from exc

    parsed: dict[str, Any] = {}
    try:
        parsed = _parse_json_object(response.content)
    except Exception:
        parsed = {}
    return JSONResponse(
        {
            "provider": response.provider_name,
            "model": response.model,
            "ok": True,
            "raw_response": response.content,
            "parsed_response": parsed,
            "queries": list(response.metadata.get("queries") or []),
            "sources": list(response.metadata.get("sources") or []),
        }
    )


@app.get("/api/fx/summary")
def read_fx_summary(currency: str = "COP") -> JSONResponse:
    try:
        summary = fetch_fx_summary(currency)
        return JSONResponse(summary.to_dict())
    except Exception as exc:
        return JSONResponse(
            {
                "target_currency": (currency or "COP").upper(),
                "supported": False,
                "rate_date": None,
                "usd_to_target": None,
                "eur_to_target": None,
                "source_label": "Fuentes oficiales no disponibles en este momento",
                "source_urls": [],
                "notes": [f"No fue posible consultar la tasa oficial diaria: {exc}"],
            },
            status_code=200,
        )


@app.post("/api/number-format/settings")
def save_number_format_settings(payload: dict[str, Any] = Body(...)) -> JSONResponse:
    decimal_separator = str(payload.get("decimal_separator") or ",")
    thousand_separator = str(payload.get("thousand_separator") or "")
    null_label = str(payload.get("null_label") or "null")
    hide_decimals = _boolish(payload.get("hide_decimals"), default=True)
    if decimal_separator not in {",", "."}:
        raise HTTPException(status_code=400, detail="El separador decimal debe ser ',' o '.'.")
    if thousand_separator not in {"", ".", ","}:
        raise HTTPException(status_code=400, detail="El separador de miles debe ser vacío, '.' o ','.")
    if thousand_separator and thousand_separator == decimal_separator:
        raise HTTPException(status_code=400, detail="Los separadores decimal y de miles no pueden ser iguales.")
    saved = NUMBER_FORMAT_STORE.save(
        {
            "decimal_separator": decimal_separator,
            "thousand_separator": thousand_separator,
            "null_label": null_label,
            "hide_decimals": hide_decimals,
        }
    )
    return JSONResponse(saved)


@app.post("/api/ai/settings")
def save_ai_settings(payload: dict[str, Any] = Body(...)) -> JSONResponse:
    current = AI_SETTINGS_STORE.load()
    ai_provider = _normalize_pipeline_ai_provider_name(
        payload.get("ai_provider") or current.get("ai_provider", "disabled"),
        default="disabled",
    )
    current_ai_provider = _normalize_pipeline_ai_provider_name(current.get("ai_provider", "disabled"), default="disabled")
    api_key = str(payload.get("ai_api_key", "")).strip()
    if ai_provider == "disabled":
        api_key = ""
    stored_api_key = current.get("ai_api_key", "") if current_ai_provider == ai_provider else ""
    ai_model = _resolve_pipeline_ai_model(
        ai_provider,
        payload.get("ai_model"),
        current.get("ai_model"),
        current_ai_provider,
    )
    ai_base_url = _resolve_pipeline_ai_base_url(
        ai_provider,
        payload.get("ai_base_url"),
        current.get("ai_base_url"),
        current_ai_provider,
    )
    current_pdf_rescue = current.get("pdf_rescue") if isinstance(current.get("pdf_rescue"), dict) else {}
    pdf_rescue_payload = dict(payload.get("pdf_rescue") or {})
    pdf_rescue_settings = _sanitize_pdf_rescue_settings(
        {
            **pdf_rescue_payload,
            "api_key": str(pdf_rescue_payload.get("api_key") or "").strip() or current_pdf_rescue.get("api_key", ""),
        },
        current=current_pdf_rescue,
    )
    saved = AI_SETTINGS_STORE.save(
        {
            "ai_available": _boolish(payload.get("ai_available", current.get("ai_available", False))),
            "ai_manual": _boolish(payload.get("ai_manual", current.get("ai_manual", False))),
            "ai_auto": _boolish(payload.get("ai_auto", current.get("ai_auto", False))),
            "ai_provider": ai_provider,
            "ai_api_key": "" if ai_provider == "disabled" else (api_key or stored_api_key),
            "ai_model": ai_model,
            "ai_base_url": ai_base_url,
            "pdf_rescue": pdf_rescue_settings,
        }
    )
    return JSONResponse(
        {
            **saved,
            "api_key_configured": bool(saved.get("ai_api_key")),
            "ai_api_key": "",
            "pdf_rescue": _public_pdf_rescue_settings(saved.get("pdf_rescue") if isinstance(saved.get("pdf_rescue"), dict) else {}),
        }
    )


@app.get("/api/lab-precedents")
def list_lab_precedents(limit: int = 30) -> JSONResponse:
    return JSONResponse({"items": LAB_PRECEDENT_STORE.list_recent(limit=limit)})


@app.get("/api/projects")
def list_projects() -> JSONResponse:
    projects = []
    for project in PROJECT_STORE.list_projects():
        project_id = str(project.get("project_id") or "")
        projects.append(
            {
                **project,
                "runtime": PROJECT_RUNTIME_STORE.summarize(project_id) if project_id else {},
            }
        )
    return JSONResponse({"projects": projects})


@app.post("/api/projects")
def create_project(payload: dict[str, Any] = Body(...)) -> JSONResponse:
    name = str(payload.get("name") or "").strip()
    source_name = str(payload.get("source_name") or "").strip()
    try:
        summary = PROJECT_STORE.create(name=name, source_name=source_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    _save_project_runtime_state(
        summary["project_id"],
        {"benchmark_settings": _sanitize_project_benchmark_settings({})},
    )
    return JSONResponse(summary)


@app.delete("/api/projects/{project_id}")
def delete_project(project_id: str) -> JSONResponse:
    try:
        deleted = PROJECT_STORE.delete(project_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado") from exc
    PROJECT_RUNTIME_STORE.delete(project_id)
    return JSONResponse(
        {
            "deleted": True,
            "project_id": deleted["project_id"],
            "name": deleted["name"],
        }
    )


@app.get("/api/projects/{project_id}")
def load_project(project_id: str) -> JSONResponse:
    try:
        project = PROJECT_STORE.load(project_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado") from exc
    extraction_runs = []
    for run_id in project.get("modules", {}).get("extraction", {}).get("saved_run_ids", []):
        try:
            record = RESULT_STORE.load(run_id)
            extraction_runs.append(
                {
                    **RESULT_STORE.summarize(record),
                    "project_id": project_id,
                }
            )
        except FileNotFoundError:
            continue
    return JSONResponse(
        {
            "project": {
                "project_id": project["project_id"],
                "name": project.get("name", project["project_id"]),
                "created_at": project.get("created_at"),
                "updated_at": project.get("updated_at"),
                "status": project.get("status", "active"),
                "source_files": project.get("source_files", []),
            },
            "modules": {
                "extraction": {
                    "saved_runs": extraction_runs,
                },
                "normalization": {
                    "status": "available",
                },
            },
            "runtime": _benchmark_runtime_snapshot(project_id),
        }
    )


@app.get("/api/projects/{project_id}/notes")
def load_project_notes(project_id: str) -> JSONResponse:
    try:
        PROJECT_STORE.load(project_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado") from exc
    state = PROJECT_RUNTIME_STORE.load(project_id)
    return JSONResponse(
        {
            "project_id": project_id,
            "review_notes": state.get("review_notes") or {},
        }
    )


@app.post("/api/projects/{project_id}/notes")
def save_project_notes(project_id: str, payload: dict[str, Any] = Body(...)) -> JSONResponse:
    try:
        PROJECT_STORE.load(project_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado") from exc
    current_state = PROJECT_RUNTIME_STORE.load(project_id)
    current_notes = dict(current_state.get("review_notes") or {})
    incoming = dict(payload.get("review_notes") or payload or {})
    allowed_keys = ("general", "source", "extraction", "normalization", "benchmark", "budget")
    merged = {
        key: str(incoming.get(key, current_notes.get(key, "")) or "")
        for key in allowed_keys
    }
    state = _save_project_runtime_state(project_id, {"review_notes": merged})
    return JSONResponse({"project_id": project_id, "review_notes": state.get("review_notes") or {}})


@app.post("/api/projects/{project_id}/pipeline-state")
def save_project_pipeline_state(project_id: str, payload: dict[str, Any] = Body(...)) -> JSONResponse:
    try:
        PROJECT_STORE.load(project_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado") from exc
    updates: dict[str, Any] = {}
    for source_key, target_key in (
        ("batch_payload", "batch_payload"),
        ("normalized_payload", "normalized_payload"),
        ("benchmark_payload", "benchmark_payload"),
        ("budget_payload", "budget_payload"),
        ("processing", "processing"),
        ("benchmark_settings", "benchmark_settings"),
        ("module_settings", "module_settings"),
    ):
        if source_key in payload:
            value = payload.get(source_key)
            if source_key == "benchmark_settings" and isinstance(value, dict):
                value = _sanitize_project_benchmark_settings(value)
            updates[target_key] = value
    state = _save_project_runtime_state(project_id, updates)
    return JSONResponse({"project_id": project_id, "state": state, "summary": PROJECT_RUNTIME_STORE.summarize(project_id)})


@app.post("/api/projects/{project_id}/benchmark/start")
def start_project_benchmark(project_id: str, payload: dict[str, Any] = Body(...)) -> JSONResponse:
    try:
        PROJECT_STORE.load(project_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado") from exc
    runtime_updates: dict[str, Any] = {}
    normalized_payload = payload.get("normalized_payload")
    if "normalized_payload" in payload and (normalized_payload is None or isinstance(normalized_payload, dict)):
        runtime_updates["normalized_payload"] = normalized_payload
    benchmark_payload = payload.get("benchmark_payload")
    if "benchmark_payload" in payload and (benchmark_payload is None or isinstance(benchmark_payload, dict)):
        runtime_updates["benchmark_payload"] = benchmark_payload
    budget_payload = payload.get("budget_payload")
    if "budget_payload" in payload and (budget_payload is None or isinstance(budget_payload, dict)):
        runtime_updates["budget_payload"] = budget_payload
    batch_payload = payload.get("batch_payload")
    if "batch_payload" in payload and (batch_payload is None or isinstance(batch_payload, dict)):
        runtime_updates["batch_payload"] = batch_payload
    benchmark_settings = _sanitize_project_benchmark_settings(dict(payload.get("benchmark_settings") or {}))
    if "benchmark_settings" in payload:
        runtime_updates["benchmark_settings"] = benchmark_settings
    if runtime_updates:
        _save_project_runtime_state(project_id, runtime_updates)
    snapshot = _ensure_benchmark_job(project_id, benchmark_settings or None)
    return JSONResponse(snapshot)


@app.post("/api/projects/{project_id}/benchmark/cancel")
def cancel_project_benchmark(project_id: str) -> JSONResponse:
    try:
        PROJECT_STORE.load(project_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado") from exc
    _request_benchmark_cancel(project_id)
    _save_project_runtime_state(
        project_id,
        {
            "benchmark_cancel_requested": True,
            "benchmark_job_token": None,
            "benchmark_progress": None,
            "processing": {
                "status": "ready",
                "stage": "Benchmark",
                "detail": "Benchmark interrumpido por una nueva solicitud.",
                "started_at": None,
            },
        },
    )
    return JSONResponse(_benchmark_runtime_snapshot(project_id))


@app.get("/api/projects/{project_id}/benchmark/status")
def project_benchmark_status(project_id: str) -> JSONResponse:
    try:
        PROJECT_STORE.load(project_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado") from exc
    state = PROJECT_RUNTIME_STORE.load(project_id)
    processing = state.get("processing") or {}
    normalized_payload = state.get("normalized_payload")
    benchmark_payload = state.get("benchmark_payload")
    if (
        processing.get("status") == "processing"
        and _has_normalized_rows(normalized_payload)
        and not _is_benchmark_payload_complete(benchmark_payload)
        and not _is_benchmark_job_running(project_id)
    ):
        return JSONResponse(_ensure_benchmark_job(project_id, state.get("benchmark_settings") or None))
    return JSONResponse(_benchmark_runtime_snapshot(project_id))


@app.post("/api/projects/{project_id}/source-files")
async def upload_project_source_files(project_id: str, files: list[UploadFile] = File(...)) -> JSONResponse:
    if not files:
        raise HTTPException(status_code=400, detail="Debes subir al menos un archivo")
    stored_files: list[tuple[str, bytes]] = []
    for file in files:
        content = await file.read()
        stored_files.append((file.filename or "archivo", content))
    try:
        source_files = PROJECT_STORE.save_source_files(project_id=project_id, files=stored_files)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado") from exc
    return JSONResponse({"project_id": project_id, "source_files": source_files})


@app.get("/api/projects/{project_id}/source-files/{file_id}/download")
def download_project_source_file(project_id: str, file_id: str) -> FileResponse:
    try:
        path, metadata = PROJECT_STORE.get_source_file(project_id=project_id, file_id=file_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Archivo fuente no encontrado") from exc
    return FileResponse(path=path, filename=str(metadata.get("name") or path.name))


@app.delete("/api/projects/{project_id}/source-files/{file_id}")
def delete_project_source_file(project_id: str, file_id: str) -> JSONResponse:
    try:
        deleted = PROJECT_STORE.delete_source_file(project_id=project_id, file_id=file_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Archivo fuente no encontrado") from exc
    return JSONResponse({"deleted": True, "project_id": project_id, "file_id": file_id, "name": deleted.get("name")})


@app.post("/api/projects/{project_id}/reprocess")
def reprocess_project_source_files(project_id: str, payload: dict[str, Any] = Body(...)) -> JSONResponse:
    try:
        stored_files = PROJECT_STORE.iter_source_file_paths(project_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado") from exc
    if not stored_files:
        raise HTTPException(status_code=400, detail="Este proyecto no tiene archivos fuente guardados")

    _request_benchmark_cancel(project_id)
    _save_project_runtime_state(
        project_id,
        {
            "normalized_payload": None,
            "benchmark_payload": None,
            "benchmark_progress": None,
            "budget_payload": None,
            "benchmark_cancel_requested": True,
            "benchmark_job_token": None,
            "processing": {
                "status": "processing",
                "stage": "Extracción",
                "detail": "Leyendo archivos y armando extracción.",
                "started_at": datetime.now(timezone.utc).isoformat(),
            },
        },
    )

    ai_runtime = _build_ai_runtime(
        ai_available=str(payload.get("ai_available", "")),
        ai_manual=str(payload.get("ai_manual", "")),
        ai_auto=str(payload.get("ai_auto", "")),
        ai_provider=str(payload.get("ai_provider", "")),
        ai_api_key=str(payload.get("ai_api_key", "")),
        ai_model=str(payload.get("ai_model", "")),
        ai_base_url=str(payload.get("ai_base_url", "")),
    )
    pdf_rescue_runtime = _build_pdf_rescue_runtime(payload)
    document_engine = str(payload.get("document_engine") or "auto")
    pdf_lab_policy = str(payload.get("pdf_lab_policy") or "deterministic_focused")

    results: list[dict[str, Any]] = []
    batch_errors: list[dict[str, str]] = []
    for path, source_name in stored_files:
        suffix = path.suffix.lower()
        if suffix not in {".xlsx", ".xls", ".csv", ".xlsm", ".xltx", ".xltm", ".pdf"}:
            batch_errors.append({"file_name": source_name, "error": "Unsupported file type"})
            continue
        resolved_engine = _resolve_document_engine(suffix, document_engine)
        try:
            result = _process_document_with_policy(
                pipeline_file_type=resolved_engine,
                temp_path=path,
                ai_runtime=ai_runtime,
                pdf_rescue_runtime=pdf_rescue_runtime,
                requested_pdf_policy=pdf_lab_policy,
                source_name=source_name,
            )
            result["uploaded_file_name"] = source_name
            result["ai_runtime"] = _public_ai_runtime(ai_runtime)
            result["pdf_rescue_runtime"] = _public_pdf_rescue_settings(pdf_rescue_runtime)
            results.append(result)
        except PipelineError as exc:
            batch_errors.append({"file_name": source_name, "error": str(exc)})
        except Exception as exc:  # pragma: no cover
            batch_errors.append({"file_name": source_name, "error": f"Unexpected processing error: {exc}"})

    return JSONResponse(
        {
            "batch_summary": _build_batch_summary(results, batch_errors),
            "results": results,
            "errors": batch_errors,
            "ai_runtime": _public_ai_runtime(ai_runtime),
            "pdf_rescue_runtime": _public_pdf_rescue_settings(pdf_rescue_runtime),
        }
    )


@app.post("/api/ai/test")
def test_ai_connection(payload: dict[str, Any] = Body(...)) -> JSONResponse:
    ai_runtime = _build_ai_runtime(
        ai_available=str(payload.get("ai_available", "false")),
        ai_manual=str(payload.get("ai_manual", "false")),
        ai_auto=str(payload.get("ai_auto", "false")),
        ai_provider=str(payload.get("ai_provider", "disabled")),
        ai_api_key=str(payload.get("ai_api_key", "")),
        ai_model=str(payload.get("ai_model", "deepseek-chat")),
        ai_base_url=str(payload.get("ai_base_url", "https://api.deepseek.com")),
    )
    if not ai_runtime.get("available"):
        raise HTTPException(status_code=400, detail="Configura proveedor y API key antes de probar la IA")

    provider = _build_ai_provider(ai_runtime)
    if provider is None:
        raise HTTPException(status_code=400, detail="El proveedor IA configurado no est\u00e1 soportado para extracci\u00f3n")
    response = provider.resolve(
        AIResolutionRequest(
            task="resolve_header_ambiguity",
            entity_type="item",
            sheet_name="test_connection",
            header_values=["ITEM", "DESCRIPCION", "VALOR REFERENCIA", "VALOR PROMEDIO TOTAL"],
            unresolved_fields=["valor_total"],
            existing_matches={"descripcion": 2},
            metadata={
                "candidate_bindings": {
                    "valor_total": [
                        {
                            "column_index": 3,
                            "column_letter": "C",
                            "header_text": "VALOR REFERENCIA",
                            "confidence": 0.88,
                            "matched_alias": "valor total",
                        },
                        {
                            "column_index": 4,
                            "column_letter": "D",
                            "header_text": "VALOR PROMEDIO TOTAL",
                            "confidence": 0.93,
                            "matched_alias": "valor total",
                        },
                    ]
                },
                "warning_codes": ["ambiguous_candidates"],
                "invocation_mode": "manual" if ai_runtime.get("manual_mode") else "auto",
                "policy": "Choose only among the supplied columns and never invent data.",
            },
        )
    )
    return JSONResponse(
        {
            "success": True,
            "provider": response.provider_name,
            "model": ai_runtime["model"],
            "notes": list(response.notes),
            "suggestions": [
                {
                    "field_name": suggestion.field_name,
                    "column_index": suggestion.column_index,
                    "confidence": suggestion.confidence,
                    "rationale": suggestion.rationale,
                }
                for suggestion in response.suggestions
            ],
        }
    )


@app.post("/api/process")
async def process_document(
    file: UploadFile = File(...),
    document_engine: str = Form("auto"),
    pdf_lab_policy: str = Form("deterministic_focused"),
    ai_available: str = Form("false"),
    ai_manual: str = Form("false"),
    ai_auto: str = Form("false"),
    ai_provider: str = Form("disabled"),
    ai_api_key: str = Form(""),
    ai_model: str = Form("deepseek-chat"),
    ai_base_url: str = Form("https://api.deepseek.com"),
    pdf_rescue_enabled: str = Form("false"),
    pdf_rescue_provider: str = Form("docling"),
    docling_base_url: str = Form("http://127.0.0.1:5001"),
    docling_api_key: str = Form(""),
    docling_timeout_seconds: str = Form("120"),
    docling_ocr_mode: str = Form("auto"),
    docling_table_mode: str = Form("accurate"),
) -> JSONResponse:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".xlsx", ".xls", ".csv", ".xlsm", ".xltx", ".xltm", ".pdf"}:
        raise HTTPException(status_code=400, detail="Unsupported file type")

    ai_runtime = _build_ai_runtime(
        ai_available=ai_available,
        ai_manual=ai_manual,
        ai_auto=ai_auto,
        ai_provider=ai_provider,
        ai_api_key=ai_api_key,
        ai_model=ai_model,
        ai_base_url=ai_base_url,
    )
    resolved_engine = _resolve_document_engine(suffix, document_engine)
    pdf_rescue_runtime = _build_pdf_rescue_runtime(
        {
            "pdf_rescue_enabled": pdf_rescue_enabled,
            "pdf_rescue_provider": pdf_rescue_provider,
            "docling_base_url": docling_base_url,
            "docling_api_key": docling_api_key,
            "docling_timeout_seconds": docling_timeout_seconds,
            "docling_ocr_mode": docling_ocr_mode,
            "docling_table_mode": docling_table_mode,
        }
    )
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            temp_file.write(await file.read())
            temp_path = Path(temp_file.name)
            result = _process_document_with_policy(
                pipeline_file_type=resolved_engine,
                temp_path=temp_path,
                ai_runtime=ai_runtime,
                pdf_rescue_runtime=pdf_rescue_runtime,
                requested_pdf_policy=pdf_lab_policy,
                source_name=file.filename or temp_path.name,
            )
            result["uploaded_file_name"] = file.filename
            result["ai_runtime"] = _public_ai_runtime(ai_runtime)
            result["pdf_rescue_runtime"] = _public_pdf_rescue_settings(pdf_rescue_runtime)
            return JSONResponse(result)
    except PipelineError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # pragma: no cover
        raise HTTPException(status_code=500, detail=f"Unexpected processing error: {exc}") from exc
    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink(missing_ok=True)


@app.post("/api/process-batch")
async def process_batch(
    files: list[UploadFile] = File(...),
    document_engine: str = Form("auto"),
    pdf_lab_policy: str = Form("deterministic_focused"),
    ai_available: str = Form("false"),
    ai_manual: str = Form("false"),
    ai_auto: str = Form("false"),
    ai_provider: str = Form("disabled"),
    ai_api_key: str = Form(""),
    ai_model: str = Form("deepseek-chat"),
    ai_base_url: str = Form("https://api.deepseek.com"),
    pdf_rescue_enabled: str = Form("false"),
    pdf_rescue_provider: str = Form("docling"),
    docling_base_url: str = Form("http://127.0.0.1:5001"),
    docling_api_key: str = Form(""),
    docling_timeout_seconds: str = Form("120"),
    docling_ocr_mode: str = Form("auto"),
    docling_table_mode: str = Form("accurate"),
) -> JSONResponse:
    if not files:
        raise HTTPException(status_code=400, detail="At least one file is required")

    results: list[dict] = []
    batch_errors: list[dict[str, str]] = []
    ai_runtime = _build_ai_runtime(
        ai_available=ai_available,
        ai_manual=ai_manual,
        ai_auto=ai_auto,
        ai_provider=ai_provider,
        ai_api_key=ai_api_key,
        ai_model=ai_model,
        ai_base_url=ai_base_url,
    )
    pdf_rescue_runtime = _build_pdf_rescue_runtime(
        {
            "pdf_rescue_enabled": pdf_rescue_enabled,
            "pdf_rescue_provider": pdf_rescue_provider,
            "docling_base_url": docling_base_url,
            "docling_api_key": docling_api_key,
            "docling_timeout_seconds": docling_timeout_seconds,
            "docling_ocr_mode": docling_ocr_mode,
            "docling_table_mode": docling_table_mode,
        }
    )

    for file in files:
        suffix = Path(file.filename or "").suffix.lower()
        if suffix not in {".xlsx", ".xls", ".csv", ".xlsm", ".xltx", ".xltm", ".pdf"}:
            batch_errors.append({"file_name": file.filename or "unknown", "error": "Unsupported file type"})
            continue

        resolved_engine = _resolve_document_engine(suffix, document_engine)
        temp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
                temp_file.write(await file.read())
                temp_path = Path(temp_file.name)
            result = _process_document_with_policy(
                pipeline_file_type=resolved_engine,
                temp_path=temp_path,
                ai_runtime=ai_runtime,
                pdf_rescue_runtime=pdf_rescue_runtime,
                requested_pdf_policy=pdf_lab_policy,
                source_name=file.filename or temp_path.name,
            )
            result["uploaded_file_name"] = file.filename
            result["ai_runtime"] = _public_ai_runtime(ai_runtime)
            result["pdf_rescue_runtime"] = _public_pdf_rescue_settings(pdf_rescue_runtime)
            results.append(result)
        except PipelineError as exc:
            batch_errors.append({"file_name": file.filename or "unknown", "error": str(exc)})
        except Exception as exc:  # pragma: no cover
            batch_errors.append(
                {"file_name": file.filename or "unknown", "error": f"Unexpected processing error: {exc}"}
            )
        finally:
            if temp_path and temp_path.exists():
                temp_path.unlink(missing_ok=True)

    return JSONResponse(
        {
            "batch_summary": _build_batch_summary(results, batch_errors),
            "results": results,
            "errors": batch_errors,
            "ai_runtime": _public_ai_runtime(ai_runtime),
            "pdf_rescue_runtime": _public_pdf_rescue_settings(pdf_rescue_runtime),
        }
    )


@app.get("/api/saved-results")
def list_saved_results() -> JSONResponse:
    return JSONResponse({"saved_results": RESULT_STORE.list_saved()})


@app.post("/api/saved-results")
def save_result(payload: dict[str, Any] = Body(...)) -> JSONResponse:
    name = str(payload.get("name") or "").strip()
    stored_payload = payload.get("payload")
    normalized_payload = payload.get("normalized_payload")
    benchmark_payload = payload.get("benchmark_payload")
    budget_study_payload = payload.get("budget_study_payload")
    project_id = str(payload.get("project_id") or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="Debes asignar un nombre temporal al resultado")
    if not isinstance(stored_payload, dict):
        raise HTTPException(status_code=400, detail="No hay un resultado válido para guardar")
    summary = RESULT_STORE.save(
        name=name,
        payload=stored_payload,
        normalized_payload=normalized_payload if isinstance(normalized_payload, dict) else None,
        benchmark_payload=benchmark_payload if isinstance(benchmark_payload, dict) else None,
        budget_study_payload=budget_study_payload if isinstance(budget_study_payload, dict) else None,
    )
    if project_id:
        try:
            PROJECT_STORE.attach_saved_run(project_id=project_id, run_id=summary["run_id"])
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail="Proyecto no encontrado para asociar la corrida") from exc
        summary["project_id"] = project_id
    return JSONResponse(summary)


@app.get("/api/saved-results/{run_id}")
def load_saved_result(run_id: str) -> JSONResponse:
    try:
        return JSONResponse(RESULT_STORE.load(run_id))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Resultado temporal no encontrado") from exc


@app.get("/api/saved-results/{run_id}/export")
def export_saved_result(run_id: str) -> Response:
    try:
        record = RESULT_STORE.load(run_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Resultado temporal no encontrado") from exc
    return _excel_response(
        export_payload_to_excel(record["payload"]),
        filename=f"{run_id}.xlsx",
    )


@app.get("/api/saved-results/{run_id}/export-final-table")
def export_saved_result_final_table(run_id: str) -> Response:
    try:
        record = RESULT_STORE.load(run_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Resultado temporal no encontrado") from exc
    return _excel_response(
        export_final_tables_to_excel(record["payload"]),
        filename=f"{run_id}_tabla_final.xlsx",
    )


@app.post("/api/export/current")
def export_current_result(payload: dict[str, Any] = Body(...)) -> Response:
    export_name = _safe_filename(str(payload.get("export_name") or "resultado_extraccion"))
    stored_payload = payload.get("payload")
    if not isinstance(stored_payload, dict):
        raise HTTPException(status_code=400, detail="No hay un resultado válido para exportar")
    return _excel_response(
        export_payload_to_excel(stored_payload),
        filename=f"{export_name}.xlsx",
    )


@app.post("/api/export/current/final-table")
def export_current_result_final_table(payload: dict[str, Any] = Body(...)) -> Response:
    export_name = _safe_filename(str(payload.get("export_name") or "resultado_extraccion"))
    stored_payload = payload.get("payload")
    if not isinstance(stored_payload, dict):
        raise HTTPException(status_code=400, detail="No hay un resultado válido para exportar")
    return _excel_response(
        export_final_tables_to_excel(stored_payload),
        filename=f"{export_name}_tabla_final.xlsx",
    )


@app.post("/api/normalize/current")
def normalize_current_result(payload: dict[str, Any] = Body(...)) -> JSONResponse:
    stored_payload = payload.get("payload")
    if not isinstance(stored_payload, dict):
        raise HTTPException(status_code=400, detail="No hay un resultado válido de extracción para normalizar")
    ai_mode = str(payload.get("normalization_mode") or "auto").strip().lower() or "auto"
    ai_runtime = _disabled_ai_runtime()
    ai_provider = None
    effective_ai_mode = "deterministic"
    if ai_mode != "deterministic":
        ai_runtime = _build_ai_runtime(
            ai_available=str(payload.get("ai_available") or ""),
            ai_manual=str(payload.get("ai_manual") or ""),
            ai_auto=str(payload.get("ai_auto") or ""),
            ai_provider=str(payload.get("ai_provider") or ""),
            ai_api_key=str(payload.get("ai_api_key") or ""),
            ai_model=str(payload.get("ai_model") or ""),
            ai_base_url=str(payload.get("ai_base_url") or ""),
        )
        if ai_mode in {"ai_measured", "ai_aggressive"} and ai_runtime.get("available"):
            effective_ai_mode = ai_mode
        elif ai_runtime.get("available") and ai_runtime.get("auto_mode"):
            effective_ai_mode = "ai_measured"
        ai_provider = _build_ai_provider(ai_runtime) if effective_ai_mode != "deterministic" else None
    normalized = normalize_extraction_payload(
        stored_payload,
        ai_provider=ai_provider,
        ai_mode=effective_ai_mode,
    )
    formatted = format_normalized_payload(normalized, _resolve_number_format(payload))
    if ai_mode != "deterministic":
        formatted["ai_runtime"] = _public_ai_runtime(ai_runtime)
        summary = formatted.setdefault("summary", {})
        ai_assist = summary.setdefault("ai_assist", {})
        ai_assist["requested_mode"] = ai_mode
        ai_assist["executed_mode"] = effective_ai_mode
        warnings = [compact_text(warning) for warning in (ai_runtime.get("warnings") or []) if compact_text(warning)]
        if warnings:
            formatted["global_warnings"] = warnings
            ai_assist["warnings"] = warnings
    return JSONResponse(formatted)


@app.get("/api/normalize/template/excel")
def download_normalization_template_excel() -> Response:
    return _excel_response(
        export_normalization_template_workbook(),
        filename="plantilla_normalizacion_manual.xlsx",
    )


@app.post("/api/normalize/manual")
async def normalize_manual_upload(
    file: UploadFile = File(...),
    number_format: str = Form(""),
) -> JSONResponse:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Debes subir un archivo Excel con la plantilla manual.")
    suffix = Path(file.filename).suffix.lower()
    if suffix not in {".xlsx", ".xlsm"}:
        raise HTTPException(status_code=400, detail="La carga manual de normalización debe ser un archivo .xlsx o .xlsm.")
    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="El archivo de carga manual está vacío.")
    try:
        manual_rows = parse_manual_normalization_workbook(file_bytes, uploaded_file_name=file.filename)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"No fue posible leer la plantilla manual: {exc}") from exc
    if not manual_rows:
        raise HTTPException(status_code=400, detail="La plantilla manual no trae filas diligenciadas.")
    normalized = build_manual_normalized_payload(manual_rows, source_name=file.filename)
    number_payload: dict[str, Any] = {}
    if number_format.strip():
        try:
            number_payload["number_format"] = json.loads(number_format)
        except json.JSONDecodeError:
            number_payload = {}
    return JSONResponse(format_normalized_payload(normalized, _resolve_number_format(number_payload)))


@app.post("/api/benchmark/current")
def build_benchmark_current(payload: dict[str, Any] = Body(...)) -> JSONResponse:
    normalized = _resolve_normalized_payload(payload)
    ai_runtime = _build_benchmark_ai_runtime(payload)
    benchmark_config = _build_benchmark_config(payload)
    benchmark_mode = str(payload.get("benchmark_mode") or "moderado")
    selected_item_uids = [
        str(item).strip()
        for item in (payload.get("selected_item_uids") or [])
        if str(item).strip()
    ]
    benchmark = build_benchmark_payload(
        normalized,
        ai_runtime=ai_runtime,
        benchmark_mode=benchmark_mode,
        config=benchmark_config,
        selected_item_uids=selected_item_uids or None,
    )
    return JSONResponse(format_benchmark_payload(benchmark, _resolve_number_format(payload)))


@app.post("/api/benchmark/export/excel")
def export_benchmark_current_excel(payload: dict[str, Any] = Body(...)) -> Response:
    export_name = _safe_filename(str(payload.get("export_name") or "benchmark_mercado"))
    normalized = _resolve_normalized_payload(payload)
    ai_runtime = _build_benchmark_ai_runtime(payload)
    benchmark_config = _build_benchmark_config(payload)
    benchmark_mode = str(payload.get("benchmark_mode") or "moderado")
    benchmark = format_benchmark_payload(
        build_benchmark_payload(
            normalized,
            ai_runtime=ai_runtime,
            benchmark_mode=benchmark_mode,
            config=benchmark_config,
        ),
        _resolve_number_format(payload),
    )
    return _excel_response(
        export_benchmark_table_to_excel(benchmark),
        filename=f"{export_name}_benchmark.xlsx",
    )


@app.post("/api/benchmark/export/json")
def export_benchmark_current_json(payload: dict[str, Any] = Body(...)) -> Response:
    export_name = _safe_filename(str(payload.get("export_name") or "benchmark_mercado"))
    normalized = _resolve_normalized_payload(payload)
    ai_runtime = _build_benchmark_ai_runtime(payload)
    benchmark_config = _build_benchmark_config(payload)
    benchmark_mode = str(payload.get("benchmark_mode") or "moderado")
    benchmark = format_benchmark_payload(
        build_benchmark_payload(
            normalized,
            ai_runtime=ai_runtime,
            benchmark_mode=benchmark_mode,
            config=benchmark_config,
        ),
        _resolve_number_format(payload),
    )
    return Response(
        content=json.dumps(benchmark, ensure_ascii=False, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{export_name}_benchmark.json"'},
    )


@app.post("/api/normalize/export/excel")
def export_normalized_current_excel(payload: dict[str, Any] = Body(...)) -> Response:
    export_name = _safe_filename(str(payload.get("export_name") or "resultado_normalizado"))
    normalized = _resolve_normalized_payload(payload)
    return _excel_response(
        export_normalized_table_to_excel(normalized),
        filename=f"{export_name}_normalizado.xlsx",
    )


@app.post("/api/normalize/export/json")
def export_normalized_current_json(payload: dict[str, Any] = Body(...)) -> Response:
    export_name = _safe_filename(str(payload.get("export_name") or "resultado_normalizado"))
    normalized = _resolve_normalized_payload(payload)
    return Response(
        content=json.dumps(normalized, ensure_ascii=False, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{export_name}_normalizado.json"'},
    )


@app.post("/api/budget-study/current")
def build_budget_study_current(payload: dict[str, Any] = Body(...)) -> JSONResponse:
    normalized = _resolve_normalized_payload(payload)
    benchmark_payload = payload.get("benchmark_payload")
    budget_payload = payload.get("budget_payload")
    study = build_budget_study_payload(
        normalized,
        benchmark_payload=benchmark_payload if isinstance(benchmark_payload, dict) and benchmark_payload.get("module") == "benchmark" else None,
        budget_payload=budget_payload if isinstance(budget_payload, dict) else None,
    )
    return JSONResponse(format_budget_study_payload(study, _resolve_number_format(payload)))


@app.post("/api/budget-study/export/excel")
def export_budget_study_current_excel(payload: dict[str, Any] = Body(...)) -> Response:
    export_name = _safe_filename(str(payload.get("export_name") or "estudio_presupuestos"))
    normalized = _resolve_normalized_payload(payload)
    benchmark_payload = payload.get("benchmark_payload")
    budget_payload = payload.get("budget_payload")
    study = format_budget_study_payload(
        build_budget_study_payload(
            normalized,
            benchmark_payload=benchmark_payload if isinstance(benchmark_payload, dict) and benchmark_payload.get("module") == "benchmark" else None,
            budget_payload=budget_payload if isinstance(budget_payload, dict) else None,
        ),
        _resolve_number_format(payload),
    )
    return _excel_response(
        export_budget_study_workbook(study),
        filename=f"{export_name}_estudio_presupuestos.xlsx",
    )


@app.post("/api/budget-study/export/json")
def export_budget_study_current_json(payload: dict[str, Any] = Body(...)) -> Response:
    export_name = _safe_filename(str(payload.get("export_name") or "estudio_presupuestos"))
    normalized = _resolve_normalized_payload(payload)
    benchmark_payload = payload.get("benchmark_payload")
    budget_payload = payload.get("budget_payload")
    study = format_budget_study_payload(
        build_budget_study_payload(
            normalized,
            benchmark_payload=benchmark_payload if isinstance(benchmark_payload, dict) and benchmark_payload.get("module") == "benchmark" else None,
            budget_payload=budget_payload if isinstance(budget_payload, dict) else None,
        ),
        _resolve_number_format(payload),
    )
    return Response(
        content=json.dumps(study, ensure_ascii=False, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{export_name}_estudio_presupuestos.json"'},
    )


def _build_ai_runtime(
    *,
    ai_available: str,
    ai_manual: str,
    ai_auto: str,
    ai_provider: str,
    ai_api_key: str,
    ai_model: str,
    ai_base_url: str,
) -> dict[str, Any]:
    saved = AI_SETTINGS_STORE.load()
    available = _boolish(ai_available, default=bool(saved.get("ai_available", False)))
    manual_mode = _boolish(ai_manual, default=bool(saved.get("ai_manual", False)))
    auto_mode = _boolish(ai_auto, default=bool(saved.get("ai_auto", False)))
    raw_requested_provider = ((ai_provider or "").strip() or str(saved.get("ai_provider", "disabled"))).strip().lower()
    saved_provider = _normalize_pipeline_ai_provider_name(saved.get("ai_provider", "disabled"), default="disabled")
    requested_provider = _normalize_pipeline_ai_provider_name(raw_requested_provider, default="disabled")
    requested_model = _resolve_pipeline_ai_model(
        requested_provider,
        ai_model,
        saved.get("ai_model"),
        saved_provider,
    )
    requested_base_url = _resolve_pipeline_ai_base_url(
        requested_provider,
        ai_base_url,
        saved.get("ai_base_url"),
        saved_provider,
    )
    provider = requested_provider if available else "disabled"
    api_key = ai_api_key.strip() or str(saved.get("ai_api_key", ""))
    model = requested_model
    base_url = requested_base_url
    config_source = "request_or_ai_settings"
    warnings: list[str] = []
    if available and raw_requested_provider and raw_requested_provider not in _PIPELINE_AI_PROVIDER_DEFAULTS:
        warnings.append(
            f"Se pidió IA para extracción/normalización con {raw_requested_provider}, pero ese proveedor no está soportado. "
            "Selecciona DeepSeek, Gemini, OpenAI, Claude o desactiva la IA."
        )
        provider = "disabled"
        api_key = ""
        config_source = "unsupported_pipeline_provider"
    if available and provider != "disabled" and saved_provider != provider and not ai_api_key.strip():
        api_key = ""
    if available and provider != "disabled" and not api_key:
        label = _PIPELINE_AI_PROVIDER_LABELS.get(provider, provider)
        warnings.append(
            f"Se pidió IA para extracción/normalización con {label}, pero ese proveedor no tiene API key configurada. "
            "La corrida se ejecuta sin apoyo IA hasta que guardes una clave válida para ese proveedor."
        )
    effective_available = available and provider != "disabled" and bool(api_key)
    if available and not effective_available and not warnings:
        warnings.append(
            "Se pidió IA para extracción/normalización, pero el proveedor efectivo no está disponible."
        )
    return {
        "available": effective_available,
        "provider": provider,
        "api_key": api_key,
        "model": model,
        "base_url": base_url,
        "manual_mode": manual_mode,
        "auto_mode": auto_mode,
        "requested_provider": requested_provider,
        "requested_model": requested_model,
        "requested_base_url": requested_base_url,
        "config_source": config_source if effective_available else ("disabled" if not available else config_source),
        "warnings": warnings,
    }


def _build_benchmark_ai_runtime(payload: dict[str, Any]) -> dict[str, Any]:
    saved = USER_SETTINGS_STORE.load().get("benchmark", {})
    benchmark_payload = _sanitize_project_benchmark_settings(dict(payload.get("benchmark") or payload.get("benchmark_settings") or {}))
    provider = str(benchmark_payload.get("provider") or saved.get("provider") or "disabled").strip().lower()
    defaults = benchmark_provider_defaults(provider)
    api_key = str(benchmark_payload.get("api_key") or payload.get("benchmark_api_key") or saved.get("api_key") or "").strip()
    model = _resolve_benchmark_model(
        provider,
        benchmark_payload.get("model") or payload.get("benchmark_model"),
        saved.get("model") or defaults.get("model"),
    )
    base_url = str(benchmark_payload.get("base_url") or payload.get("benchmark_base_url") or saved.get("base_url") or defaults.get("base_url") or "").strip()
    return {
        "available": provider != "disabled" and bool(api_key),
        "provider": provider,
        "api_key": api_key,
        "model": model,
        "base_url": base_url,
        "manual_mode": False,
        "auto_mode": True,
    }


def _build_benchmark_config(payload: dict[str, Any]) -> BenchmarkConfig:
    benchmark_payload = _sanitize_project_benchmark_settings(dict(payload.get("benchmark") or payload.get("benchmark_settings") or {}))
    alternate_countries = _listish(
        benchmark_payload.get("alternate_countries"),
        default=DEFAULT_BENCHMARK_CONFIG.alternate_countries,
    )
    return replace(
        DEFAULT_BENCHMARK_CONFIG,
        country_focus=str(benchmark_payload.get("country_focus") or DEFAULT_BENCHMARK_CONFIG.country_focus),
        alternate_countries=tuple(alternate_countries),
        allow_international_refs=_boolish(
            benchmark_payload.get("allow_international_refs"),
            default=bool(DEFAULT_BENCHMARK_CONFIG.allow_international_refs),
        ),
        import_markup_percent=_floatish(
            benchmark_payload.get("import_markup_percent"),
            default=float(DEFAULT_BENCHMARK_CONFIG.import_markup_percent),
        ),
        allow_marketplace=_boolish(
            benchmark_payload.get("allow_marketplace"),
            default=bool(DEFAULT_BENCHMARK_CONFIG.allow_marketplace),
        ),
        minimum_compatibility=str(
            benchmark_payload.get("minimum_compatibility")
            or DEFAULT_BENCHMARK_CONFIG.minimum_compatibility
        ),
        confidence_threshold=_floatish(
            benchmark_payload.get("confidence_threshold"),
            default=float(DEFAULT_BENCHMARK_CONFIG.confidence_threshold),
        ),
        ai_batch_size=max(
            1,
            min(
                20,
                _intish(
                    benchmark_payload.get("ai_batch_size"),
                    default=int(DEFAULT_BENCHMARK_CONFIG.ai_batch_size),
                ),
            ),
        ),
        target_sources_per_item=_intish(
            benchmark_payload.get("target_sources_per_item"),
            default=int(DEFAULT_BENCHMARK_CONFIG.target_sources_per_item),
        ),
    )


def _benchmark_batch_size(payload: dict[str, Any] | None = None) -> int:
    try:
        config = _build_benchmark_config(payload or {})
        return max(1, min(20, int(config.ai_batch_size or 20)))
    except Exception:
        return 20


def _is_benchmark_payload_complete(payload: dict[str, Any] | None) -> bool:
    if not isinstance(payload, dict):
        return False
    summary = payload.get("summary") or {}
    processed_rows = int(summary.get("processed_rows") or len(payload.get("rows") or []))
    total_rows = int(summary.get("rows_total") or len(payload.get("prepared_rows") or []))
    if total_rows <= 0:
        return False
    return total_rows > 0 and processed_rows >= total_rows


def _has_normalized_rows(payload: dict[str, Any] | None) -> bool:
    if not isinstance(payload, dict):
        return False
    summary = payload.get("summary") or {}
    rows_total = int(summary.get("rows_total") or len(payload.get("rows") or []) or len(payload.get("display_rows") or []))
    return rows_total > 0


def _build_benchmark_prepared_rows(normalized_payload: dict[str, Any], benchmark_mode: str = "moderado") -> list[dict[str, Any]]:
    rows = normalized_payload.get("rows") or []
    output: list[dict[str, Any]] = []
    for index, row in enumerate(rows, start=1):
        descripcion = str(row.get("nombre_descripcion") or "")
        ficha = str(row.get("descripcion_detallada_ficha_tecnica") or "")
        unidad = str(row.get("unidad_medida") or "")
        search_description = ". ".join(
            part
            for part in [
                descripcion,
                f"Ficha técnica: {ficha}" if ficha else "",
                f"Unidad: {unidad}" if unidad else "",
            ]
            if part
        )
        output.append(
            {
                "benchmark_index": index,
                "benchmark_code": f"BM{index:04d}",
                "item_uid": row.get("item_uid") or "",
                "file_name": row.get("file_name") or "",
                "numero_lote": row.get("numero_lote") or "",
                "numero_item": row.get("numero_item") or "",
                "descripcion": descripcion,
                "search_description": search_description,
                "ficha_tecnica": ficha,
                "unidad_medida": unidad,
                "cantidad": row.get("cantidad") or "",
                "precio_referencia_entidad": row.get("valor_unitario") if row.get("valor_unitario") is not None else row.get("valor_total"),
                "tipo_valor_referencia_entidad": row.get("tipo_valor_unitario") or "",
                "benchmark_mode": benchmark_mode,
                "normalization_context": {
                    key: value
                    for key, value in row.items()
                    if not isinstance(value, (dict, list, tuple, set)) and value not in (None, "")
                },
                "search_queries": [],
            }
        )
    return output


def _chunk_item_uids_for_benchmark(normalized_payload: dict[str, Any], batch_size: int) -> list[list[str]]:
    rows = [row for row in (normalized_payload.get("rows") or []) if str(row.get("item_uid") or "").strip()]
    chunks: list[list[str]] = []
    for index in range(0, len(rows), max(1, batch_size)):
        chunks.append([str(row.get("item_uid")).strip() for row in rows[index:index + max(1, batch_size)]])
    return chunks


def _pending_item_uid_chunks(normalized_payload: dict[str, Any], existing_payload: dict[str, Any] | None, batch_size: int) -> tuple[list[list[str]], int]:
    all_chunks = _chunk_item_uids_for_benchmark(normalized_payload, batch_size)
    if not isinstance(existing_payload, dict):
        return all_chunks, 0
    completed = {
        str(row.get("item_uid") or "").strip()
        for row in (existing_payload.get("rows") or [])
        if str(row.get("item_uid") or "").strip()
    }
    total_rows = len([row for row in (normalized_payload.get("rows") or []) if str(row.get("item_uid") or "").strip()])
    processed_rows = int(existing_payload.get("summary", {}).get("processed_rows") or len(completed))
    if total_rows > 0 and processed_rows >= total_rows:
        return [], len(all_chunks)
    rows = [row for row in (normalized_payload.get("rows") or []) if str(row.get("item_uid") or "").strip() and str(row.get("item_uid")).strip() not in completed]
    pending_chunks: list[list[str]] = []
    for index in range(0, len(rows), max(1, batch_size)):
        pending_chunks.append([str(row.get("item_uid")).strip() for row in rows[index:index + max(1, batch_size)]])
    completed_batches = max(0, len(all_chunks) - len(pending_chunks))
    return pending_chunks, completed_batches


def _benchmark_row_key(row: dict[str, Any] | None) -> str:
    if not isinstance(row, dict):
        return ""
    return str(row.get("item_uid") or row.get("benchmark_code") or "").strip()


def _benchmark_resolution_state(row: dict[str, Any]) -> str:
    if not isinstance(row, dict):
        return "pending"
    if isinstance(row.get("costo_unitario_mercado"), (int, float)):
        return "resolved"
    trace = row.get("trace") or {}
    if str(trace.get("ai_validation_error") or "").strip():
        return "error"
    search_status = str(trace.get("search_status") or row.get("search_status") or "").strip().lower()
    compatibility = str(row.get("compatibility_level") or "").strip().lower()
    if search_status == "not_found" or compatibility == "sin_match":
        return "no_match"
    if row.get("needs_human_review"):
        return "review"
    return "processed"


def _build_benchmark_status_rows(
    prepared_rows: list[dict[str, Any]],
    merged_rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    processed_lookup = {_benchmark_row_key(row): row for row in merged_rows if _benchmark_row_key(row)}
    status_rows: list[dict[str, Any]] = []
    for prepared in prepared_rows:
        item_key = _benchmark_row_key(prepared)
        processed = processed_lookup.get(item_key)
        if processed:
            row = {**prepared, **processed}
            row["benchmark_status"] = _benchmark_resolution_state(processed)
            status_rows.append(row)
            continue
        status_rows.append(
            {
                **prepared,
                "benchmark_status": "pending",
                "search_status": "pending",
                "compatibility_level": "",
                "source_summary": "",
                "observaciones": "",
                "vat_info": "",
                "viabilidad": "",
                "confidence": None,
                "needs_human_review": False,
                "costo_unitario_mercado": None,
                "costo_total_mercado": None,
                "sources": [],
                "trace": {"prepared_item": prepared},
            }
        )
    return status_rows


def _merge_unique_strings(values: list[str]) -> list[str]:
    output: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = str(value or "").strip()
        if not text or text in seen:
            continue
        seen.add(text)
        output.append(text)
    return output


def _merge_benchmark_payloads(
    existing_payload: dict[str, Any] | None,
    batch_payload: dict[str, Any],
    normalized_payload: dict[str, Any],
    *,
    current_batch: int,
    total_batches: int,
    number_format: dict[str, Any],
) -> dict[str, Any]:
    full_prepared_rows = _build_benchmark_prepared_rows(normalized_payload, str(batch_payload.get("benchmark_mode") or existing_payload.get("benchmark_mode") if isinstance(existing_payload, dict) else "moderado"))
    prepared_lookup = {str(row.get("item_uid") or row.get("benchmark_code") or ""): row for row in full_prepared_rows}
    merged_rows_map: dict[str, dict[str, Any]] = {}
    for row in (existing_payload or {}).get("rows") or []:
        merged_rows_map[str(row.get("item_uid") or row.get("benchmark_code") or "")] = row
    for row in batch_payload.get("rows") or []:
        merged_rows_map[str(row.get("item_uid") or row.get("benchmark_code") or "")] = row
    merged_rows = sorted(
        merged_rows_map.values(),
        key=lambda item: int(item.get("benchmark_index") or 0),
    )
    prepared_rows = []
    batch_prepared_lookup = {
        str(row.get("item_uid") or row.get("benchmark_code") or ""): row
        for row in batch_payload.get("prepared_rows") or []
    }
    for prepared in full_prepared_rows:
        key = str(prepared.get("item_uid") or prepared.get("benchmark_code") or "")
        prepared_rows.append(batch_prepared_lookup.get(key) or prepared_lookup.get(key) or prepared)
    status_rows = _build_benchmark_status_rows(prepared_rows, merged_rows)
    rows_with_cost = sum(1 for row in merged_rows if isinstance(row.get("costo_unitario_mercado"), (int, float)))
    processed_rows = len(merged_rows)
    total_rows = len(normalized_payload.get("rows") or [])
    market_total = sum(float(row.get("costo_total_mercado") or 0) for row in merged_rows)
    confidence_values = [float(row.get("confidence")) for row in merged_rows if isinstance(row.get("confidence"), (int, float))]
    average_confidence = sum(confidence_values) / len(confidence_values) if confidence_values else 0.0
    batch_runs = [*((existing_payload or {}).get("batch_runs") or []), *((batch_payload or {}).get("batch_runs") or [])]
    global_notes = _merge_unique_strings([*(((existing_payload or {}).get("summary") or {}).get("global_notes") or []), *((batch_payload.get("summary") or {}).get("global_notes") or [])])
    ai_resolved_rows = sum(1 for row in merged_rows if bool((row.get("trace") or {}).get("ai_used")))
    review_rows = sum(1 for row in merged_rows if row.get("needs_human_review"))
    no_match_rows = sum(1 for row in merged_rows if _benchmark_resolution_state(row) in {"no_match", "error"})
    matched_rows = sum(1 for row in merged_rows if str(row.get("search_status") or "").strip().lower() == "matched")
    partial_rows = sum(1 for row in merged_rows if str(row.get("search_status") or "").strip().lower() == "partial")
    inconclusive_rows = sum(1 for row in merged_rows if str(row.get("search_status") or "").strip().lower() == "inconclusive")
    not_found_rows = sum(1 for row in merged_rows if str(row.get("search_status") or "").strip().lower() == "not_found")
    ai_error_rows = sum(1 for row in merged_rows if str((row.get("trace") or {}).get("ai_validation_error") or "").strip())
    timeout_rows = sum(
        1
        for row in merged_rows
        if "timed out" in str((row.get("trace") or {}).get("ai_validation_error") or "").strip().lower()
    )
    rows_with_usable_sources = sum(1 for row in merged_rows if int(row.get("sources_usable_count") or 0) > 0)
    rows_with_discarded_sources = sum(
        1
        for row in merged_rows
        if int(row.get("sources_count") or 0) > 0 and int(row.get("sources_usable_count") or 0) == 0
    )
    rows_without_evidence = sum(
        1
        for row in merged_rows
        if int(row.get("sources_count") or 0) == 0 and not str((row.get("trace") or {}).get("ai_validation_error") or "").strip()
    )
    rescued_rows = sum(1 for row in merged_rows if bool((row.get("trace") or {}).get("source_rescue_used")))
    merged_payload = {
        "module": "benchmark",
        "version": batch_payload.get("version") or (existing_payload or {}).get("version") or "1.0",
        "source_module": "normalization",
        "benchmark_mode": batch_payload.get("benchmark_mode") or (existing_payload or {}).get("benchmark_mode") or "moderado",
        "columns": batch_payload.get("columns") or (existing_payload or {}).get("columns") or [],
        "prepared_rows": prepared_rows,
        "status_rows": status_rows,
        "batch_runs": batch_runs,
        "rows": merged_rows,
        "summary": {
            **(((existing_payload or {}).get("summary")) or {}),
            **(batch_payload.get("summary") or {}),
            "rows_total": total_rows,
            "processed_rows": processed_rows,
            "pending_rows": max(0, total_rows - processed_rows),
            "rows_with_cost": rows_with_cost,
            "review_rows": review_rows,
            "no_match_rows": no_match_rows,
            "matched_rows": matched_rows,
            "partial_rows": partial_rows,
            "inconclusive_rows": inconclusive_rows,
            "not_found_rows": not_found_rows,
            "market_total": market_total,
            "average_confidence": round(average_confidence, 4),
            "ai_batches": len(batch_runs),
            "ai_resolved_rows": ai_resolved_rows,
            "fallback_rows": processed_rows - ai_resolved_rows,
            "ai_error_rows": ai_error_rows,
            "timeout_rows": timeout_rows,
            "rows_with_usable_sources": rows_with_usable_sources,
            "rows_with_discarded_sources": rows_with_discarded_sources,
            "rows_without_evidence": rows_without_evidence,
            "rescued_rows": rescued_rows,
            "global_notes": global_notes,
            "progress": {
                "current_batch": current_batch,
                "total_batches": total_batches,
            },
        },
    }
    return format_benchmark_payload(merged_payload, number_format)


def _benchmark_runtime_snapshot(project_id: str) -> dict[str, Any]:
    state = PROJECT_RUNTIME_STORE.load(project_id)
    raw_settings = state.get("benchmark_settings")
    benchmark_settings = _sanitize_project_benchmark_settings(raw_settings or {})
    if benchmark_settings != (raw_settings or {}):
        state = _save_project_runtime_state(project_id, {"benchmark_settings": benchmark_settings})
    return {
        "batch_payload": state.get("batch_payload"),
        "normalized_payload": state.get("normalized_payload"),
        "benchmark_payload": state.get("benchmark_payload"),
        "benchmark_progress": state.get("benchmark_progress"),
        "budget_payload": state.get("budget_payload"),
        "processing": state.get("processing"),
        "benchmark_settings": benchmark_settings,
        "module_settings": state.get("module_settings"),
        "review_notes": state.get("review_notes"),
        "summary": PROJECT_RUNTIME_STORE.summarize(project_id),
        "running": _is_benchmark_job_running(project_id),
    }


def _is_benchmark_job_running(project_id: str) -> bool:
    with _BENCHMARK_JOB_LOCK:
        thread = _BENCHMARK_JOB_THREADS.get(project_id)
        if thread and thread.is_alive():
            return True
        if thread and not thread.is_alive():
            _BENCHMARK_JOB_THREADS.pop(project_id, None)
            _BENCHMARK_CANCEL_FLAGS.pop(project_id, None)
        return False


def _clear_benchmark_cancel_flag(project_id: str) -> threading.Event:
    with _BENCHMARK_JOB_LOCK:
        event = _BENCHMARK_CANCEL_FLAGS.get(project_id)
        if event is None:
            event = threading.Event()
            _BENCHMARK_CANCEL_FLAGS[project_id] = event
        event.clear()
        return event


def _request_benchmark_cancel(project_id: str) -> None:
    with _BENCHMARK_JOB_LOCK:
        event = _BENCHMARK_CANCEL_FLAGS.get(project_id)
        if event is None:
            event = threading.Event()
            _BENCHMARK_CANCEL_FLAGS[project_id] = event
        event.set()


def _benchmark_cancel_requested(project_id: str, job_token: str | None = None) -> bool:
    state = PROJECT_RUNTIME_STORE.load(project_id)
    if job_token and state.get("benchmark_job_token") != job_token:
        return True
    if bool(state.get("benchmark_cancel_requested")):
        return True
    with _BENCHMARK_JOB_LOCK:
        event = _BENCHMARK_CANCEL_FLAGS.get(project_id)
        return bool(event and event.is_set())


def _save_project_runtime_state(project_id: str, updates: dict[str, Any]) -> dict[str, Any]:
    return PROJECT_RUNTIME_STORE.update(project_id, updates)


def _run_benchmark_job(project_id: str, benchmark_settings: dict[str, Any] | None = None, job_token: str | None = None) -> None:
    try:
        state = PROJECT_RUNTIME_STORE.load(project_id)
        if _benchmark_cancel_requested(project_id, job_token):
            return
        normalized_payload = state.get("normalized_payload")
        if not _has_normalized_rows(normalized_payload):
            _save_project_runtime_state(project_id, {"benchmark_progress": None, "processing": {"status": "ready", "stage": "Normalización", "detail": "No hay filas normalizadas utilizables para benchmark.", "started_at": None}})
            return
        benchmark_payload = state.get("benchmark_payload") if isinstance(state.get("benchmark_payload"), dict) else None
        normalized_settings = _sanitize_project_benchmark_settings(benchmark_settings or state.get("benchmark_settings") or {})
        if normalized_settings != (state.get("benchmark_settings") or {}):
            state = _save_project_runtime_state(project_id, {"benchmark_settings": normalized_settings})
        settings_payload = {"benchmark_settings": normalized_settings}
        ai_runtime = _build_benchmark_ai_runtime(settings_payload)
        config = _build_benchmark_config(settings_payload)
        number_format = _resolve_number_format({})
        all_chunks = _chunk_item_uids_for_benchmark(normalized_payload, max(1, int(config.ai_batch_size or 10)))
        pending_chunks, completed_batches = _pending_item_uid_chunks(normalized_payload, benchmark_payload, max(1, int(config.ai_batch_size or 10)))
        if not pending_chunks:
            _save_project_runtime_state(project_id, {"benchmark_progress": None, "processing": {"status": "ready", "stage": "Listo", "detail": "Proyecto procesado", "started_at": None}})
            return
        started_at = datetime.now(timezone.utc).isoformat()
        for offset, selected_item_uids in enumerate(pending_chunks, start=1):
            if _benchmark_cancel_requested(project_id, job_token):
                _save_project_runtime_state(
                    project_id,
                    {
                        "benchmark_progress": None,
                        "processing": {
                            "status": "ready",
                            "stage": "Benchmark",
                            "detail": "Benchmark interrumpido por una nueva solicitud.",
                            "started_at": None,
                        }
                    },
                )
                return
            batch_number = completed_batches + offset
            _save_project_runtime_state(
                project_id,
                {
                    "benchmark_progress": {
                        "status": "processing",
                        "current_batch": batch_number,
                        "total_batches": len(all_chunks),
                        "processed_rows": int((benchmark_payload or {}).get("summary", {}).get("processed_rows") or 0),
                        "total_rows": len(normalized_payload.get("rows") or []),
                        "current_item_uids": list(selected_item_uids),
                        "detail": f"Procesando lote {batch_number} de {len(all_chunks)}.",
                    },
                    "processing": {
                        "status": "processing",
                        "stage": "Benchmark",
                        "detail": f"Procesando lote {batch_number} de {len(all_chunks)}.",
                        "started_at": started_at,
                    }
                },
            )
            batch_payload = format_benchmark_payload(
                build_benchmark_payload(
                    normalized_payload,
                    ai_runtime=ai_runtime,
                    benchmark_mode="moderado",
                    config=config,
                    selected_item_uids=selected_item_uids,
                ),
                number_format,
            )
            if _benchmark_cancel_requested(project_id, job_token):
                _save_project_runtime_state(
                    project_id,
                    {
                        "benchmark_progress": None,
                        "processing": {
                            "status": "ready",
                            "stage": "Benchmark",
                            "detail": "Benchmark interrumpido por una nueva solicitud.",
                            "started_at": None,
                        }
                    },
                )
                return
            benchmark_payload = _merge_benchmark_payloads(
                benchmark_payload,
                batch_payload,
                normalized_payload,
                current_batch=batch_number,
                total_batches=len(all_chunks),
                number_format=number_format,
            )
            budget_payload = format_budget_study_payload(
                build_budget_study_payload(
                    normalized_payload,
                    benchmark_payload=benchmark_payload,
                    budget_payload=state.get("budget_payload") if isinstance(state.get("budget_payload"), dict) else None,
                ),
                number_format,
            )
            _save_project_runtime_state(
                project_id,
                {
                    "benchmark_payload": benchmark_payload,
                    "budget_payload": budget_payload,
                    "benchmark_progress": {
                        "status": "processing" if batch_number < len(all_chunks) else "finalizing",
                        "current_batch": batch_number,
                        "total_batches": len(all_chunks),
                        "processed_rows": int((benchmark_payload.get("summary") or {}).get("processed_rows") or 0),
                        "total_rows": len(normalized_payload.get("rows") or []),
                        "current_item_uids": list(selected_item_uids) if batch_number < len(all_chunks) else [],
                        "detail": f"Procesando lote {min(batch_number + 1, len(all_chunks))} de {len(all_chunks)}." if batch_number < len(all_chunks) else "Cerrando benchmark.",
                    },
                    "processing": {
                        "status": "processing",
                        "stage": "Benchmark",
                        "detail": f"Procesando lote {min(batch_number + 1, len(all_chunks))} de {len(all_chunks)}." if batch_number < len(all_chunks) else "Cerrando benchmark.",
                        "started_at": started_at,
                    },
                },
            )
        if _benchmark_cancel_requested(project_id, job_token):
            _save_project_runtime_state(
                project_id,
                {
                    "benchmark_progress": None,
                    "processing": {
                        "status": "ready",
                        "stage": "Benchmark",
                        "detail": "Benchmark interrumpido por una nueva solicitud.",
                        "started_at": None,
                    }
                },
            )
            return
        _save_project_runtime_state(
            project_id,
            {
                "benchmark_progress": None,
                "processing": {
                    "status": "ready",
                    "stage": "Listo",
                    "detail": "Proyecto procesado",
                    "started_at": None,
                }
            },
        )
    except Exception as exc:
        _save_project_runtime_state(
            project_id,
            {
                "benchmark_progress": None,
                "processing": {
                    "status": "error",
                    "stage": "Benchmark",
                    "detail": str(exc),
                    "started_at": None,
                }
            },
        )
    finally:
        with _BENCHMARK_JOB_LOCK:
            _BENCHMARK_JOB_THREADS.pop(project_id, None)
            _BENCHMARK_CANCEL_FLAGS.pop(project_id, None)


def _ensure_benchmark_job(project_id: str, benchmark_settings: dict[str, Any] | None = None) -> dict[str, Any]:
    state = PROJECT_RUNTIME_STORE.load(project_id)
    normalized_settings = _sanitize_project_benchmark_settings(benchmark_settings or state.get("benchmark_settings") or {})
    if normalized_settings != (state.get("benchmark_settings") or {}):
        state = _save_project_runtime_state(project_id, {"benchmark_settings": normalized_settings})
    normalized_payload = state.get("normalized_payload")
    if not _has_normalized_rows(normalized_payload):
        _save_project_runtime_state(
            project_id,
            {
                "benchmark_progress": None,
                "processing": {
                    "status": "ready",
                    "stage": "Normalización",
                    "detail": "No hay filas normalizadas utilizables para benchmark.",
                    "started_at": None,
                }
            },
        )
        return _benchmark_runtime_snapshot(project_id)
    with _BENCHMARK_JOB_LOCK:
        thread = _BENCHMARK_JOB_THREADS.get(project_id)
        if thread and thread.is_alive():
            pass
        else:
            job_token = uuid4().hex
            _clear_benchmark_cancel_flag(project_id)
            started_at = datetime.now(timezone.utc).isoformat()
            benchmark_payload = state.get("benchmark_payload") if isinstance(state.get("benchmark_payload"), dict) else None
            settings_payload = {"benchmark_settings": normalized_settings}
            config = _build_benchmark_config(settings_payload)
            all_chunks = _chunk_item_uids_for_benchmark(
                normalized_payload,
                max(1, int(config.ai_batch_size or 20)),
            )
            pending_chunks, completed_batches = _pending_item_uid_chunks(
                normalized_payload,
                benchmark_payload,
                max(1, int(config.ai_batch_size or 20)),
            )
            first_chunk = list(pending_chunks[0]) if pending_chunks else []
            total_rows = int((normalized_payload or {}).get("summary", {}).get("rows_total") or len((normalized_payload or {}).get("rows") or []))
            processed_rows = int((benchmark_payload or {}).get("summary", {}).get("processed_rows") or 0)
            next_batch_number = min(completed_batches + 1, len(all_chunks)) if first_chunk and all_chunks else 0
            _save_project_runtime_state(
                project_id,
                {
                    "benchmark_job_token": job_token,
                    "benchmark_cancel_requested": False,
                    "benchmark_progress": {
                        "status": "processing",
                        "current_batch": next_batch_number,
                        "total_batches": len(all_chunks),
                        "processed_rows": processed_rows,
                        "total_rows": total_rows,
                        "current_item_uids": first_chunk,
                        "detail": (
                            f"Preparando lote {next_batch_number} de {len(all_chunks)}."
                            if first_chunk and all_chunks
                            else "Iniciando benchmark."
                        ),
                    },
                    "processing": {
                        "status": "processing",
                        "stage": "Benchmark",
                        "detail": (
                            f"Preparando lote {next_batch_number} de {len(all_chunks)}."
                            if first_chunk and all_chunks
                            else "Iniciando benchmark."
                        ),
                        "started_at": started_at,
                    },
                },
            )
            worker = threading.Thread(
                target=_run_benchmark_job,
                args=(project_id, normalized_settings, job_token),
                daemon=True,
                name=f"benchmark-{project_id}",
            )
            _BENCHMARK_JOB_THREADS[project_id] = worker
            worker.start()
    return _benchmark_runtime_snapshot(project_id)


def _boolish(value: Any, default: bool | None = None) -> bool:
    if value is None:
        return bool(default)
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if not text:
        return bool(default)
    return text in {"1", "true", "on", "yes"}


def _intish(value: Any, default: int) -> int:
    if value is None or value == "":
        return int(default)
    try:
        return int(value)
    except (TypeError, ValueError):
        return int(default)


def _floatish(value: Any, default: float) -> float:
    if value is None or value == "":
        return float(default)
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(default)


def _listish(value: Any, default: list[str] | tuple[str, ...] | None = None) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, tuple):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        return [part.strip() for part in value.split(",") if part.strip()]
    return [str(item).strip() for item in (default or []) if str(item).strip()]


def _public_ai_runtime(ai_runtime: dict[str, Any]) -> dict[str, Any]:
    return {
        "available": bool(ai_runtime.get("available")),
        "provider": ai_runtime.get("provider", "disabled"),
        "selected_provider": ai_runtime.get("provider", "disabled"),
        "model": ai_runtime.get("model", ""),
        "base_url": ai_runtime.get("base_url", ""),
        "api_key_configured": bool(ai_runtime.get("api_key")),
        "manual_mode": bool(ai_runtime.get("manual_mode")),
        "auto_mode": bool(ai_runtime.get("auto_mode")),
        "requested_provider": ai_runtime.get("requested_provider", ""),
        "requested_model": ai_runtime.get("requested_model", ""),
        "config_source": ai_runtime.get("config_source", ""),
        "warnings": list(ai_runtime.get("warnings") or []),
    }


def _build_batch_summary(results: list[dict], errors: list[dict[str, str]]) -> dict[str, object]:
    accepted = sum(
        1 for result in results if result.get("acceptance_summary", {}).get("overall_status") == "accepted"
    )
    partial = sum(
        1 for result in results if result.get("acceptance_summary", {}).get("overall_status") == "partial_review"
    )
    rejected = sum(
        1 for result in results if result.get("acceptance_summary", {}).get("overall_status") == "rejected"
    )
    entities_extracted = sum(result.get("processing_summary", {}).get("entities_extracted", 0) for result in results)
    warnings_count = sum(result.get("processing_summary", {}).get("warnings_count", 0) for result in results)
    return {
        "files_received": len(results) + len(errors),
        "files_processed": len(results),
        "files_failed": len(errors),
        "accepted_files": accepted,
        "partial_files": partial,
        "rejected_files": rejected,
        "entities_extracted": entities_extracted,
        "warnings_count": warnings_count,
    }


def _decide_pdf_escalation(result: dict[str, Any]) -> dict[str, Any]:
    summary = result.get("processing_summary", {})
    acceptance = result.get("acceptance_summary", {})
    warnings_count = int(summary.get("warnings_count", 0) or 0)
    entities = int(summary.get("entities_extracted", 0) or 0)
    partial_entities = int(summary.get("usable_partial_entities", 0) or 0)
    full_entities = int(summary.get("usable_full_entities", 0) or 0)
    status = str(acceptance.get("overall_status") or "")
    partial_ratio = (partial_entities / entities) if entities else 0.0
    full_ratio = (full_entities / entities) if entities else 0.0

    if status == "accepted" and warnings_count <= 3 and partial_ratio <= 0.08 and full_ratio >= 0.85:
        return {
            "target_policy": "deterministic_focused",
            "reasons": [
                "Deterministic focused output met the current lab quality thresholds.",
                f"Warnings={warnings_count}, partial_ratio={round(partial_ratio, 4)}, full_ratio={round(full_ratio, 4)}.",
            ],
        }
    if status in {"accepted", "partial_review"} and warnings_count <= 10 and partial_ratio <= 0.30:
        return {
            "target_policy": "ai_measured",
            "reasons": [
                "Quality is close to expected but still shows manageable ambiguity.",
                f"Warnings={warnings_count}, partial_ratio={round(partial_ratio, 4)}.",
            ],
        }
    return {
        "target_policy": "ai_aggressive",
        "reasons": [
            "Quality is considered poor for the current thresholds, so aggressive reevaluation is recommended.",
            f"Status={status or 'unknown'}, warnings={warnings_count}, partial_ratio={round(partial_ratio, 4)}.",
        ],
    }


def _excel_response(content: bytes, *, filename: str) -> Response:
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers=headers,
    )


def _safe_filename(value: str) -> str:
    return "".join(char if char.isalnum() or char in {"-", "_"} else "_" for char in value) or "resultado"


def _resolve_document_engine(suffix: str, requested: str) -> str:
    normalized = (requested or "auto").strip().lower()
    if normalized in {"excel", "pdf"}:
        return normalized
    return "pdf" if suffix == ".pdf" else "excel"


def _render_index_page() -> str:
    sample_path = BASE_DIR / "examples" / "sample_procurement.csv"
    config_preview = html.escape(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))
    sample_hint = html.escape(str(sample_path))
    return f"""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Document Extraction Lab</title>
  <style>
    :root {{
      --bg: #f4f0e8;
      --panel: #fffdf8;
      --ink: #182126;
      --muted: #6a7378;
      --line: #d8cdbf;
      --accent: #0f766e;
      --accent-soft: #d9f3ef;
      --warn: #9a3412;
      --shadow: 0 18px 45px rgba(24, 33, 38, 0.08);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: Georgia, "Times New Roman", serif;
      color: var(--ink);
      background:
        radial-gradient(circle at top left, rgba(15, 118, 110, 0.12), transparent 30%),
        linear-gradient(160deg, #f3ede2 0%, #f8f5ef 52%, #eee6d8 100%);
    }}
    .shell {{
      max-width: 2200px;
      margin: 0 auto;
      padding: 32px 20px 64px;
    }}
    .hero {{
      display: grid;
      gap: 18px;
      margin-bottom: 28px;
    }}
    .hero-top {{
      display: flex;
      justify-content: space-between;
      gap: 14px;
      align-items: flex-start;
      flex-wrap: wrap;
    }}
    .pill-nav {{
      display: inline-flex;
      border: 1px solid var(--line);
      border-radius: 999px;
      overflow: hidden;
      background: white;
    }}
    .pill-nav a {{
      padding: 10px 14px;
      text-decoration: none;
      font-weight: 700;
      color: var(--muted);
      border-right: 1px solid var(--line);
    }}
    .pill-nav a:last-child {{ border-right: 0; }}
    .pill-nav a.active {{
      background: var(--accent-soft);
      color: var(--accent);
    }}
    .eyebrow {{
      text-transform: uppercase;
      letter-spacing: 0.18em;
      font-size: 12px;
      color: var(--accent);
      font-weight: 700;
    }}
    h1 {{
      margin: 0;
      font-size: clamp(2rem, 4vw, 4rem);
      line-height: 0.95;
      max-width: 12ch;
    }}
    .lead {{
      max-width: 72ch;
      color: var(--muted);
      font-size: 1.05rem;
      line-height: 1.6;
      margin: 0;
    }}
    .layout {{
      display: grid;
      grid-template-columns: minmax(0, 1fr);
      gap: 22px;
      align-items: start;
      overflow: visible;
    }}
    .card {{
      background: color-mix(in srgb, var(--panel) 92%, white 8%);
      border: 1px solid var(--line);
      border-radius: 22px;
      box-shadow: var(--shadow);
      overflow: visible;
      min-width: 0;
    }}
    .card-inner {{
      padding: 22px;
      min-width: 0;
      overflow: visible;
    }}
    .stack {{
      display: grid;
      gap: 16px;
    }}
    label {{
      display: grid;
      gap: 8px;
      font-weight: 700;
      font-size: 0.95rem;
    }}
    input[type="file"] {{
      width: 100%;
      padding: 14px;
      background: #f8f4ec;
      border: 1px dashed #bcae99;
      border-radius: 14px;
    }}
    input[type="text"],
    input[type="password"],
    select {{
      width: 100%;
      padding: 12px 14px;
      background: #fbf8f2;
      border: 1px solid var(--line);
      border-radius: 14px;
      color: var(--ink);
      font: inherit;
    }}
    button {{
      border: 0;
      border-radius: 999px;
      padding: 14px 18px;
      background: var(--accent);
      color: white;
      font-weight: 700;
      cursor: pointer;
    }}
    button:disabled {{
      opacity: 0.65;
      cursor: progress;
    }}
    .secondary {{
      background: #ece4d6;
      color: var(--ink);
    }}
    .note {{
      padding: 14px 16px;
      border-radius: 14px;
      background: var(--accent-soft);
      color: #0f4a45;
      font-size: 0.95rem;
      line-height: 1.5;
    }}
    .status {{
      min-height: 24px;
      font-size: 0.95rem;
      color: var(--muted);
    }}
    .status.error {{ color: var(--warn); }}
    .summary {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
      gap: 12px;
      margin-bottom: 18px;
    }}
    .metric {{
      padding: 16px;
      background: #fbf8f2;
      border: 1px solid var(--line);
      border-radius: 16px;
    }}
    .metric-label {{
      display: block;
      font-size: 0.82rem;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--muted);
      margin-bottom: 8px;
    }}
    .metric-value {{
      font-size: 1.55rem;
      font-weight: 700;
    }}
    .section-title {{
      margin: 0 0 12px;
      font-size: 1rem;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--muted);
    }}
    .pill {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      border-radius: 999px;
      padding: 6px 10px;
      background: #f4ede2;
      border: 1px solid var(--line);
      margin: 4px 6px 0 0;
      font-size: 0.88rem;
    }}
    .table-shell {{
      display: block;
      overflow: auto;
      border: 1px solid var(--line);
      border-radius: 18px;
      background: #fcfaf6;
      max-width: 100%;
      width: 100%;
      padding-bottom: 4px;
      scrollbar-width: auto;
      scrollbar-color: #a89272 #efe6d7;
    }}
    .table-shell::-webkit-scrollbar {{
      height: 16px;
      width: 16px;
    }}
    .table-shell::-webkit-scrollbar-track {{
      background: #efe6d7;
      border-radius: 999px;
    }}
    .table-shell::-webkit-scrollbar-thumb {{
      background: linear-gradient(90deg, #c9b18b, #9e855f);
      border-radius: 999px;
      border: 3px solid #efe6d7;
    }}
    table {{
      width: max-content;
      max-width: none;
      border-collapse: collapse;
      min-width: max-content;
    }}
    th, td {{
      padding: 12px 14px;
      text-align: left;
      vertical-align: top;
      border-bottom: 1px solid var(--line);
      font-size: 0.92rem;
      min-width: 110px;
    }}
    td {{
      word-break: break-word;
    }}
    th {{
      position: sticky;
      top: 0;
      background: #efe6d7;
      color: var(--ink);
      font-size: 0.8rem;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      z-index: 1;
      min-width: 120px;
    }}
    th.resizable {{
      position: sticky;
    }}
    .col-resize-handle {{
      position: absolute;
      top: 0;
      right: -4px;
      width: 10px;
      height: 100%;
      cursor: col-resize;
      user-select: none;
      touch-action: none;
      z-index: 5;
    }}
    .col-resize-handle::after {{
      content: "";
      position: absolute;
      top: 16%;
      bottom: 16%;
      left: 4px;
      width: 2px;
      border-radius: 999px;
      background: rgba(120, 94, 52, 0.38);
      opacity: 0;
      transition: opacity 0.15s ease;
    }}
      th.resizable:hover .col-resize-handle::after,
      th.resizable.resizing .col-resize-handle::after {{
        opacity: 1;
      }}
      .table-shell.compact-ready table {{
        min-width: max-content;
      }}
      .table-shell.compact-ready th,
      .table-shell.compact-ready td {{
        padding: 9px 11px;
        font-size: 0.87rem;
      }}
      .table-shell.compact-ready td {{
        line-height: 1.4;
      }}
      .lab-table-toolbar {{
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 12px;
        flex-wrap: wrap;
        margin: 0 0 10px;
        padding: 12px 14px;
        border: 1px solid var(--line);
        border-radius: 16px;
        background: linear-gradient(180deg, #fbfaf6 0%, #fff 100%);
      }}
      .lab-table-toolbar-copy {{
        color: var(--muted);
        font-size: 0.86rem;
        line-height: 1.45;
        max-width: 72ch;
      }}
      .lab-expandable {{
        display: grid;
        gap: 6px;
        min-width: 0;
      }}
      .lab-expandable-content {{
        min-width: 0;
        overflow: hidden;
        max-height: 2.9em;
        white-space: normal;
        word-break: break-word;
      }}
      .lab-expandable-content.expanded {{
        max-height: none;
      }}
      .lab-expandable-content.pills {{
        max-height: 3.3em;
      }}
      .lab-expandable-toggle {{
        padding: 0;
        border: 0;
        background: none;
        color: var(--primary);
        font-size: 0.76rem;
        font-weight: 700;
        cursor: pointer;
        justify-self: start;
      }}
    tbody tr:nth-child(even) {{
      background: rgba(216, 205, 191, 0.14);
    }}
    .mono {{
      font-family: "Courier New", Courier, monospace;
      font-size: 0.88rem;
      min-width: 92px;
    }}
    .badge {{
      display: inline-flex;
      align-items: center;
      border-radius: 999px;
      padding: 4px 10px;
      font-size: 0.8rem;
      font-weight: 700;
      border: 1px solid transparent;
      white-space: nowrap;
    }}
    .badge.full {{
      background: #d8f3ea;
      color: #0d5c4f;
      border-color: #98d7c6;
    }}
    .badge.partial {{
      background: #fff1d6;
      color: #925f00;
      border-color: #ecc873;
    }}
    .badge.rejected {{
      background: #fde3da;
      color: #9a3412;
      border-color: #efb4a0;
    }}
    .list-plain {{
      margin: 0;
      padding-left: 18px;
      color: var(--muted);
      min-width: 180px;
    }}
    .table-hint {{
      margin-top: 8px;
      font-size: 0.86rem;
      color: var(--muted);
    }}
    .sticky-col {{
      position: sticky;
      left: 0;
      z-index: 2;
      background: #fcfaf6;
    }}
    .sticky-col-2 {{
      position: sticky;
      left: 76px;
      z-index: 2;
      background: #fcfaf6;
    }}
    .sticky-col-3 {{
      position: sticky;
      left: 208px;
      z-index: 2;
      background: #fcfaf6;
    }}
    thead .sticky-col,
    thead .sticky-col-2,
    thead .sticky-col-3 {{
      background: #efe6d7;
      z-index: 3;
    }}
    .col-index {{
      min-width: 76px;
      width: 76px;
    }}
    .col-sheet {{
      min-width: 132px;
      width: 132px;
    }}
    .col-row {{
      min-width: 90px;
      width: 90px;
    }}
    .col-status {{
      min-width: 128px;
      width: 128px;
    }}
    .col-narrow {{
      min-width: 96px;
      width: 96px;
    }}
    .col-medium {{
      min-width: 150px;
      width: 150px;
    }}
    .col-wide {{
      min-width: 240px;
      width: 240px;
    }}
    .col-xl {{
      min-width: 340px;
      width: 340px;
    }}
    .cell-clamp {{
      display: -webkit-box;
      -webkit-line-clamp: 4;
      -webkit-box-orient: vertical;
      overflow: hidden;
      line-height: 1.35;
    }}
    .cell-clamp.tight {{
      -webkit-line-clamp: 2;
    }}
    details {{
      border: 1px solid var(--line);
      border-radius: 16px;
      background: #fbf8f2;
      padding: 0;
      overflow: hidden;
    }}
    summary {{
      cursor: pointer;
      list-style: none;
      padding: 14px 16px;
      font-weight: 700;
      background: #efe6d7;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
    }}
    summary::-webkit-details-marker {{
      display: none;
    }}
    summary::after {{
      content: "+";
      width: 28px;
      height: 28px;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      border-radius: 999px;
      background: #fffaf0;
      border: 1px solid #d6c7ae;
      color: var(--ink);
      font-size: 1rem;
      font-weight: 800;
      flex-shrink: 0;
    }}
    details[open] > summary::after {{
      content: "−";
    }}
    .details-body {{
      padding: 16px;
      display: grid;
      gap: 16px;
    }}
    .stage-stack {{
      display: grid;
      gap: 14px;
    }}
    .module-stage {{
      border: 1px solid var(--line);
      border-radius: 18px;
      background: #fffdf9;
      overflow: hidden;
    }}
    .module-stage > summary {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      padding: 14px 16px;
      background: linear-gradient(180deg, #f5eee1 0%, #fffdf9 100%);
      font-weight: 700;
    }}
    .stage-hint {{
      color: var(--muted);
      font-size: 0.84rem;
      font-weight: 600;
      text-align: right;
    }}
    .module-chip-row {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin: 2px 0 2px;
    }}
    .module-chip {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 8px 12px;
      border-radius: 999px;
      border: 1px solid var(--line);
      background: #fbf8f2;
      font-size: 0.86rem;
      color: var(--ink);
      font-weight: 700;
    }}
    .module-chip span {{
      color: var(--muted);
      font-weight: 600;
    }}
    .module-intro {{
      padding: 14px 16px;
      border-radius: 16px;
      border: 1px solid #e6dece;
      background: #fcfaf5;
      color: var(--muted);
      line-height: 1.5;
    }}
    .workspace-tabs {{
      display: flex;
      gap: 0;
      flex-wrap: wrap;
      margin-bottom: 18px;
      border-bottom: 1px solid var(--line);
      padding-bottom: 0;
    }}
    .workspace-tab {{
      border: 1px solid var(--line);
      border-bottom: none;
      border-radius: 18px 18px 0 0;
      padding: 12px 18px;
      background: #f4ecdf;
      color: var(--muted);
      font-weight: 700;
      cursor: pointer;
      margin-right: 6px;
      margin-bottom: -1px;
    }}
    .workspace-tab.active {{
      background: var(--panel);
      color: var(--ink);
      border-color: #d7c5a8;
      position: relative;
      z-index: 2;
    }}
    .workspace-pane {{
      display: none;
      min-width: 0;
    }}
    .workspace-pane.active {{
      display: block;
    }}
    .lab-tabs {{
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      margin-bottom: 18px;
    }}
    .lab-tab {{
      border: 1px solid var(--line);
      border-radius: 999px;
      padding: 10px 14px;
      background: #fbf8f2;
      color: var(--muted);
      font-weight: 700;
      cursor: pointer;
    }}
    .lab-tab.active {{
      background: #efe6d7;
      color: var(--ink);
      border-color: #d7c5a8;
    }}
    .lab-pane {{
      display: none;
    }}
    .lab-pane.active {{
      display: block;
    }}
    .workspace-panel {{
      border: 1px solid var(--line);
      border-radius: 0 20px 20px 20px;
      background: #fffdf9;
      padding: 20px;
      min-width: 0;
    }}
    .process-workbench {{
      display: grid;
      gap: 18px;
      margin-bottom: 18px;
    }}
    .process-card {{
      border: 1px solid var(--line);
      border-radius: 18px;
      background: #fcfaf5;
      padding: 18px;
    }}
    .process-card h2 {{
      margin-top: 0;
    }}
    .config-actions {{
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
    }}
    .tab-intro {{
      margin-bottom: 16px;
      color: var(--muted);
      line-height: 1.5;
    }}
    .two-col {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 16px;
    }}
    pre {{
      margin: 0;
      white-space: pre-wrap;
      word-break: break-word;
      background: #151a1e;
      color: #eaf6ff;
      border-radius: 18px;
      padding: 18px;
      overflow: auto;
      max-height: 520px;
      font-size: 0.9rem;
    }}
    .empty {{
      color: var(--muted);
      font-style: italic;
      padding: 18px;
      border: 1px dashed var(--line);
      border-radius: 16px;
      background: #fcfaf6;
    }}
    @media (max-width: 940px) {{
      .layout {{ grid-template-columns: 1fr; }}
      h1 {{ max-width: none; }}
      table {{ min-width: 980px; }}
      .two-col {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body>
  <div class="shell">
    <section class="hero">
      <div class="hero-top">
        <div class="eyebrow">Document Extraction Lab</div>
        <div class="pill-nav">
          <a href="/">Usuario</a>
          <a href="/admin" class="active">Admin / Laboratorio</a>
        </div>
      </div>
      <h1>Pruebas reales de los motores Excel y PDF</h1>
      <p class="lead">
        Esta interfaz usa el mismo core portable del pipeline. Sirve para subir uno o varios archivos,
        ejecutar extraccion por lote y revisar resumen general, detalle por archivo, regiones clasificadas,
        secciones detectadas y entidades extraidas con sus encabezados originales.
      </p>
    </section>

    <details class="card" id="lab-config-card">
      <summary>
        <span>Configuraciones del laboratorio</span>
        <span class="stage-hint">cerrado por defecto · IA lista para pruebas</span>
      </summary>
      <div class="card-inner stack">
        <div class="stack">
          <div class="two-col">
            <label>
              Separador decimal
              <select id="number-decimal-separator">
                <option value=",">Coma (,)</option>
                <option value=".">Punto (.)</option>
              </select>
            </label>
            <label>
              Separador de miles
              <select id="number-thousand-separator">
                <option value="">Sin separador</option>
                <option value=".">Punto (.)</option>
                <option value=",">Coma (,)</option>
              </select>
            </label>
          </div>
          <label>
            Texto para vacíos
            <input id="number-null-label" type="text" value="null" />
          </label>
          <label style="display:flex;align-items:center;gap:10px;">
            <input id="number-hide-decimals" type="checkbox" checked />
            <span>Ocultar decimales por defecto</span>
          </label>
          <div class="note">
            <strong>IA lista para pruebas</strong><br />
            Queda habilitada por defecto con asistencia manual y automática, para acelerar nuestras evaluaciones. La prioridad sigue siendo la lógica determinística.
          </div>
          <div class="two-col">
            <label>
              <span><input id="ai-enabled" type="checkbox" checked /> Habilitar conexión IA</span>
            </label>
            <label>
              <span><input id="ai-manual" type="checkbox" checked /> Permitir asistencia manual de IA</span>
            </label>
            <label>
              <span><input id="ai-auto" type="checkbox" checked /> Permitir IA automática por warnings relevantes</span>
            </label>
            <label>
              Proveedor
              <select id="ai-provider">
                <option value="deepseek">DeepSeek</option>
                <option value="gemini">Gemini</option>
                <option value="openai">OpenAI</option>
                <option value="claude">Claude</option>
                <option value="disabled">Sin IA</option>
              </select>
            </label>
          </div>
          <div class="two-col">
            <label>
              API Key
              <input id="ai-api-key" type="password" placeholder="sk-..." autocomplete="off" />
            </label>
            <label>
              Modelo
              <input id="ai-model" type="text" value="deepseek-chat" />
            </label>
          </div>
          <label>
            Base URL
            <input id="ai-base-url" type="text" value="https://api.deepseek.com" />
          </label>
          <div class="config-actions">
            <button id="ai-test-btn" class="secondary" type="button">Probar conexión IA</button>
            <button id="save-config-btn" class="secondary" type="button">Guardar configuración actual</button>
            <button id="config-btn" class="secondary" type="button">Ver configuración activa</button>
          </div>
        </div>
        <div class="note">
          Formatos soportados hoy: <strong>.xlsx</strong>, <strong>.csv</strong> y <strong>.xls</strong> si luego instalamos el adapter opcional.
        </div>
        <div class="note">
          Archivo de ejemplo disponible en:
          <br />
          <code>{sample_hint}</code>
        </div>
      </div>
    </details>

    <section class="layout">
	      <main class="card">
	        <div class="card-inner stack">
	          <section>
              <div class="workspace-tabs">
                <button id="workspace-tab-processing" class="workspace-tab active" type="button">Proceso</button>
                <button id="workspace-tab-saved" class="workspace-tab" type="button">Guardados</button>
                <button id="workspace-tab-log" class="workspace-tab" type="button">Bitácora IA</button>
                <button id="workspace-tab-raw" class="workspace-tab" type="button">RAW JSON</button>
                <button id="workspace-tab-config" class="workspace-tab" type="button">Config activa</button>
              </div>

              <div id="workspace-pane-processing" class="workspace-pane active">
                <div class="workspace-panel">
                  <div class="tab-intro">Aquí revisas el flujo principal del lote actual. Dentro del proceso puedes alternar entre extracción, normalización y estudio de presupuestos sin perder el detalle desplegable por archivo.</div>
                  <div class="process-workbench">
                    <form id="upload-form" class="process-card stack">
                      <h2 class="section-title">Controles del proceso</h2>
                      <div class="two-col">
                        <label>
                          Motor documental
                          <select id="document-engine">
                            <option value="auto">Auto por extension</option>
                            <option value="excel">Forzar Excel</option>
                            <option value="pdf">Forzar PDF nativo</option>
                          </select>
                        </label>
                        <label>
                          Politica laboratorio PDF
                          <select id="pdf-lab-policy">
                            <option value="auto_quality">Auto por calidad</option>
                            <option value="deterministic_focused">Deterministica enfocada</option>
                            <option value="deterministic_baseline">Deterministica baseline</option>
                            <option value="ai_measured">IA medida (ready)</option>
                            <option value="ai_aggressive">IA intensiva (ready)</option>
                          </select>
                        </label>
                      </div>
                      <label>
                        Archivo Excel, CSV o PDF nativo
                        <input id="file-input" name="file" type="file" accept=".xlsx,.xls,.csv,.xlsm,.xltx,.xltm,.pdf" multiple required />
                      </label>
                      <label>
                        Nombre temporal de la corrida
                        <input id="run-name" type="text" placeholder="Ej. pruebas toner abril" />
                      </label>
                      <div class="button-row">
                        <button id="submit-btn" type="submit">Procesar lote</button>
                        <button id="save-btn" class="secondary" type="button">Guardar resultado temporal</button>
                        <button id="export-btn" class="secondary" type="button">Exportar resultado a Excel</button>
                        <button id="saved-btn" class="secondary" type="button">Recargar guardados</button>
                      </div>
                    </form>
                    <div id="status" class="status">Esperando archivo para prueba.</div>
                  </div>
                  <div class="lab-tabs">
                    <button id="lab-tab-extraction" class="lab-tab active" type="button">Extracción</button>
                    <button id="lab-tab-normalization" class="lab-tab" type="button">Normalización</button>
                    <button id="lab-tab-budget-study" class="lab-tab" type="button">Estudio de presupuestos</button>
                  </div>
                  <div id="lab-pane-extraction" class="lab-pane active">
                    <div id="summary-root" class="empty">Todavía no hay resultados. Sube un archivo para ver el pipeline en acción.</div>
                  </div>
                  <div id="lab-pane-normalization" class="lab-pane">
                    <section>
                      <h2 class="section-title">Tabla normalizada</h2>
                      <div class="note">Vista ordenada del resultado extraído. Conserva el dato canónico internamente y aquí aplica el formato numérico configurado para mostrar/exportar.</div>
                      <div id="normalization-root" class="empty">Todavía no hay una normalización para mostrar.</div>
                    </section>
                  </div>
                  <div id="lab-pane-budget-study" class="lab-pane">
                    <section>
                      <h2 class="section-title">Estudio de presupuestos</h2>
                      <div id="budget-study-root" class="empty">Todavía no hay un estudio de presupuestos para mostrar.</div>
                    </section>
                  </div>
                </div>
              </div>

              <div id="workspace-pane-saved" class="workspace-pane">
                <div class="workspace-panel">
                  <div class="tab-intro">Corridas guardadas temporalmente para volver a comparar resultados sin reprocesar archivos.</div>
                  <h2 class="section-title">Resultados guardados temporalmente</h2>
                  <div id="saved-results-root" class="empty">Todavía no hay corridas guardadas.</div>
                </div>
              </div>

              <div id="workspace-pane-log" class="workspace-pane">
                <div class="workspace-panel">
                  <div class="tab-intro">Aquí quedan registrados los casos donde la IA sí intervino, tanto en Excel como en PDF, para convertirlos luego en mejoras determinísticas.</div>
                  <h2 class="section-title">Bitácora IA del laboratorio</h2>
                  <div id="lab-precedents-root" class="empty">Todavía no hay precedentes registrados.</div>
                </div>
              </div>

              <div id="workspace-pane-raw" class="workspace-pane">
                <div class="workspace-panel">
                  <div class="tab-intro">Salida cruda completa del lote actual para depuración técnica y comparación exacta con el contrato del sistema.</div>
                  <h2 class="section-title">Resultado RAW</h2>
                  <pre id="raw-output">{{}}</pre>
                </div>
              </div>

              <div id="workspace-pane-config" class="workspace-pane">
                <div class="workspace-panel">
                  <div class="tab-intro">Snapshot de configuración efectiva con la que se ejecutó el laboratorio.</div>
                  <h2 class="section-title">Configuración activa</h2>
                  <pre id="config-output">{config_preview}</pre>
                </div>
              </div>
	          </section>
        </div>
      </main>
    </section>
  </div>

  <script>
    const form = document.getElementById("upload-form");
    const fileInput = document.getElementById("file-input");
    const documentEngineInput = document.getElementById("document-engine");
    const pdfLabPolicyInput = document.getElementById("pdf-lab-policy");
    const runNameInput = document.getElementById("run-name");
    const aiEnabledInput = document.getElementById("ai-enabled");
    const aiManualInput = document.getElementById("ai-manual");
    const aiAutoInput = document.getElementById("ai-auto");
    const aiProviderInput = document.getElementById("ai-provider");
    const aiApiKeyInput = document.getElementById("ai-api-key");
    const aiModelInput = document.getElementById("ai-model");
    const aiBaseUrlInput = document.getElementById("ai-base-url");
    const numberDecimalSeparatorInput = document.getElementById("number-decimal-separator");
    const numberThousandSeparatorInput = document.getElementById("number-thousand-separator");
    const numberNullLabelInput = document.getElementById("number-null-label");
    const numberHideDecimalsInput = document.getElementById("number-hide-decimals");
    const submitBtn = document.getElementById("submit-btn");
    const aiTestBtn = document.getElementById("ai-test-btn");
    const saveBtn = document.getElementById("save-btn");
    const exportBtn = document.getElementById("export-btn");
    const saveConfigBtn = document.getElementById("save-config-btn");
    const savedBtn = document.getElementById("saved-btn");
    const configBtn = document.getElementById("config-btn");
    const workspaceTabProcessingBtn = document.getElementById("workspace-tab-processing");
    const workspaceTabSavedBtn = document.getElementById("workspace-tab-saved");
    const workspaceTabLogBtn = document.getElementById("workspace-tab-log");
    const workspaceTabRawBtn = document.getElementById("workspace-tab-raw");
    const workspaceTabConfigBtn = document.getElementById("workspace-tab-config");
    const workspacePaneProcessing = document.getElementById("workspace-pane-processing");
    const workspacePaneSaved = document.getElementById("workspace-pane-saved");
    const workspacePaneLog = document.getElementById("workspace-pane-log");
    const workspacePaneRaw = document.getElementById("workspace-pane-raw");
    const workspacePaneConfig = document.getElementById("workspace-pane-config");
    const labTabExtractionBtn = document.getElementById("lab-tab-extraction");
    const labTabNormalizationBtn = document.getElementById("lab-tab-normalization");
    const labTabBudgetStudyBtn = document.getElementById("lab-tab-budget-study");
    const labPaneExtraction = document.getElementById("lab-pane-extraction");
    const labPaneNormalization = document.getElementById("lab-pane-normalization");
    const labPaneBudgetStudy = document.getElementById("lab-pane-budget-study");
    const statusEl = document.getElementById("status");
	    const rawEl = document.getElementById("raw-output");
	    const configEl = document.getElementById("config-output");
	    const summaryRoot = document.getElementById("summary-root");
	    const normalizationRoot = document.getElementById("normalization-root");
	    const budgetStudyRoot = document.getElementById("budget-study-root");
	    const savedResultsRoot = document.getElementById("saved-results-root");
	    const labPrecedentsRoot = document.getElementById("lab-precedents-root");
    let lastBatchPayload = null;
    let lastNormalizationPayload = null;
    let lastBudgetStudyPayload = null;

    const pipelineAiProviderDefaults = {{
      deepseek: {{
        model: "deepseek-chat",
        base_url: "https://api.deepseek.com",
      }},
      gemini: {{
        model: "gemini-3-flash-preview",
        base_url: "https://generativelanguage.googleapis.com",
      }},
      openai: {{
        model: "gpt-4o-mini",
        base_url: "https://api.openai.com/v1",
      }},
      claude: {{
        model: "claude-sonnet-4-20250514",
        base_url: "https://api.anthropic.com/v1",
      }},
      disabled: {{
        model: "",
        base_url: "",
      }},
    }};

    function applyPipelineAiProviderDefaults(provider, options = {{}}) {{
      const defaults = pipelineAiProviderDefaults[provider] || pipelineAiProviderDefaults.deepseek;
      if (!options.keepModelIfFilled || !aiModelInput.value.trim()) {{
        aiModelInput.value = options.preferredModel || defaults.model;
      }}
      if (!options.keepBaseUrlIfFilled || !aiBaseUrlInput.value.trim()) {{
        aiBaseUrlInput.value = options.preferredBaseUrl || defaults.base_url;
      }}
      if (provider === "disabled") {{
        aiModelInput.value = "";
        aiBaseUrlInput.value = "";
      }}
    }}

    function currentAiPayload() {{
      return {{
        ai_available: aiEnabledInput.checked ? "true" : "false",
        ai_manual: aiManualInput.checked ? "true" : "false",
        ai_auto: aiAutoInput.checked ? "true" : "false",
        ai_provider: aiProviderInput.value,
        ai_api_key: aiApiKeyInput.value,
        ai_model: aiModelInput.value,
        ai_base_url: aiBaseUrlInput.value,
      }};
    }}

    function currentNumberFormatPayload() {{
      return {{
        decimal_separator: numberDecimalSeparatorInput.value,
        thousand_separator: numberThousandSeparatorInput.value,
        null_label: numberNullLabelInput.value || "null",
        hide_decimals: numberHideDecimalsInput.checked,
      }};
    }}

    function applyAiSettings(settings) {{
      aiEnabledInput.checked = Boolean(settings.ai_available);
      aiManualInput.checked = Boolean(settings.ai_manual);
      aiAutoInput.checked = Boolean(settings.ai_auto);
      const provider = settings.ai_provider || "deepseek";
      aiProviderInput.value = provider;
      applyPipelineAiProviderDefaults(provider, {{
        keepModelIfFilled: false,
        keepBaseUrlIfFilled: false,
        preferredModel: settings.ai_model || "",
        preferredBaseUrl: settings.ai_base_url || "",
      }});
      aiApiKeyInput.value = settings.ai_api_key || "";
    }}

    function updateStickyOffsets(table) {{
      const firstSticky = table.querySelector("thead .sticky-col");
      const secondSticky = table.querySelector("thead .sticky-col-2");
      const firstWidth = firstSticky ? firstSticky.getBoundingClientRect().width : 0;
      const secondWidth = secondSticky ? secondSticky.getBoundingClientRect().width : 0;
      table.querySelectorAll(".sticky-col").forEach((cell) => {{
        cell.style.left = "0px";
      }});
      table.querySelectorAll(".sticky-col-2").forEach((cell) => {{
        cell.style.left = `${{firstWidth}}px`;
      }});
      table.querySelectorAll(".sticky-col-3").forEach((cell) => {{
        cell.style.left = `${{firstWidth + secondWidth}}px`;
      }});
    }}

    function setTableColumnWidth(table, columnIndex, width) {{
      const rows = table.querySelectorAll("tr");
      rows.forEach((row) => {{
        const cell = row.children[columnIndex];
        if (!cell) {{
          return;
        }}
        cell.style.width = `${{width}}px`;
        cell.style.minWidth = `${{width}}px`;
      }});
      updateStickyOffsets(table);
    }}

    function enableResizableTables(root = document) {{
      root.querySelectorAll(".table-shell table").forEach((table) => {{
        if (table.dataset.resizableReady === "true") {{
          updateStickyOffsets(table);
          return;
        }}
        table.dataset.resizableReady = "true";
        const headers = table.querySelectorAll("thead th");
        headers.forEach((header, columnIndex) => {{
          header.classList.add("resizable");
          if (header.querySelector(".col-resize-handle")) {{
            return;
          }}
          const handle = document.createElement("span");
          handle.className = "col-resize-handle";
          let startX = 0;
          let startWidth = 0;
          const onMouseMove = (event) => {{
            const delta = event.clientX - startX;
            const nextWidth = Math.max(80, Math.round(startWidth + delta));
            setTableColumnWidth(table, columnIndex, nextWidth);
          }};
          const onMouseUp = () => {{
            document.removeEventListener("mousemove", onMouseMove);
            document.removeEventListener("mouseup", onMouseUp);
            header.classList.remove("resizing");
          }};
          handle.addEventListener("mousedown", (event) => {{
            event.preventDefault();
            event.stopPropagation();
            startX = event.clientX;
            startWidth = header.getBoundingClientRect().width;
            header.classList.add("resizing");
            document.addEventListener("mousemove", onMouseMove);
            document.addEventListener("mouseup", onMouseUp);
          }});
          header.appendChild(handle);
        }});
        updateStickyOffsets(table);
      }});
    }}

    function shouldCompactLabCell(cell) {{
      if (!cell || cell.dataset.compactSkip === "true") {{
        return false;
      }}
      if (cell.querySelector("button, input, select, textarea, form, table, details, summary")) {{
        return false;
      }}
      const text = (cell.innerText || "").trim();
      const hasPills = cell.querySelectorAll(".pill, .badge").length > 0;
      return text.length > 72 || hasPills || Boolean(cell.querySelector(".cell-clamp, pre"));
    }}

    function setCompactTableExpanded(tableShell, expanded) {{
      tableShell.querySelectorAll("[data-compact-content]").forEach((content) => {{
        content.classList.toggle("expanded", expanded);
      }});
      tableShell.querySelectorAll("[data-compact-toggle]").forEach((button) => {{
        button.textContent = expanded ? "− ver menos" : "+ ver más";
      }});
      const expandBtn = tableShell.parentElement?.querySelector("[data-expand-table]");
      const collapseBtn = tableShell.parentElement?.querySelector("[data-collapse-table]");
      if (expandBtn) {{
        expandBtn.disabled = expanded;
      }}
      if (collapseBtn) {{
        collapseBtn.disabled = !expanded;
      }}
      tableShell.dataset.compactExpanded = expanded ? "true" : "false";
    }}

    function ensureCompactToolbar(tableShell) {{
      if (!tableShell || tableShell.dataset.compactToolbarReady === "true") {{
        return;
      }}
      const host = tableShell.parentElement;
      if (!host) {{
        return;
      }}
      const toolbar = document.createElement("div");
      toolbar.className = "lab-table-toolbar";
      toolbar.innerHTML = `
        <div class="lab-table-toolbar-copy">Tabla compacta por defecto para que el laboratorio se vea más limpio. Puedes expandir una celda puntual o toda esta tabla si necesitas revisar el detalle completo.</div>
        <div class="button-row">
          <button class="secondary" type="button" data-expand-table>Desplegar tabla</button>
          <button class="secondary" type="button" data-collapse-table>Compactar tabla</button>
        </div>
      `;
      host.insertBefore(toolbar, tableShell);
      toolbar.querySelector("[data-expand-table]")?.addEventListener("click", () => setCompactTableExpanded(tableShell, true));
      toolbar.querySelector("[data-collapse-table]")?.addEventListener("click", () => setCompactTableExpanded(tableShell, false));
      tableShell.dataset.compactToolbarReady = "true";
    }}

    function enhanceCompactLabTables(root = document) {{
      root.querySelectorAll(".table-shell").forEach((tableShell) => {{
        tableShell.classList.add("compact-ready");
        const table = tableShell.querySelector("table");
        if (!table) {{
          return;
        }}
        let compactedCells = 0;
        table.querySelectorAll("tbody td").forEach((cell) => {{
          if (cell.dataset.compactReady === "true") {{
            return;
          }}
          cell.dataset.compactReady = "true";
          if (!shouldCompactLabCell(cell)) {{
            return;
          }}
          const wrapper = document.createElement("div");
          wrapper.className = "lab-expandable";
          const content = document.createElement("div");
          content.className = "lab-expandable-content";
          if (cell.querySelectorAll(".pill, .badge").length > 0) {{
            content.classList.add("pills");
          }}
          content.setAttribute("data-compact-content", "");
          content.innerHTML = cell.innerHTML;
          wrapper.appendChild(content);
          const toggle = document.createElement("button");
          toggle.type = "button";
          toggle.className = "lab-expandable-toggle";
          toggle.textContent = "+ ver más";
          toggle.setAttribute("data-compact-toggle", "");
          toggle.addEventListener("click", () => {{
            const expanded = !content.classList.contains("expanded");
            content.classList.toggle("expanded", expanded);
            toggle.textContent = expanded ? "− ver menos" : "+ ver más";
          }});
          wrapper.appendChild(toggle);
          cell.innerHTML = "";
          cell.appendChild(wrapper);
          compactedCells += 1;
        }});
        if (compactedCells > 0 || tableShell.querySelector("[data-compact-content]")) {{
          ensureCompactToolbar(tableShell);
          setCompactTableExpanded(tableShell, false);
        }}
      }});
    }}

    function prepareLabTables(root = document) {{
      enhanceCompactLabTables(root);
      enableResizableTables(root);
    }}

    function switchLabTab(tabName) {{
      const extractionActive = tabName === "extraction";
      const normalizationActive = tabName === "normalization";
      const budgetActive = tabName === "budget-study";
      labTabExtractionBtn.classList.toggle("active", extractionActive);
      labTabNormalizationBtn.classList.toggle("active", normalizationActive);
      labTabBudgetStudyBtn.classList.toggle("active", budgetActive);
      labPaneExtraction.classList.toggle("active", extractionActive);
      labPaneNormalization.classList.toggle("active", normalizationActive);
      labPaneBudgetStudy.classList.toggle("active", budgetActive);
    }}

    function switchWorkspaceTab(tabName) {{
      const tabs = [
        ["processing", workspaceTabProcessingBtn, workspacePaneProcessing],
        ["saved", workspaceTabSavedBtn, workspacePaneSaved],
        ["log", workspaceTabLogBtn, workspacePaneLog],
        ["raw", workspaceTabRawBtn, workspacePaneRaw],
        ["config", workspaceTabConfigBtn, workspacePaneConfig],
      ];
      tabs.forEach(([name, button, pane]) => {{
        const active = name === tabName;
        button.classList.toggle("active", active);
        pane.classList.toggle("active", active);
      }});
    }}

    function readJsonResponse(response) {{
      return response.text().then((text) => {{
        if (!text) {{
          return {{}};
        }}
        try {{
          return JSON.parse(text);
        }} catch (error) {{
          throw new Error(text);
        }}
      }});
    }}

    configBtn.addEventListener("click", async () => {{
      const response = await fetch("/api/config");
      const payload = await readJsonResponse(response);
      configEl.textContent = JSON.stringify(payload, null, 2);
      switchWorkspaceTab("config");
    }});

    saveConfigBtn.addEventListener("click", async () => {{
      try {{
        const [aiResponse, formatResponse] = await Promise.all([
          fetch("/api/ai/settings", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify(currentAiPayload()),
          }}),
          fetch("/api/number-format/settings", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify(currentNumberFormatPayload()),
          }}),
        ]);
        const aiPayload = await readJsonResponse(aiResponse);
        const formatPayload = await readJsonResponse(formatResponse);
        if (!aiResponse.ok) {{
          throw new Error(aiPayload.detail || "No fue posible guardar la configuración IA.");
        }}
        if (!formatResponse.ok) {{
          throw new Error(formatPayload.detail || "No fue posible guardar el formato numérico.");
        }}
        applyAiSettings(aiPayload);
        applyNumberFormatSettings(formatPayload);
        setStatus("Configuración del laboratorio guardada correctamente.", false);
        if (lastBatchPayload) {{
          await loadNormalizationForPayload(lastBatchPayload);
        }}
      }} catch (error) {{
        setStatus(error.message, true);
      }}
    }});

    aiTestBtn.addEventListener("click", async () => {{
      setStatus("Probando conexión con IA...", false);
      try {{
        const response = await fetch("/api/ai/test", {{
          method: "POST",
          headers: {{ "Content-Type": "application/json" }},
          body: JSON.stringify(currentAiPayload()),
        }});
        const payload = await readJsonResponse(response);
        if (!response.ok) {{
          throw new Error(payload.detail || "No se pudo probar la IA");
        }}
        setStatus(`IA conectada: ${{payload.provider}} / ${{payload.model}}`, false);
      }} catch (error) {{
        setStatus(error.message, true);
      }}
    }});

    aiProviderInput.addEventListener("change", () => {{
      applyPipelineAiProviderDefaults(aiProviderInput.value, {{ keepModelIfFilled: false, keepBaseUrlIfFilled: false }});
      aiApiKeyInput.value = "";
      setStatus(`Proveedor IA seleccionado: ${{aiProviderInput.value}}. Guarda una API key válida para usarlo.`, false);
    }});

    function applyNumberFormatSettings(settings) {{
      numberDecimalSeparatorInput.value = settings.decimal_separator || ",";
      numberThousandSeparatorInput.value = settings.thousand_separator ?? "";
      numberNullLabelInput.value = settings.null_label || "null";
      numberHideDecimalsInput.checked = Boolean(settings.hide_decimals ?? true);
    }}

    function formatLabMetric(value) {{
      if (value === null || value === undefined || value === "") {{
        return numberNullLabelInput.value || "null";
      }}
      const decimal = numberDecimalSeparatorInput.value || ",";
      const thousand = numberThousandSeparatorInput.value || "";
      const parts = String(Number(value)).split(".");
      let integerPart = parts[0];
      if (thousand) {{
        integerPart = integerPart.replace(/\\B(?=(\\d{3})+(?!\\d))/g, thousand);
      }}
      return parts[1] ? `${{integerPart}}${{decimal}}${{parts[1]}}` : integerPart;
    }}

    async function loadNumberFormatSettings() {{
      const response = await fetch("/api/number-format/settings");
      const payload = await readJsonResponse(response);
      applyNumberFormatSettings(payload);
    }}

    async function loadAiSettings() {{
      const response = await fetch("/api/ai/settings");
      const payload = await readJsonResponse(response);
      applyAiSettings(payload);
    }}

    saveBtn.addEventListener("click", async () => {{
      if (!lastBatchPayload) {{
        setStatus("No hay resultado actual para guardar.", true);
        return;
      }}
      if (!runNameInput.value.trim()) {{
        setStatus("Debes escribir un nombre temporal antes de guardar.", true);
        return;
      }}
      const response = await fetch("/api/saved-results", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{ name: runNameInput.value, payload: lastBatchPayload }}),
      }});
      const payload = await readJsonResponse(response);
      if (!response.ok) {{
        setStatus(payload.detail || "No fue posible guardar el resultado.", true);
        return;
      }}
      setStatus(`Resultado guardado temporalmente como "${{payload.name}}".`, false);
      await loadSavedResults();
    }});

    exportBtn.addEventListener("click", async () => {{
      if (!lastBatchPayload) {{
        setStatus("Primero procesa o carga un resultado antes de exportar.", true);
        return;
      }}
      const response = await fetch("/api/export/current", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{
          export_name: runNameInput.value || "resultado_extraccion",
          payload: lastBatchPayload,
        }}),
      }});
      if (!response.ok) {{
        const payload = await readJsonResponse(response);
        setStatus(payload.detail || "No fue posible exportar el resultado.", true);
        return;
      }}
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `${{(runNameInput.value || "resultado_extraccion").replace(/[^a-z0-9_-]+/gi, "_")}}.xlsx`;
      anchor.click();
      window.URL.revokeObjectURL(url);
      setStatus("Exportación a Excel generada correctamente.", false);
    }});

    labTabExtractionBtn.addEventListener("click", () => switchLabTab("extraction"));
    labTabNormalizationBtn.addEventListener("click", () => switchLabTab("normalization"));
    labTabBudgetStudyBtn.addEventListener("click", () => switchLabTab("budget-study"));
    workspaceTabProcessingBtn.addEventListener("click", () => switchWorkspaceTab("processing"));
    workspaceTabSavedBtn.addEventListener("click", () => switchWorkspaceTab("saved"));
    workspaceTabLogBtn.addEventListener("click", () => switchWorkspaceTab("log"));
    workspaceTabRawBtn.addEventListener("click", () => switchWorkspaceTab("raw"));
    workspaceTabConfigBtn.addEventListener("click", () => switchWorkspaceTab("config"));
    savedBtn.addEventListener("click", loadSavedResults);

    async function runCurrentBatch(policyOverride = null, statusLabel = null) {{
      if (!fileInput.files.length) {{
        setStatus("Selecciona al menos un archivo antes de procesar.", true);
        return;
      }}

      const formData = new FormData();
      for (const file of fileInput.files) {{
        formData.append("files", file);
      }}
      formData.append("document_engine", documentEngineInput.value);
      formData.append("pdf_lab_policy", policyOverride || pdfLabPolicyInput.value);
      const aiPayload = currentAiPayload();
      Object.entries(aiPayload).forEach(([key, value]) => formData.append(key, value));

      submitBtn.disabled = true;
      setStatus(statusLabel || `Procesando ${{fileInput.files.length}} archivo(s) con motor ${{documentEngineInput.value}}. Esto puede tardar unos segundos si el documento es grande.`, false);

      try {{
        const response = await fetch("/api/process-batch", {{
          method: "POST",
          body: formData
        }});
        const payload = await readJsonResponse(response);
        if (!response.ok) {{
          throw new Error(payload.detail || "No se pudo procesar el archivo");
        }}
        lastBatchPayload = payload;
	        rawEl.textContent = JSON.stringify(payload, null, 2);
	        renderBatchSummary(payload);
	        await loadNormalizationForPayload(payload);
	        await loadLabPrecedents();
	        setStatus(`Lote procesado: ${{payload.batch_summary?.files_processed || 0}} exitosos, ${{payload.batch_summary?.files_failed || 0}} con error.`, false);
      }} catch (error) {{
        summaryRoot.innerHTML = '<div class="empty">No se pudo generar resultado para este archivo.</div>';
        rawEl.textContent = JSON.stringify({{ error: error.message }}, null, 2);
        setStatus(error.message, true);
      }} finally {{
        submitBtn.disabled = false;
      }}
    }}

    form.addEventListener("submit", async (event) => {{
      event.preventDefault();
      await runCurrentBatch();
    }});

    function setStatus(message, isError) {{
      statusEl.textContent = message;
      statusEl.className = isError ? "status error" : "status";
    }}

    function escapeHtml(value) {{
      return String(value ?? "-")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#39;");
    }}

    function renderBadge(kind, label) {{
      const normalized = String(kind || "").toLowerCase();
      let cssClass = "rejected";
      if (normalized.includes("full") || normalized === "processed" || normalized === "accepted") {{
        cssClass = "full";
      }} else if (normalized.includes("partial")) {{
        cssClass = "partial";
      }}
      return `<span class="badge ${{cssClass}}">${{escapeHtml(label || "-")}}</span>`;
    }}

    function formatList(items, emptyLabel) {{
      if (!items || !items.length) {{
        return escapeHtml(emptyLabel);
      }}
      return `<ul class="list-plain">${{items.map((item) => `<li>${{escapeHtml(item)}}</li>`).join("")}}</ul>`;
    }}

    function renderReconciliationAlerts(summary) {{
      const alerts = summary?.reconciliation_alerts || [];
      if (!alerts.length) {{
        return "";
      }}
      return `
        <div class="stack">
          ${{alerts.map((alert) => `
            <div class="note">
              <strong>${{escapeHtml(alert.level === "warning" ? "Novedad detectada" : "Pista confirmada")}}</strong><br />
              ${{escapeHtml(alert.message || "")}}
              <div style="margin-top:8px;">
                <span class="pill">Pág. ${{escapeHtml(alert.page_number ?? "-")}}</span>
                <span class="pill">Declarado: ${{escapeHtml(formatLabMetric(alert.declared_amount ?? ""))}}</span>
                <span class="pill">Sistema: ${{escapeHtml(formatLabMetric(alert.computed_amount ?? ""))}}</span>
                <span class="pill">Diferencia: ${{escapeHtml(formatLabMetric(alert.difference ?? ""))}}</span>
              </div>
            </div>
          `).join("")}}
        </div>
      `;
    }}

	    async function loadSavedResults() {{
      const response = await fetch("/api/saved-results");
      const payload = await readJsonResponse(response);
      const items = payload.saved_results || [];
      if (!items.length) {{
        savedResultsRoot.innerHTML = '<div class="empty">Todavía no hay corridas guardadas.</div>';
        return;
	    }}
      savedResultsRoot.innerHTML = `
        <div class="table-shell">
          <table>
            <thead>
              <tr>
                <th>Nombre</th>
                <th>Guardado</th>
                <th>Archivos</th>
                <th>Entidades</th>
                <th>Warnings</th>
                <th>Acciones</th>
              </tr>
            </thead>
            <tbody>
              ${{items.map((item) => `
                <tr>
                  <td>${{escapeHtml(item.name)}}</td>
                  <td>${{escapeHtml(item.saved_at || "-")}}</td>
                  <td>${{escapeHtml(item.files_processed || 0)}}</td>
                  <td>${{escapeHtml(item.entities_extracted || 0)}}</td>
                  <td>${{escapeHtml(item.warnings_count || 0)}}</td>
                  <td>
                    <button class="secondary" type="button" onclick="loadSavedResult('${{escapeHtml(item.run_id)}}')">Abrir</button>
                    <button class="secondary" type="button" onclick="window.open('/api/saved-results/${{encodeURIComponent(item.run_id)}}/export', '_blank')">Exportar</button>
                  </td>
                </tr>
              `).join("")}}
            </tbody>
          </table>
        </div>
      `;
      prepareLabTables(savedResultsRoot);
    }}

	    async function loadLabPrecedents() {{
	      const response = await fetch("/api/lab-precedents");
	      const payload = await readJsonResponse(response);
	      const items = payload.items || [];
	      if (!items.length) {{
	        labPrecedentsRoot.innerHTML = '<div class="empty">Todavía no hay precedentes registrados.</div>';
	        return;
	      }}
	      labPrecedentsRoot.innerHTML = items.map((item) => `
	        <details>
	          <summary>${{escapeHtml(item.file_name || "-")}} · ${{escapeHtml(item.executed_policy || "-")}} · ${{escapeHtml(item.logged_at || "-")}}</summary>
	          <div class="details-body">
	            <div class="summary">
	              <div class="metric"><span class="metric-label">Trigger</span><span class="metric-value">${{escapeHtml(item.trigger_mode || "-")}}</span></div>
	              <div class="metric"><span class="metric-label">Solicitada</span><span class="metric-value">${{escapeHtml(item.requested_policy || "-")}}</span></div>
	              <div class="metric"><span class="metric-label">Ejecutada</span><span class="metric-value">${{escapeHtml(item.executed_policy || "-")}}</span></div>
	              <div class="metric"><span class="metric-label">IA usada</span><span class="metric-value">${{escapeHtml(item.ai_trace_used ? "si" : "no")}}</span></div>
	            </div>
	            <div class="note">
	              <strong>Determinística:</strong> estado=${{escapeHtml(item.deterministic_summary?.overall_status || "-")}},
	              full=${{escapeHtml(item.deterministic_summary?.usable_full_entities || 0)}},
	              partial=${{escapeHtml(item.deterministic_summary?.usable_partial_entities || 0)}},
	              warnings=${{escapeHtml(item.deterministic_summary?.warnings_count || 0)}}<br />
	              <strong>Resultado final:</strong> estado=${{escapeHtml(item.final_summary?.overall_status || "-")}},
	              full=${{escapeHtml(item.final_summary?.usable_full_entities || 0)}},
	              partial=${{escapeHtml(item.final_summary?.usable_partial_entities || 0)}},
	              warnings=${{escapeHtml(item.final_summary?.warnings_count || 0)}}
	            </div>
	            <div>
	              <strong>Por qué no alcanzó la determinística</strong>
	              <div>${{formatList(item.why_deterministic_fell_short || [], "Sin explicación registrada")}}</div>
	            </div>
	            <div>
	              <strong>Qué cambió después</strong>
	              <div>${{formatList(item.what_changed_after_ai || [], "Sin cambios registrados")}}</div>
	            </div>
	            <div class="note"><strong>Traza IA:</strong> ${{escapeHtml(item.ai_trace_message || "Sin traza registrada")}}</div>
	          </div>
	        </details>
	      `).join("");
	    }}

    async function loadSavedResult(runId) {{
      const response = await fetch(`/api/saved-results/${{encodeURIComponent(runId)}}`);
      const record = await readJsonResponse(response);
      lastBatchPayload = record.payload;
      rawEl.textContent = JSON.stringify(record.payload, null, 2);
      renderBatchSummary(record.payload);
      await loadNormalizationForPayload(record.payload);
      setStatus(`Resultado temporal cargado: ${{record.name || runId}}`, false);
    }}

    async function loadNormalizationForPayload(batchPayload) {{
      if (!batchPayload) {{
        normalizationRoot.innerHTML = '<div class="empty">Todavía no hay una normalización para mostrar.</div>';
        budgetStudyRoot.innerHTML = '<div class="empty">Todavía no hay un estudio de presupuestos para mostrar.</div>';
        lastNormalizationPayload = null;
        lastBudgetStudyPayload = null;
        return;
      }}
      const response = await fetch("/api/normalize/current", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{
          payload: batchPayload,
          number_format: currentNumberFormatPayload(),
        }}),
      }});
      const payload = await readJsonResponse(response);
      if (!response.ok) {{
        normalizationRoot.innerHTML = `<div class="empty">${{escapeHtml(payload.detail || "No fue posible normalizar este lote.")}}</div>`;
        budgetStudyRoot.innerHTML = '<div class="empty">No fue posible construir el estudio de presupuestos porque la normalización falló.</div>';
        lastNormalizationPayload = null;
        lastBudgetStudyPayload = null;
        return;
      }}
      lastNormalizationPayload = payload;
      renderNormalizationTable(payload);
      await loadBudgetStudyForPayload(payload);
    }}

    function renderNormalizationTable(payload) {{
      const rows = payload?.display_rows || payload?.rows || [];
      const summary = payload?.summary || {{}};
      if (!rows.length) {{
        normalizationRoot.innerHTML = '<div class="empty">Todavía no hay filas normalizadas para mostrar.</div>';
        return;
      }}
      normalizationRoot.innerHTML = `
        <section class="summary">
          <div class="metric"><span class="metric-label">Filas</span><span class="metric-value">${{escapeHtml(summary.rows_total || 0)}}</span></div>
          <div class="metric"><span class="metric-label">Listas</span><span class="metric-value">${{escapeHtml(summary.ready_rows || 0)}}</span></div>
          <div class="metric"><span class="metric-label">Revisión</span><span class="metric-value">${{escapeHtml(summary.review_rows || 0)}}</span></div>
          <div class="metric"><span class="metric-label">Archivos</span><span class="metric-value">${{escapeHtml(summary.files_processed || 0)}}</span></div>
        </section>
        ${{renderReconciliationAlerts(summary)}}
        <div class="table-shell">
          <table>
            <thead>
              <tr>
                <th>#</th>
                <th>Archivo</th>
                <th>No. item</th>
                <th>No. lote</th>
                <th>Nombre o descripción</th>
                <th>Ficha técnica</th>
                <th>Und</th>
                <th>Cant</th>
                <th>Valor unitario</th>
                <th>IVA</th>
                <th>Valor unitario con IVA</th>
                <th>Valor total</th>
                <th>Estado</th>
                <th>Notas</th>
              </tr>
            </thead>
            <tbody>
              ${{rows.map((row) => `
                <tr>
                  <td>${{escapeHtml(row.normalized_index)}}</td>
                  <td>${{escapeHtml(row.file_name || "-")}}</td>
                  <td>${{escapeHtml(row.numero_item ?? "null")}}</td>
                  <td>${{escapeHtml(row.numero_lote ?? "null")}}</td>
                  <td>${{escapeHtml(row.nombre_descripcion ?? "null")}}</td>
                  <td>${{escapeHtml(row.descripcion_detallada_ficha_tecnica ?? "null")}}</td>
                  <td>${{escapeHtml(row.unidad_medida ?? "null")}}</td>
                  <td>${{escapeHtml(row.cantidad ?? "null")}}</td>
                  <td>${{escapeHtml(row.valor_unitario ?? "null")}}</td>
                  <td>${{escapeHtml(row.tipo_valor_unitario ?? "null")}}</td>
                  <td>${{escapeHtml(row.valor_unitario_con_iva ?? "null")}}</td>
                  <td>${{escapeHtml(row.valor_total ?? "null")}}</td>
                  <td>${{renderBadge(row.estado === "ready" ? "accepted" : "partial_review", row.estado)}}</td>
                  <td>${{formatList(row.notas || [], "Sin notas")}}</td>
                </tr>
              `).join("")}}
            </tbody>
          </table>
        </div>
        ${{renderScrollHint("La normalización mantiene el valor canónico interno y aquí aplica solo el formato numérico configurado.")}}
      `;
      prepareLabTables(normalizationRoot);
    }}

    async function loadBudgetStudyForPayload(normalizedPayload) {{
      if (!normalizedPayload) {{
        budgetStudyRoot.innerHTML = '<div class="empty">Todavía no hay un estudio de presupuestos para mostrar.</div>';
        lastBudgetStudyPayload = null;
        return;
      }}
      const response = await fetch("/api/budget-study/current", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{
          normalized_payload: normalizedPayload,
          number_format: currentNumberFormatPayload(),
        }}),
      }});
      const payload = await readJsonResponse(response);
      if (!response.ok) {{
        budgetStudyRoot.innerHTML = `<div class="empty">${{escapeHtml(payload.detail || "No fue posible construir el estudio de presupuestos.")}}</div>`;
        lastBudgetStudyPayload = null;
        return;
      }}
      lastBudgetStudyPayload = payload;
      renderBudgetStudyTable(payload);
    }}

    function renderBudgetStudyTable(payload) {{
      const rows = payload?.display_rows || payload?.rows || [];
      const summary = payload?.summary || {{}};
      if (!rows.length) {{
        budgetStudyRoot.innerHTML = '<div class="empty">Todavía no hay filas del estudio de presupuestos para mostrar.</div>';
        return;
      }}
      budgetStudyRoot.innerHTML = `
        <section class="summary">
          <div class="metric"><span class="metric-label">Filas</span><span class="metric-value">${{escapeHtml(summary.rows_total || 0)}}</span></div>
          <div class="metric"><span class="metric-label">Con referencia</span><span class="metric-value">${{escapeHtml(summary.rows_with_reference || 0)}}</span></div>
          <div class="metric"><span class="metric-label">Revisión</span><span class="metric-value">${{escapeHtml(summary.review_rows || 0)}}</span></div>
          <div class="metric"><span class="metric-label">Total referencia</span><span class="metric-value">${{escapeHtml(formatLabMetric(summary.total_reference ?? ""))}}</span></div>
        </section>
        ${{summary.auto_item_rows ? `<div class="note"><strong>${{escapeHtml(summary.auto_item_rows)}}</strong> ítems fueron numerados automáticamente por ausencia de dato original.</div>` : ""}}
        ${{renderReconciliationAlerts(summary)}}
        <div class="table-shell">
          <table>
            <thead>
              <tr>
                <th>#</th>
                <th>Archivo</th>
                <th>Lote</th>
                <th>${{escapeHtml(summary.item_header_label || "No. item")}}</th>
                <th>Descripción</th>
                <th>Und</th>
                <th>Cant</th>
                <th>Costo UNIT</th>
                <th>Precio referencia</th>
                <th>Referencia total</th>
                <th>Estado</th>
                <th>Notas</th>
              </tr>
            </thead>
            <tbody>
              ${{rows.map((row) => `
                <tr>
                  <td>${{escapeHtml(row.study_index)}}</td>
                  <td>${{escapeHtml(row.file_name || "-")}}</td>
                  <td>${{escapeHtml(row.numero_lote ?? "null")}}</td>
                  <td>${{escapeHtml(row.numero_item ?? "null")}}</td>
                  <td><div class="cell-clamp">${{escapeHtml(row.descripcion_bien_servicio ?? "null")}}</div></td>
                  <td>${{escapeHtml(row.unidad_medida ?? "null")}}</td>
                  <td>${{escapeHtml(row.cantidad ?? "null")}}</td>
                  <td>${{escapeHtml(row.costo_unit ?? "null")}}</td>
                  <td>${{escapeHtml(row.precio_referencia ?? "null")}}</td>
                  <td>${{escapeHtml(row.referencia_total ?? "null")}}</td>
                  <td>${{renderBadge(row.estado === "ready" ? "full" : "partial", row.estado || "-")}}</td>
                  <td><div class="cell-clamp">${{escapeHtml((row.notas || []).join(" | "))}}</div></td>
                </tr>
              `).join("")}}
            </tbody>
          </table>
        </div>
      `;
      prepareLabTables(budgetStudyRoot);
    }}

    function renderScrollHint(text) {{
      return `<div class="table-hint">${{escapeHtml(text)}}</div>`;
    }}

    function renderExtractionClues(result) {{
      const pages = result.pages || [];
      const clueBlocks = [];
      pages.forEach((page) => {{
        (page.detected_regions || []).forEach((region) => {{
          const clues = region.extraction_clues || {{}};
          const hasSignals = (clues.signals || []).length || (clues.footer_totals || []).length || (clues.declared_totals || []).length || (clues.suggested_rebindings || []).length;
          if (!hasSignals) {{
            return;
          }}
          const signals = formatList(clues.signals || [], "Sin señales");
          const footerTotals = (clues.footer_totals || []).length
            ? (clues.footer_totals || []).map((item) => `<span class="pill"><strong>Footer:</strong> ${{escapeHtml(item.label || "-")}} = ${{escapeHtml(item.value ?? "-")}}</span>`).join("")
            : '<span class="pill">Sin totales al pie</span>';
          const declaredTotals = (clues.declared_totals || []).length
            ? (clues.declared_totals || []).map((item) => `<span class="pill"><strong>Total declarado:</strong> pág. ${{escapeHtml(item.page_number ?? "-")}} = ${{escapeHtml(item.amount ?? "-")}} (${{escapeHtml((item.matched_keywords || []).join(", ") || "sin keyword")}})</span>`).join("")
            : '<span class="pill">Sin total declarado encontrado</span>';
          const rebindings = (clues.suggested_rebindings || []).length
            ? (clues.suggested_rebindings || []).map((item) => `<span class="pill"><strong>${{escapeHtml(item.from || "-")}} → ${{escapeHtml(item.to || "-")}}:</strong> ${{escapeHtml(item.reason || "-")}}</span>`).join("")
            : '<span class="pill">Sin sugerencias de reclasificación</span>';
          clueBlocks.push(`
            <details>
              <summary>Página ${{escapeHtml(page.page_number || "-")}} · ${{escapeHtml(region.range || "-")}} · ${{escapeHtml(region.table_id || region.region_type || "region")}}</summary>
              <div class="details-body">
                <div><strong>Señales detectadas</strong>${{signals}}</div>
                <div style="margin-top:12px;"><strong>Totales / pies encontrados</strong><div>${{footerTotals}}</div></div>
                <div style="margin-top:12px;"><strong>Totales declarados en el documento</strong><div>${{declaredTotals}}</div></div>
                <div style="margin-top:12px;"><strong>Pistas para normalización</strong><div>${{rebindings}}</div></div>
              </div>
            </details>
          `);
        }});
      }});
      if (!clueBlocks.length) {{
        return '<div class="empty">No se detectaron pistas estructurales adicionales en extracción.</div>';
      }}
      return `<div class="stack">${{clueBlocks.join("")}}</div>`;
    }}

    function normalizeFileKey(value) {{
      return String(value || "").trim().toLowerCase();
    }}

    function renderLabModuleShell(title, hint, body, open = false) {{
      return `
        <details class="module-stage" ${{open ? "open" : ""}}>
          <summary>
            <span>${{escapeHtml(title)}}</span>
            <span class="stage-hint">${{escapeHtml(hint || "")}}</span>
          </summary>
          <div class="details-body">${{body}}</div>
        </details>
      `;
    }}

    function renderNormalizationRowsForFile(result) {{
      const payload = lastNormalizationPayload || null;
      if (!payload) {{
        return '<div class="empty">Todavía no se generó la normalización de este lote.</div>';
      }}
      const fileKey = normalizeFileKey(result.uploaded_file_name || result.file_name || "");
      const rows = (payload.display_rows || payload.rows || []).filter((row) =>
        normalizeFileKey(row.file_name || "") === fileKey
      );
      if (!rows.length) {{
        return '<div class="empty">No hay filas normalizadas para este archivo.</div>';
      }}
      return `
        <div class="table-shell">
          <table>
            <thead>
              <tr>
                <th>#</th>
                <th>No. item</th>
                <th>No. lote</th>
                <th>Nombre o descripción</th>
                <th>Und</th>
                <th>Cant</th>
                <th>Valor unitario</th>
                <th>IVA</th>
                <th>Valor total</th>
                <th>Estado</th>
              </tr>
            </thead>
            <tbody>
              ${{rows.map((row) => `
                <tr>
                  <td>${{escapeHtml(row.normalized_index)}}</td>
                  <td>${{escapeHtml(row.numero_item ?? "null")}}</td>
                  <td>${{escapeHtml(row.numero_lote ?? "null")}}</td>
                  <td><div class="cell-clamp">${{escapeHtml(row.nombre_descripcion ?? "null")}}</div></td>
                  <td>${{escapeHtml(row.unidad_medida ?? "null")}}</td>
                  <td>${{escapeHtml(row.cantidad ?? "null")}}</td>
                  <td>${{escapeHtml(row.valor_unitario ?? "null")}}</td>
                  <td>${{escapeHtml(row.tipo_valor_unitario ?? "null")}}</td>
                  <td>${{escapeHtml(row.valor_total ?? "null")}}</td>
                  <td>${{renderBadge(row.estado === "ready" ? "accepted" : "partial_review", row.estado)}}</td>
                </tr>
              `).join("")}}
            </tbody>
          </table>
        </div>
        ${{renderScrollHint("Esta es la salida del módulo de normalización para este archivo, usando el formato numérico configurado.")}}
      `;
    }}

    function renderBudgetStudyRowsForFile(result) {{
      const payload = lastBudgetStudyPayload || null;
      if (!payload) {{
        return '<div class="empty">Todavía no se generó el estudio de presupuestos de este lote.</div>';
      }}
      const fileKey = normalizeFileKey(result.uploaded_file_name || result.file_name || "");
      const rows = (payload.display_rows || payload.rows || []).filter((row) =>
        normalizeFileKey(row.file_name || "") === fileKey
      );
      if (!rows.length) {{
        return '<div class="empty">No hay filas del estudio de presupuestos para este archivo.</div>';
      }}
      return `
        <div class="table-shell">
          <table>
            <thead>
              <tr>
                <th>#</th>
                <th>Lote</th>
                <th>Item</th>
                <th>Descripción</th>
                <th>Und</th>
                <th>Cant</th>
                <th>Costo UNIT</th>
                <th>Precio referencia</th>
                <th>Referencia total</th>
                <th>Estado</th>
              </tr>
            </thead>
            <tbody>
              ${{rows.map((row) => `
                <tr>
                  <td>${{escapeHtml(row.study_index)}}</td>
                  <td>${{escapeHtml(row.numero_lote ?? "null")}}</td>
                  <td>${{escapeHtml(row.numero_item ?? "null")}}</td>
                  <td><div class="cell-clamp">${{escapeHtml(row.descripcion_bien_servicio ?? "null")}}</div></td>
                  <td>${{escapeHtml(row.unidad_medida ?? "null")}}</td>
                  <td>${{escapeHtml(row.cantidad ?? "null")}}</td>
                  <td>${{escapeHtml(row.costo_unit ?? "null")}}</td>
                  <td>${{escapeHtml(row.precio_referencia ?? "null")}}</td>
                  <td>${{escapeHtml(row.referencia_total ?? "null")}}</td>
                  <td>${{renderBadge(row.estado === "ready" ? "full" : "partial", row.estado || "-")}}</td>
                </tr>
              `).join("")}}
            </tbody>
          </table>
        </div>
        ${{renderScrollHint("Salida del módulo de estudio de presupuestos para este archivo, lista para exportar a la plantilla operativa.")}}
      `;
    }}

    function renderAiTrace(aiTrace) {{
      const trace = aiTrace || {{}};
      if (!trace.used) {{
        return `
          <section>
            <h2 class="section-title">Traza IA</h2>
            <div class="note">No se usó IA en este archivo.</div>
          </section>
        `;
      }}

      const decisionBlocks = (trace.decisions || []).map((decision, index) => {{
        const pickedColumns = (decision.decisions || []).length
          ? (decision.decisions || []).map((item) => `
              <tr>
                <td>${{escapeHtml(item.task || "-")}}</td>
                <td>${{escapeHtml(item.field_name || "-")}}</td>
                <td>${{escapeHtml(item.column_letter || "-")}}</td>
                <td><div class="cell-clamp tight">${{escapeHtml(item.header_text || "-")}}</div></td>
                <td>${{escapeHtml(item.confidence ?? "-")}}</td>
                <td><div class="cell-clamp">${{escapeHtml(item.rationale || "Sin rationale devuelto por el proveedor")}}</div></td>
              </tr>
            `).join("")
          : `
              <tr>
                <td colspan="6">La IA se invocó, pero no devolvió sugerencias aplicables.</td>
              </tr>
            `;

        return `
          <details>
            <summary>Región ${{escapeHtml(decision.range || "-")}} · ${{escapeHtml(decision.provider || "ia")}} · ${{escapeHtml(decision.mode || "-")}}</summary>
            <div class="details-body">
              <div class="summary">
                <div class="metric"><span class="metric-label">Hoja</span><span class="metric-value">${{escapeHtml(decision.sheet_name || "-")}}</span></div>
                <div class="metric"><span class="metric-label">Rango</span><span class="metric-value">${{escapeHtml(decision.range || "-")}}</span></div>
                <div class="metric"><span class="metric-label">Header Row</span><span class="metric-value">${{escapeHtml(decision.header_row ?? "-")}}</span></div>
                <div class="metric"><span class="metric-label">Proveedor</span><span class="metric-value">${{escapeHtml(decision.provider || "-")}}</span></div>
              </div>
              <div>
                <strong>Notas del proveedor</strong>
                <div>${{formatList(decision.notes || [], "Sin notas adicionales")}}</div>
              </div>
              <div>
                <strong>Decisiones aplicadas</strong>
                <div class="table-shell">
                  <table>
                    <thead>
                      <tr>
                        <th>Tarea</th>
                        <th>Campo</th>
                        <th>Columna</th>
                        <th>Header elegido</th>
                        <th>Confianza</th>
                        <th>Rationale</th>
                      </tr>
                    </thead>
                    <tbody>${{pickedColumns}}</tbody>
                  </table>
                </div>
              </div>
            </div>
          </details>
        `;
      }}).join("");

      return `
        <section>
          <h2 class="section-title">Traza IA</h2>
          <div class="note">${{escapeHtml(trace.message || "IA usada.")}}</div>
          <div>${{decisionBlocks}}</div>
        </section>
      `;
    }}

    function getHeaderColumnClass(headerText) {{
      const value = String(headerText || "").toLowerCase();
      if (value.includes("item") || value.includes("lote")) {{
        return "col-narrow";
      }}
      if (value.includes("unidad") || value.includes("cantidad") || value.includes("iva") || value.includes("precio") || value.includes("valor")) {{
        return "col-medium";
      }}
      if (value.includes("descripcion") || value.includes("ficha")) {{
        return "col-xl";
      }}
      return "col-medium";
    }}

    function getValueColumnClass(headerText) {{
      return getHeaderColumnClass(headerText);
    }}

    function renderSingleResult(result) {{
      const summary = result.processing_summary || {{}};
      const warnings = result.global_warnings || [];
      const sheets = result.sheets || [];
      const pages = result.pages || [];
      const sections = result.sections || [];
      const entities = result.extracted_entities || [];
      const structuredRows = result.structured_rows || [];
      const aiRuntime = result.ai_runtime || {{}};
	      const aiTrace = result.ai_trace || {{}};
	      const labMetrics = result.lab_metrics || {{}};
	      const labDecision = result.lab_decision || {{}};
	      const labPrecedent = result.lab_precedent || null;
	      const documentType = String(result.document_type || "excel").toLowerCase();
      const containers = documentType === "pdf" ? pages : sheets;
      const containerLabel = documentType === "pdf" ? "Pagina" : "Hoja";
      const regions = containers.flatMap((sheet) =>
        (sheet.detected_regions || []).map((region) => ({{
          sheet_name: sheet.sheet_name || sheet.page_label || `Pagina ${{sheet.page_number || "-"}}`,
          ...region
        }}))
      );

      const sheetRows = containers.map((sheet) => `
        <tr>
          <td>${{escapeHtml(sheet.sheet_name || sheet.page_label || `Pagina ${{sheet.page_number || "-"}}`)}}</td>
          <td>${{renderBadge(sheet.status === "processed" ? "processed" : "rejected", sheet.status)}}</td>
          <td>${{escapeHtml((sheet.detected_regions || []).length)}}</td>
          <td>${{escapeHtml((sheet.warnings || []).length)}}</td>
          <td>${{formatList(sheet.warnings || [], "Sin warnings")}}</td>
        </tr>
      `).join("");

      const regionRows = regions.map((region) => `
        <tr>
          <td>${{escapeHtml(region.sheet_name)}}</td>
          <td class="mono">${{escapeHtml(region.range || "-")}}</td>
          <td>${{renderBadge(region.classification, region.classification)}}</td>
          <td>${{escapeHtml(region.entity_type || "-")}}</td>
          <td>${{escapeHtml(region.header_row ?? "-")}}</td>
          <td>${{escapeHtml(region.confidence ?? "-")}}</td>
          <td>${{formatList((region.acceptance || {{}}).reasons || region.warnings || [], "Sin observaciones")}}</td>
        </tr>
      `).join("");

      const originalHeaderEntries = entities.length
        ? Object.entries(entities[0].source?.headers || {{}})
            .map(([fieldName, headerText]) => ({{
              fieldName,
              headerText,
              columnLetter: entities[0].source?.columns?.[fieldName] || "ZZ",
            }}))
            .sort((left, right) => String(left.columnLetter).localeCompare(String(right.columnLetter)))
        : [];

      const entityRows = entities.map((entity) => {{
        const originalColumns = entity.raw_original_columns || {{}};
        const notes = [
          ...((entity.acceptance || {{}}).reasons || []),
          ...((entity.validation || {{}}).warnings || []).map((warning) => warning.message),
        ];
        const originalValueCells = originalHeaderEntries.map((entry) =>
          `<td class="${{getValueColumnClass(entry.headerText)}}"><div class="cell-clamp">${{escapeHtml(originalColumns[entry.headerText] ?? "-")}}</div></td>`
        ).join("");
        return `
          <tr>
            <td class="sticky-col col-index">${{escapeHtml(entity.entity_index)}}</td>
            <td class="sticky-col-2 col-sheet"><div class="cell-clamp tight">${{escapeHtml(entity.source?.sheet_name || "-")}}</div></td>
            <td class="sticky-col-3 col-row">${{escapeHtml(entity.source?.row || "-")}}</td>
            <td class="col-status">${{renderBadge(entity.classification, entity.classification)}}</td>
            ${{originalValueCells}}
            <td class="col-narrow">${{escapeHtml(entity.resolution_metadata?.confidence ?? "-")}}</td>
            <td class="col-wide">${{formatList(notes, "Sin observaciones")}}</td>
          </tr>
        `;
      }}).join("");

      const entityHeaderColumns = originalHeaderEntries.map((entry) =>
        `<th class="${{getHeaderColumnClass(entry.headerText)}}"><div class="cell-clamp tight">${{escapeHtml(entry.headerText)}}</div></th>`
      ).join("");

      const structuredRowRows = structuredRows.map((row) => {{
        const originalHeaders = row.source?.headers || {{}};
        const rawColumns = Object.entries(row.raw_data || {{}})
          .filter(([, value]) => value !== null && value !== undefined && String(value).trim() !== "")
          .map(([fieldName, value]) => {{
            const label = originalHeaders[fieldName] || fieldName;
            return `<span class="pill"><strong>${{escapeHtml(label)}}:</strong> ${{escapeHtml(value)}}</span>`;
          }})
          .join("");
        return `
          <tr>
            <td class="sticky-col col-row">${{escapeHtml(row.row_index || "-")}}</td>
            <td class="sticky-col-2 col-status">${{renderBadge(row.row_role, row.row_role || "-")}}</td>
            <td class="col-narrow">${{escapeHtml(row.linked_entity_index || "-")}}</td>
            <td class="col-sheet"><div class="cell-clamp tight">${{escapeHtml(row.source?.sheet_name || "-")}}</div></td>
            <td class="col-medium mono">${{escapeHtml(row.source?.range || "-")}}</td>
            <td class="col-xl">${{rawColumns || '<span class="pill">Sin datos visibles</span>'}}</td>
            <td class="col-wide">${{formatList(row.notes || [], "Sin notas")}}</td>
          </tr>
        `;
      }}).join("");

      const warningPills = warnings.length
        ? warnings.map((warning) => `<span class="pill">${{escapeHtml(warning)}}</span>`).join("")
        : '<span class="pill">Sin warnings globales</span>';

      const sectionRows = sections.map((section) => `
        <tr>
          <td>${{escapeHtml(section.page_number || "-")}}</td>
          <td><div class="cell-clamp">${{escapeHtml(section.title || "-")}}</div></td>
          <td>${{escapeHtml((section.matched_keywords || []).join(", ") || "-")}}</td>
          <td>${{escapeHtml(section.score ?? "-")}}</td>
        </tr>
      `).join("");

      const summaryMetricLabel = documentType === "pdf" ? "Paginas" : "Hojas";
      const summaryProcessed = documentType === "pdf"
        ? `${{escapeHtml(summary.pages_processed || 0)}} / ${{escapeHtml(summary.pages_total || 0)}}`
        : `${{escapeHtml(summary.sheets_processed || 0)}} / ${{escapeHtml(summary.sheets_total || 0)}}`;
      const moduleChips = `
        <div class="module-chip-row">
          <div class="module-chip">Contexto <span>${{escapeHtml(documentType === "pdf" ? `${{pages.length}} páginas / ${{sections.length}} secciones` : `${{sheets.length}} hojas`)}}</span></div>
          <div class="module-chip">Detección <span>${{escapeHtml(regions.length)}} regiones</span></div>
          <div class="module-chip">Extracción <span>${{escapeHtml(entities.length)}} entidades / ${{escapeHtml(structuredRows.length)}} filas</span></div>
          <div class="module-chip">Normalización <span>${{escapeHtml(lastNormalizationPayload ? "disponible" : "pendiente")}}</span></div>
          <div class="module-chip">Presupuesto <span>${{escapeHtml(lastBudgetStudyPayload ? "disponible" : "pendiente")}}</span></div>
          <div class="module-chip">IA / Trazabilidad <span>${{escapeHtml(aiTrace.used ? "activa" : "sin uso IA")}}</span></div>
        </div>
      `;

      const contextModule = renderLabModuleShell(
        "Módulo 1 · Contexto documental",
        documentType === "pdf" ? "páginas, secciones y warnings base" : "hojas y contexto estructural base",
        `
          <div class="module-intro">Esta etapa muestra dónde encontró contexto útil el sistema antes de decidir qué bloques podían convertirse en datos.</div>
          <section class="two-col">
            <div>
              <h2 class="section-title">${{containerLabel}}s procesadas</h2>
              ${{sheetRows ? `
                <div class="table-shell">
                  <table>
                    <thead>
                      <tr>
                        <th>${{containerLabel}}</th>
                        <th>Estado</th>
                        <th>Regiones</th>
                        <th>Warnings</th>
                        <th>Detalle</th>
                      </tr>
                    </thead>
                    <tbody>${{sheetRows}}</tbody>
                  </table>
                </div>
                ${{renderScrollHint("Aquí ves qué páginas u hojas entraron realmente al pipeline.")}}
              ` : '<div class="empty">Sin información de páginas u hojas.</div>'}}
            </div>
            <div>
              <h2 class="section-title">Warnings globales</h2>
              <div>${{warningPills}}</div>
              ${{documentType === "pdf" ? `
                <h2 class="section-title" style="margin-top:16px;">Secciones candidatas</h2>
                ${{sectionRows ? `
                  <div class="table-shell">
                    <table>
                      <thead>
                        <tr>
                          <th>Pagina</th>
                          <th>Titulo</th>
                          <th>Keywords</th>
                          <th>Score</th>
                        </tr>
                      </thead>
                      <tbody>${{sectionRows}}</tbody>
                    </table>
                  </div>
                ` : '<div class="empty">No se detectaron secciones candidatas.</div>'}}
              ` : '<div class="empty">Excel no usa secciones semánticas por página.</div>'}}
            </div>
          </section>
        `,
        false
      );

      const detectionModule = renderLabModuleShell(
        "Módulo 2 · Detección estructural",
        "regiones, scoring y decisión del motor",
        `
          <div class="module-intro">Aquí se ve qué regiones o tablas consideró válidas el sistema y por qué fueron clasificadas como útiles, parciales o descartables.</div>
          ${{documentType === "pdf" ? `
            <section>
              <h2 class="section-title">Métricas del motor PDF</h2>
              <div class="summary">
                <div class="metric"><span class="metric-label">Política</span><span class="metric-value">${{escapeHtml(labMetrics.policy || "-")}}</span></div>
                <div class="metric"><span class="metric-label">Tiempo</span><span class="metric-value">${{escapeHtml(labMetrics.processing_seconds ?? "-")}} s</span></div>
                <div class="metric"><span class="metric-label">Páginas escaneadas</span><span class="metric-value">${{escapeHtml(labMetrics.pages_scanned ?? "-")}}</span></div>
                <div class="metric"><span class="metric-label">Secciones</span><span class="metric-value">${{escapeHtml(labMetrics.sections_detected ?? "-")}}</span></div>
                <div class="metric"><span class="metric-label">Tablas crudas</span><span class="metric-value">${{escapeHtml(labMetrics.raw_table_candidates ?? "-")}}</span></div>
                <div class="metric"><span class="metric-label">Tablas unidas</span><span class="metric-value">${{escapeHtml(labMetrics.merged_table_candidates ?? "-")}}</span></div>
              </div>
            </section>
          ` : ""}}
          ${{documentType === "pdf" ? `
            <section>
              <h2 class="section-title">Decisión de escalamiento</h2>
              <div class="note">
                <strong>Solicitada:</strong> ${{escapeHtml(labDecision.requested_policy || "-")}}<br />
                <strong>Ejecutada:</strong> ${{escapeHtml(labDecision.executed_policy || labMetrics.policy || "-")}}<br />
                <strong>Autoescalado:</strong> ${{escapeHtml(labDecision.auto_escalated ? "si" : "no")}}
              </div>
              <div>${{formatList(labDecision.reasons || [], "Sin razones registradas")}}</div>
              <div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:12px;">
                <button class="secondary" type="button" onclick="rerunWithPdfPolicy('ai_measured')">Reevaluar con IA media</button>
                <button class="secondary" type="button" onclick="rerunWithPdfPolicy('ai_aggressive')">Reevaluar con IA agresiva</button>
                <button class="secondary" type="button" onclick="rerunWithPdfPolicy('deterministic_focused')">Volver a determinística</button>
              </div>
            </section>
          ` : ""}}
          <section>
            <h2 class="section-title">Regiones detectadas</h2>
            ${{regionRows ? `
              <div class="table-shell">
                <table>
                  <thead>
                    <tr>
                      <th>Hoja</th>
                      <th>Rango</th>
                      <th>Clasificación</th>
                      <th>Entidad</th>
                      <th>Fila header</th>
                      <th>Confianza</th>
                      <th>Observaciones</th>
                    </tr>
                  </thead>
                  <tbody>${{regionRows}}</tbody>
                </table>
              </div>
              ${{renderScrollHint("Esta tabla resume la salida de la etapa de detección estructural.")}}
            ` : '<div class="empty">No se detectaron regiones.</div>'}}
          </section>
        `,
        false
      );

      const extractionModule = renderLabModuleShell(
        "Módulo 3 · Extracción",
        "filas estructurales y entidades utilizables",
        `
          <div class="module-intro">Aquí ya se ven las filas estructurales preservadas y las entidades que el sistema decidió extraer como datos útiles.</div>
          <section>
            <h2 class="section-title">Pistas detectadas</h2>
            ${{renderExtractionClues(result)}}
            ${{renderScrollHint("Estas pistas pertenecen a extracción: no reclasifican ni calculan, solo preparan contexto para normalización.")}}
          </section>
          <section>
            <h2 class="section-title">Filas estructurales detectadas</h2>
            ${{structuredRowRows ? `
              <div class="table-shell">
                <table>
                  <thead>
                    <tr>
                      <th class="sticky-col col-row">Fila</th>
                      <th class="sticky-col-2 col-status">Rol</th>
                      <th class="col-narrow">Entidad vinculada</th>
                      <th class="col-sheet">Hoja</th>
                      <th class="col-medium">Rango</th>
                      <th class="col-xl">Datos RAW</th>
                      <th class="col-wide">Notas</th>
                    </tr>
                  </thead>
                  <tbody>${{structuredRowRows}}</tbody>
                </table>
              </div>
              ${{renderScrollHint("Títulos, subtítulos, continuaciones y ruido útil para auditoría de extracción.")}}
            ` : '<div class="empty">No se registraron filas estructurales para este archivo.</div>'}}
          </section>
          <section>
            <h2 class="section-title">Entidades extraídas</h2>
            ${{entityRows ? `
              <div class="table-shell">
                <table>
                  <thead>
                    <tr>
                      <th class="sticky-col col-index">#</th>
                      <th class="sticky-col-2 col-sheet">Hoja</th>
                      <th class="sticky-col-3 col-row">Fila</th>
                      <th class="col-status">Clasificación</th>
                      ${{entityHeaderColumns}}
                      <th class="col-narrow">Confianza</th>
                      <th class="col-wide">Observaciones</th>
                    </tr>
                  </thead>
                  <tbody>${{entityRows}}</tbody>
                </table>
              </div>
              ${{renderScrollHint("Esta es la salida directa del módulo de extracción, aún con headers originales.")}}
            ` : '<div class="empty">No se extrajeron entidades.</div>'}}
          </section>
        `,
        false
      );

      const normalizationModule = renderLabModuleShell(
        "Módulo 4 · Normalización",
        "tabla ordenada para evaluación",
        `
          <div class="module-intro">Esta etapa reorganiza los datos extraídos en la tabla objetivo para análisis, sin inventar datos ni recalcular valores.</div>
          ${{renderNormalizationRowsForFile(result)}}
        `,
        false
      );

      const budgetStudyModule = renderLabModuleShell(
        "Módulo 5 · Estudio de presupuestos",
        "estructura replicada desde la plantilla",
        `
          ${{renderBudgetStudyRowsForFile(result)}}
        `,
        false
      );

      const aiModule = renderLabModuleShell(
        "Módulo 6 · IA y trazabilidad",
        "asistencia, precedentes y explicación",
        `
          ${{renderAiTrace(aiTrace)}}
          ${{labPrecedent ? `
            <section>
              <h2 class="section-title">Precedente IA de esta corrida</h2>
              <div class="note">
                <strong>Documento:</strong> ${{escapeHtml(labPrecedent.document_type || documentType)}}<br />
                <strong>Trigger:</strong> ${{escapeHtml(labPrecedent.trigger_mode || "-")}}<br />
                <strong>Determinística:</strong> full=${{escapeHtml(labPrecedent.deterministic_summary?.usable_full_entities || 0)}}, partial=${{escapeHtml(labPrecedent.deterministic_summary?.usable_partial_entities || 0)}}, warnings=${{escapeHtml(labPrecedent.deterministic_summary?.warnings_count || 0)}}<br />
                <strong>Final:</strong> full=${{escapeHtml(labPrecedent.final_summary?.usable_full_entities || 0)}}, partial=${{escapeHtml(labPrecedent.final_summary?.usable_partial_entities || 0)}}, warnings=${{escapeHtml(labPrecedent.final_summary?.warnings_count || 0)}}
              </div>
              <div>
                <strong>Por qué no alcanzó la determinística</strong>
                <div>${{formatList(labPrecedent.why_deterministic_fell_short || [], "Sin explicación registrada")}}</div>
              </div>
              <div>
                <strong>Qué cambió después</strong>
                <div>${{formatList(labPrecedent.what_changed_after_ai || [], "Sin cambios registrados")}}</div>
              </div>
            </section>
          ` : '<div class="empty">No hubo precedente IA para esta corrida.</div>'}}
        `,
        false
      );

      return `
        <section class="summary">
          <div class="metric"><span class="metric-label">Archivo</span><span class="metric-value">${{escapeHtml(result.uploaded_file_name || result.file_name || "-")}}</span></div>
          <div class="metric"><span class="metric-label">Motor</span><span class="metric-value">${{escapeHtml(documentType)}}</span></div>
          <div class="metric"><span class="metric-label">${{summaryMetricLabel}}</span><span class="metric-value">${{summaryProcessed}}</span></div>
          <div class="metric"><span class="metric-label">Entidades</span><span class="metric-value">${{escapeHtml(summary.entities_extracted || 0)}}</span></div>
          <div class="metric"><span class="metric-label">Filas estructurales</span><span class="metric-value">${{escapeHtml(summary.structured_rows_detected || 0)}}</span></div>
          <div class="metric"><span class="metric-label">Warnings</span><span class="metric-value">${{escapeHtml(summary.warnings_count || 0)}}</span></div>
          <div class="metric"><span class="metric-label">Estado</span><span class="metric-value">${{escapeHtml((result.acceptance_summary || {{}}).overall_status || "-")}}</span></div>
          <div class="metric"><span class="metric-label">IA Soft</span><span class="metric-value">${{escapeHtml(aiRuntime.available ? `${{aiRuntime.provider || "activa"}} / manual:${{aiRuntime.manual_mode ? "si" : "no"}} / auto:${{aiRuntime.auto_mode ? "si" : "no"}}` : "apagada")}}</span></div>
        </section>
        ${{moduleChips}}
        <div class="stage-stack">
          ${{contextModule}}
          ${{detectionModule}}
          ${{extractionModule}}
          ${{normalizationModule}}
          ${{budgetStudyModule}}
          ${{aiModule}}
        </div>
      `;
    }}

    function renderBatchSummary(payload) {{
      const batch = payload.batch_summary || {{}};
      const results = payload.results || [];
      const errors = payload.errors || [];
      const aiRuntime = payload.ai_runtime || {{}};

      const batchRows = results.map((result, index) => `
        <tr>
          <td>${{escapeHtml(index + 1)}}</td>
          <td>${{escapeHtml(result.uploaded_file_name || result.file_name || "-")}}</td>
          <td>${{escapeHtml(result.document_type || "excel")}}</td>
          <td>${{renderBadge((result.acceptance_summary || {{}}).overall_status, (result.acceptance_summary || {{}}).overall_status || "-")}}</td>
          <td>${{escapeHtml((result.processing_summary || {{}}).entities_extracted || 0)}}</td>
          <td>${{escapeHtml((result.processing_summary || {{}}).structured_rows_detected || 0)}}</td>
          <td>${{escapeHtml((result.processing_summary || {{}}).warnings_count || 0)}}</td>
          <td>${{escapeHtml(result.document_type === "pdf"
            ? `${{(result.processing_summary || {{}}).pages_processed || 0}} / ${{(result.processing_summary || {{}}).pages_total || 0}}`
            : `${{(result.processing_summary || {{}}).sheets_processed || 0}} / ${{(result.processing_summary || {{}}).sheets_total || 0}}`)}}</td>
        </tr>
      `).join("");

      const errorRows = errors.map((error) => `
        <tr>
          <td>${{escapeHtml(error.file_name)}}</td>
          <td>${{escapeHtml(error.error)}}</td>
        </tr>
      `).join("");

      const fileDetails = results.map((result, index) => `
        <details>
          <summary>${{escapeHtml(result.uploaded_file_name || result.file_name || `Archivo ${{index + 1}}`)}} Â· ${{escapeHtml(result.document_type || "excel")}} Â· ${{escapeHtml((result.acceptance_summary || {{}}).overall_status || "-")}}</summary>
          <div class="details-body">
            ${{renderSingleResult(result)}}
          </div>
        </details>
      `).join("");

      summaryRoot.innerHTML = `
        <section class="summary">
          <div class="metric"><span class="metric-label">Recibidos</span><span class="metric-value">${{escapeHtml(batch.files_received || 0)}}</span></div>
          <div class="metric"><span class="metric-label">Procesados</span><span class="metric-value">${{escapeHtml(batch.files_processed || 0)}}</span></div>
          <div class="metric"><span class="metric-label">Con error</span><span class="metric-value">${{escapeHtml(batch.files_failed || 0)}}</span></div>
          <div class="metric"><span class="metric-label">Accepted</span><span class="metric-value">${{escapeHtml(batch.accepted_files || 0)}}</span></div>
          <div class="metric"><span class="metric-label">Partial</span><span class="metric-value">${{escapeHtml(batch.partial_files || 0)}}</span></div>
          <div class="metric"><span class="metric-label">Rejected</span><span class="metric-value">${{escapeHtml(batch.rejected_files || 0)}}</span></div>
          <div class="metric"><span class="metric-label">Entidades</span><span class="metric-value">${{escapeHtml(batch.entities_extracted || 0)}}</span></div>
          <div class="metric"><span class="metric-label">Warnings</span><span class="metric-value">${{escapeHtml(batch.warnings_count || 0)}}</span></div>
          <div class="metric"><span class="metric-label">IA Soft</span><span class="metric-value">${{escapeHtml(aiRuntime.available ? `${{aiRuntime.provider || "activa"}} / manual:${{aiRuntime.manual_mode ? "si" : "no"}} / auto:${{aiRuntime.auto_mode ? "si" : "no"}}` : "apagada")}}</span></div>
        </section>
        <section>
          <h2 class="section-title">Resumen del lote</h2>
          ${{batchRows ? `
            <div class="table-shell">
              <table>
                <thead>
                  <tr>
                    <th>#</th>
                    <th>Archivo</th>
                    <th>Motor</th>
                    <th>Estado</th>
                    <th>Entidades</th>
                    <th>Filas estructurales</th>
                    <th>Warnings</th>
                    <th>Origen</th>
                  </tr>
                </thead>
                <tbody>${{batchRows}}</tbody>
              </table>
            </div>
            ${{renderScrollHint("Desliza horizontalmente si el resumen del lote supera el ancho visible.")}}
          ` : '<div class="empty">No hubo resultados procesados.</div>'}}
        </section>
        <section>
          <h2 class="section-title">Errores del lote</h2>
          ${{errorRows ? `
            <div class="table-shell">
              <table>
                <thead>
                  <tr>
                    <th>Archivo</th>
                    <th>Error</th>
                  </tr>
                </thead>
                <tbody>${{errorRows}}</tbody>
              </table>
            </div>
            ${{renderScrollHint("Desliza horizontalmente si no alcanzas a ver el detalle completo del error.")}}
          ` : '<div class="empty">Sin errores de carga o procesamiento.</div>'}}
        </section>
        <section>
          <h2 class="section-title">Detalle por archivo</h2>
          <div class="module-intro">Cada archivo se organiza por etapas para que puedas revisar el movimiento completo del pipeline: contexto, detección, extracción, normalización e IA/trazabilidad.</div>
          ${{fileDetails || '<div class="empty">No hay detalles para mostrar.</div>'}}
        </section>
      `;
      prepareLabTables(summaryRoot);
    }}
	    async function rerunWithPdfPolicy(policy) {{
	      pdfLabPolicyInput.value = policy;
	      await runCurrentBatch(policy, `Reevaluando lote con politica ${{policy}}...`);
	    }}
	    window.loadSavedResult = loadSavedResult;
	    window.rerunWithPdfPolicy = rerunWithPdfPolicy;
	    loadAiSettings();
	    loadNumberFormatSettings();
	    loadSavedResults();
	    loadLabPrecedents();
      prepareLabTables(document);
	  </script>
	</body>
	</html>"""

