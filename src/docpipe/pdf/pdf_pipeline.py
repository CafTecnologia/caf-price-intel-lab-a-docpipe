from __future__ import annotations

import json
import time
from pathlib import Path

from docpipe.ai.contracts import AIProvider
from docpipe.ai.service import InferenceService
from docpipe.core.config import PipelineConfig
from docpipe.core.logging import PipelineLogger
from docpipe.core.models import SheetSummary
from docpipe.excel.detection.table_detector import detect_regions
from docpipe.excel.extraction.entity_extractor import EntityExtractor
from docpipe.pdf.detection.section_detector import assign_sections_to_tables, detect_sections
from docpipe.pdf.detection.table_ranker import rank_table_candidate
from docpipe.pdf.extraction.clues import analyze_region_clues
from docpipe.pdf.extraction.linker import merge_complementary_entities, update_pdf_source_metadata
from docpipe.pdf.layout.page_layout import extract_table_candidates
from docpipe.pdf.readers.native_reader import NativePDFReader
from docpipe.pdf.reconstruction.table_reconstructor import build_synthetic_sheet, merge_multipage_candidates
from docpipe.pdf.result_serializer import serialize_pdf_pipeline_result
from docpipe.validation.validators import ValidationEngine


class PDFDocumentPipeline:
    def __init__(
        self,
        config: PipelineConfig,
        reader: NativePDFReader | None = None,
        entity_extractor: EntityExtractor | None = None,
        validation_engine: ValidationEngine | None = None,
        ai_provider: AIProvider | None = None,
        lab_policy: str = "deterministic_focused",
    ) -> None:
        self._config = config
        self._reader = reader or NativePDFReader()
        self._validation_engine = validation_engine or ValidationEngine()
        self._entity_extractor = entity_extractor or EntityExtractor(validation_engine=self._validation_engine)
        self._inference_service = InferenceService(config.ai_assist, provider=ai_provider)
        self._lab_policy = lab_policy

    def process(self, file_path: str | Path) -> dict:
        path = Path(file_path)
        started_at = time.perf_counter()
        logger = PipelineLogger()
        logger.info("pdf_ingestion", "Starting PDF processing", file_name=path.name)
        document = self._reader.read(path)
        logger.info("pdf_ingestion", "PDF loaded", pages_total=document.page_count, extension=document.extension)

        sections = detect_sections(document)
        logger.info("pdf_detection", "Section candidates detected", count=len(sections))
        target_pages = _select_focus_pages(document.page_count, sections, policy=self._lab_policy)
        logger.info("pdf_detection", "Focused page selection computed", pages=sorted(target_pages))

        raw_candidates = extract_table_candidates(path, target_pages=target_pages)
        logger.info("pdf_detection", "Raw table candidates detected", count=len(raw_candidates))
        candidates = assign_sections_to_tables(raw_candidates, sections)
        candidates = merge_multipage_candidates(candidates)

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
        extracted_entities = []
        structured_rows = []
        global_warnings: list[str] = []
        entity_counter = 1
        entity_configs_by_type = {entity.entity_type: entity for entity in self._config.entities}

        for candidate in candidates:
            bundle = build_synthetic_sheet(candidate)
            regions = detect_regions(bundle.sheet, self._config.entities, inference_service=self._inference_service)
            if not regions:
                candidate.rejection_reasons.append("No table-like regions detected after reconstruction")
                self._append_page_region(
                    page_summaries,
                    candidate,
                    classification="not_usable",
                    warnings=list(candidate.rejection_reasons),
                )
                continue

            best_region = sorted(
                regions,
                key=lambda item: (
                    item.usability.classification == "usable_full",
                    item.usability.classification == "usable_partial",
                    item.confidence,
                ),
                reverse=True,
            )[0]
            candidate.header_row_index = best_region.header_row
            candidate.matched_fields = [binding.field_name for binding in best_region.columns]
            candidate.score = rank_table_candidate(
                candidate,
                classification=best_region.usability.classification,
                matched_fields=candidate.matched_fields,
                row_count=len(candidate.rows),
            )
            extraction_clues = analyze_region_clues(
                candidate=candidate,
                region=best_region,
                bundle=bundle,
                document=document,
            )
            if (
                extraction_clues.get("signals")
                or extraction_clues.get("footer_totals")
                or extraction_clues.get("declared_totals")
            ):
                logger.info(
                    "pdf_clues",
                    "Detected structural clues for downstream normalization",
                    table_id=candidate.table_id,
                    signals=extraction_clues.get("signals", []),
                )
            for row_index in bundle.row_metadata:
                bundle.row_metadata[row_index]["extraction_clues"] = extraction_clues

            self._append_page_region(
                page_summaries,
                candidate,
                classification=best_region.usability.classification,
                warnings=list(best_region.warnings),
                region=best_region,
                extraction_clues=extraction_clues,
            )
            if best_region.usability.classification == "not_usable":
                continue
            if _should_skip_partial_region_extraction(best_region):
                candidate.rejection_reasons.append(
                    "Partial description-only table skipped to avoid expanding parameter rows as extracted items"
                )
                logger.info(
                    "pdf_extraction",
                    "Skipped partial table candidate without support fields",
                    table_id=candidate.table_id,
                    section=candidate.section_title,
                    matched_fields=candidate.matched_fields,
                )
                continue

            entities, region_structured_rows = self._entity_extractor.extract(
                sheet=bundle.sheet,
                region=best_region,
                entity_config=entity_configs_by_type[best_region.entity_type],
                start_index=entity_counter,
            )
            update_pdf_source_metadata(
                entities=entities,
                structured_rows=region_structured_rows,
                row_metadata=bundle.row_metadata,
            )
            extracted_entities.extend(entities)
            structured_rows.extend(region_structured_rows)
            entity_counter += len(entities)
            logger.info(
                "pdf_extraction",
                "Entities extracted from table candidate",
                table_id=candidate.table_id,
                section=candidate.section_title,
                entities=len(entities),
                classification=best_region.usability.classification,
            )

        if not extracted_entities:
            global_warnings.append("No se extrajeron ítems utilizables desde el PDF.")
        extracted_entities = merge_complementary_entities(extracted_entities)
        self._validation_engine.annotate_duplicates(extracted_entities, entity_configs_by_type)
        logger.info("pdf_serialization", "Serializing final PDF RAW payload", entities=len(extracted_entities))
        elapsed_seconds = time.perf_counter() - started_at
        return serialize_pdf_pipeline_result(
            document=document,
            page_summaries=page_summaries,
            sections=sections,
            extracted_entities=extracted_entities,
            structured_rows=structured_rows,
            global_warnings=global_warnings,
            processing_log=logger.events,
            lab_metrics={
                "policy": self._lab_policy,
                "processing_seconds": round(elapsed_seconds, 4),
                "pages_scanned": len(target_pages),
                "focus_pages": sorted(target_pages),
                "sections_detected": len(sections),
                "raw_table_candidates": len(raw_candidates),
                "merged_table_candidates": len(candidates),
                "ai_policy_available": bool(self._inference_service.provider_available),
                "ai_policy_mode": _policy_mode(self._lab_policy),
            },
        )

    def _append_page_region(
        self,
        page_summaries: list[SheetSummary],
        candidate,
        *,
        classification: str,
        warnings: list[str],
        region=None,
        extraction_clues: dict | None = None,
    ) -> None:
        page_summary = page_summaries[candidate.page_start - 1]
        ai_assist = {
            "used": bool(region and region.ai_provider),
            "provider": region.ai_provider if region else None,
            "mode": region.ai_mode if region else None,
            "notes": list(region.ai_notes) if region else [],
            "decisions": list(region.ai_decisions) if region else [],
        }
        payload = {
            "range": _bbox_to_text(candidate.bbox),
            "region_type": "pdf_table",
            "entity_type": "item",
            "confidence": round(candidate.score or (region.confidence if region else 0.0), 4),
            "classification": classification,
            "acceptance": region.usability.to_dict() if region else {
                "classification": classification,
                "has_description": classification != "not_usable",
                "has_economic_value": classification == "usable_full",
                "auto_accepted": classification == "usable_full",
                "reasons": warnings,
            },
            "header_row": candidate.header_row_index or 1,
            "columns": {
                binding.field_name: {
                    "column": binding.column_letter,
                    "header_text": binding.header_text,
                    "confidence": round(binding.confidence, 4),
                    "matched_alias": binding.matched_alias,
                }
                for binding in (region.columns if region else [])
            },
            "warnings": warnings,
            "section_title": candidate.section_title,
            "table_id": candidate.table_id,
            "source_pages": candidate.source_pages,
            "ai_assist": ai_assist,
            "extraction_clues": extraction_clues or {},
        }
        page_summary.detected_regions.append(payload)
        page_summary.warnings.extend(warnings)


def _bbox_to_text(bbox: tuple[float, float, float, float] | None) -> str:
    if bbox is None:
        return ""
    x0, y0, x1, y1 = bbox
    return json.dumps(
        {"x0": round(x0, 2), "y0": round(y0, 2), "x1": round(x1, 2), "y1": round(y1, 2)},
        ensure_ascii=False,
    )


def _select_focus_pages(page_count: int, sections, *, policy: str = "deterministic_focused") -> set[int]:
    normalized_policy = (policy or "deterministic_focused").strip().lower()
    if normalized_policy in {"deterministic_baseline", "ai_aggressive"}:
        return set(range(1, page_count + 1))
    if not sections:
        return set(range(1, page_count + 1))

    priority_tokens = (
        "analisis de precios",
        "análisis de precios",
        "estudio de mercado",
        "presupuesto oficial",
        "precio de referencia",
        "precio techo",
        "cotizacion",
        "cotización",
        "valor mercado",
        "valor estimado",
        "anexo tecnico",
        "anexo tÃ©cnico",
        "especificaciones tecnicas",
        "especificaciones tÃ©cnicas",
    )
    selected_by_token: dict[str, list[object]] = {}
    for section in sections:
        title = (section.title or "").strip().lower()
        matched_text = " ".join(section.matched_keywords).lower()
        tokens = [token for token in priority_tokens if token in title or token in matched_text]
        for token in tokens:
            bucket = selected_by_token.setdefault(token, [])
            if not any(getattr(existing, "page_number", 0) == getattr(section, "page_number", 0) for existing in bucket):
                bucket.append(section)

    chosen_sections = list(
        {
            (getattr(section, "page_number", 0), getattr(section, "section_id", "")): section
            for bucket in selected_by_token.values()
            for section in bucket
        }.values()
    )
    if not chosen_sections:
        chosen_sections = sections
    pages: set[int] = set()
    for section in chosen_sections:
        start = max(1, section.page_number)
        extra_window = 12 if normalized_policy in {"deterministic_focused", "ai_measured"} else 16
        end = min(page_count, section.page_number + extra_window)
        pages.update(range(start, end + 1))
    return pages or set(range(1, page_count + 1))


def _policy_mode(policy: str) -> str:
    normalized_policy = (policy or "").strip().lower()
    if normalized_policy == "ai_aggressive":
        return "ai_aggressive_ready"
    if normalized_policy == "ai_measured":
        return "ai_measured_ready"
    if normalized_policy == "deterministic_baseline":
        return "deterministic_baseline"
    return "deterministic_focused"


def _should_skip_partial_region_extraction(region) -> bool:
    if region.usability.classification != "usable_partial":
        return False
    bound_fields = {binding.field_name for binding in region.columns}
    support_fields = {"cantidad", "unidad", "numero_item", "numero_lote"} & bound_fields
    return not support_fields
