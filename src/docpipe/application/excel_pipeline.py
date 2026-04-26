from __future__ import annotations

from pathlib import Path

from docpipe.ai.contracts import AIProvider
from docpipe.ai.service import InferenceService
from docpipe.application.result_serializer import serialize_pipeline_result
from docpipe.core.config import PipelineConfig
from docpipe.core.logging import PipelineLogger
from docpipe.core.models import ColumnBinding, DetectedRegion, PipelineArtifacts, SheetSummary
from docpipe.core.usability import assess_region_usability
from docpipe.core.utils import compact_text, parse_number_like
from docpipe.excel.detection.sheet_selector import select_candidate_sheets
from docpipe.excel.detection.table_detector import detect_regions_with_diagnostics
from docpipe.excel.extraction.entity_extractor import EntityExtractor
from docpipe.excel.readers.factory import WorkbookReaderFactory
from docpipe.validation.validators import ValidationEngine


class ExcelDocumentPipeline:
    def __init__(
        self,
        config: PipelineConfig,
        reader_factory: WorkbookReaderFactory | None = None,
        entity_extractor: EntityExtractor | None = None,
        validation_engine: ValidationEngine | None = None,
        ai_provider: AIProvider | None = None,
        lab_policy: str = "deterministic_focused",
    ) -> None:
        self._config = config
        self._reader_factory = reader_factory or WorkbookReaderFactory()
        self._validation_engine = validation_engine or ValidationEngine()
        self._entity_extractor = entity_extractor or EntityExtractor(validation_engine=self._validation_engine)
        self._inference_service = InferenceService(config.ai_assist, provider=ai_provider)
        self._lab_policy = lab_policy

    def process(self, file_path: str | Path) -> dict:
        path = Path(file_path)
        logger = PipelineLogger()
        logger.info("ingestion", "Starting workbook processing", file_name=path.name)
        reader = self._reader_factory.get_reader(path)
        workbook = reader.read(path)
        logger.info("ingestion", "Workbook loaded", sheets_total=len(workbook.sheets), extension=workbook.extension)

        selected_sheets, skipped_warnings = select_candidate_sheets(workbook.sheets, self._config)
        selected_indexes = {sheet.index for sheet in selected_sheets}

        sheet_summaries: list[SheetSummary] = []
        global_warnings: list[str] = []
        extracted_entities = []
        structured_rows = []
        entity_counter = 1
        entity_configs_by_type = {entity.entity_type: entity for entity in self._config.entities}
        previous_usable_full_regions: dict[str, DetectedRegion] = {}

        for sheet in workbook.sheets:
            if sheet.index in skipped_warnings and sheet.index not in selected_indexes:
                warnings = skipped_warnings[sheet.index]
                global_warnings.extend(f"{sheet.name}: {warning}" for warning in warnings)
                logger.warning("sheet_selection", "Sheet skipped", sheet_name=sheet.name, warnings=warnings)
                sheet_summaries.append(
                    SheetSummary(
                        sheet_name=sheet.name,
                        sheet_index=sheet.index,
                        status="skipped",
                        warnings=warnings,
                    )
                )
                continue

            logger.info("region_detection", "Scanning sheet", sheet_name=sheet.name, sheet_index=sheet.index)
            regions, candidate_diagnostics = detect_regions_with_diagnostics(
                sheet,
                self._config.entities,
                inference_service=self._inference_service,
            )
            regions = self._apply_continuation_region_fallback(
                sheet=sheet,
                regions=regions,
                entity_configs_by_type=entity_configs_by_type,
                previous_usable_full_regions=previous_usable_full_regions,
            )
            if not regions:
                warning = "No table-like regions detected"
                global_warnings.append(f"{sheet.name}: {warning}")
                logger.warning("region_detection", warning, sheet_name=sheet.name, sheet_index=sheet.index)
                sheet_summaries.append(
                    SheetSummary(
                        sheet_name=sheet.name,
                        sheet_index=sheet.index,
                        status="processed",
                        candidate_regions=candidate_diagnostics,
                        warnings=[warning],
                    )
                )
                continue

            region_payloads = []
            sheet_warnings: list[str] = []
            for region in regions:
                if region.usability.classification == "not_usable":
                    logger.warning(
                        "region_detection",
                        "Detected region classified as not usable",
                        sheet_name=sheet.name,
                        range=region.range,
                        reasons=region.usability.reasons,
                    )
                elif region.usability.classification == "usable_partial":
                    logger.warning(
                        "region_detection",
                        "Detected region classified as usable partial",
                        sheet_name=sheet.name,
                        range=region.range,
                        reasons=region.usability.reasons,
                    )
                logger.info(
                    "region_detection",
                    "Region detected",
                    sheet_name=sheet.name,
                    range=region.range,
                    entity_type=region.entity_type,
                    confidence=region.confidence,
                )
                region_payloads.append(
                    {
                        "range": region.range,
                        "region_type": "table",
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
                        "ai_assist": {
                            "used": bool(region.ai_provider),
                            "provider": region.ai_provider,
                            "mode": region.ai_mode,
                            "notes": region.ai_notes,
                            "decisions": region.ai_decisions,
                        },
                    }
                )
                sheet_warnings.extend(region.warnings)
                entity_config = entity_configs_by_type[region.entity_type]
                entities, region_structured_rows = self._entity_extractor.extract(
                    sheet=sheet,
                    region=region,
                    entity_config=entity_config,
                    start_index=entity_counter,
                )
                extracted_entities.extend(entities)
                structured_rows.extend(region_structured_rows)
                entity_counter += len(entities)
                logger.info(
                    "extraction",
                    "Entities extracted from region",
                    sheet_name=sheet.name,
                    range=region.range,
                    entities=len(entities),
                    classification=region.usability.classification,
                )
                if region.usability.classification == "usable_full":
                    previous_usable_full_regions[region.entity_type] = region
            if regions and all(region.usability.classification == "not_usable" for region in regions):
                global_warnings.append(f"{sheet.name}: only non-usable regions were detected")
            sheet_summaries.append(
                SheetSummary(
                    sheet_name=sheet.name,
                    sheet_index=sheet.index,
                    status="processed",
                    detected_regions=region_payloads,
                    candidate_regions=candidate_diagnostics,
                    warnings=sheet_warnings,
                )
            )

        self._validation_engine.annotate_duplicates(extracted_entities, entity_configs_by_type)
        logger.info("serialization", "Serializing final RAW payload", entities=len(extracted_entities))
        artifacts = PipelineArtifacts(
            workbook=workbook,
            sheet_summaries=sheet_summaries,
            extracted_entities=extracted_entities,
            structured_rows=structured_rows,
            global_warnings=global_warnings,
            processing_log=logger.events,
        )
        return serialize_pipeline_result(artifacts)

    def _apply_continuation_region_fallback(
        self,
        sheet,
        regions: list[DetectedRegion],
        entity_configs_by_type,
        previous_usable_full_regions: dict[str, DetectedRegion],
    ) -> list[DetectedRegion]:
        regions_by_entity = {region.entity_type: region for region in regions if region.usability.classification == "usable_full"}
        updated_regions = list(regions)
        for entity_type, previous_region in previous_usable_full_regions.items():
            if entity_type in regions_by_entity:
                continue
            entity_config = entity_configs_by_type[entity_type]
            continuation_region = _build_continuation_region(sheet, entity_config, previous_region)
            if continuation_region is None:
                continue
            updated_regions = [region for region in updated_regions if region.entity_type != entity_type]
            updated_regions.append(continuation_region)
        return sorted(updated_regions, key=lambda region: (region.start_row, region.start_col))


def _build_continuation_region(sheet, entity_config, previous_region: DetectedRegion) -> DetectedRegion | None:
    if not sheet.rows or previous_region.usability.classification != "usable_full":
        return None

    description_binding = _find_binding(previous_region.columns, "descripcion")
    if description_binding is None:
        return None
    economic_bindings = [binding for binding in previous_region.columns if entity_config.fields[binding.field_name].role == "economic"]
    if not economic_bindings:
        return None
    if not _looks_like_continuation_sheet(sheet, description_binding, economic_bindings, previous_region.columns):
        return None

    end_row = _find_continuation_region_end(sheet, previous_region.columns, entity_config.max_blank_rows)
    if end_row < 1:
        return None

    available_fields = {binding.field_name for binding in previous_region.columns}
    usability = assess_region_usability(entity_config, available_fields)
    warnings = [
        "Continuation sheet detected: reused previous sheet bindings because headers were not repeated",
        *previous_region.warnings,
    ]
    return DetectedRegion(
        sheet_name=sheet.name,
        sheet_index=sheet.index,
        entity_type=previous_region.entity_type,
        start_row=1,
        end_row=end_row,
        start_col=min(binding.column_index for binding in previous_region.columns),
        end_col=max(binding.column_index for binding in previous_region.columns),
        header_row=0,
        confidence=max(previous_region.confidence - 0.08, 0.72),
        columns=_clone_bindings(previous_region.columns),
        usability=usability,
        warnings=warnings,
        ai_provider=previous_region.ai_provider,
        ai_mode=previous_region.ai_mode,
        ai_notes=list(previous_region.ai_notes),
        ai_decisions=list(previous_region.ai_decisions),
    )


def _find_binding(bindings: list[ColumnBinding], field_name: str) -> ColumnBinding | None:
    for binding in bindings:
        if binding.field_name == field_name:
            return binding
    return None


def _clone_bindings(bindings: list[ColumnBinding]) -> list[ColumnBinding]:
    return [
        ColumnBinding(
            field_name=binding.field_name,
            column_index=binding.column_index,
            header_text=binding.header_text,
            confidence=binding.confidence,
            matched_alias=binding.matched_alias,
        )
        for binding in bindings
    ]


def _looks_like_continuation_sheet(sheet, description_binding: ColumnBinding, economic_bindings: list[ColumnBinding], bindings: list[ColumnBinding]) -> bool:
    sample_rows = min(len(sheet.rows), 3)
    supporting_bindings = [
        binding for binding in bindings if binding.field_name in {"numero_item", "cantidad", "unidad"}
    ]
    matching_rows = 0
    for row_number in range(1, sample_rows + 1):
        row_cells = sheet.rows[row_number - 1]
        description_text = compact_text(_cell_value(row_cells, description_binding.column_index))
        if not description_text:
            continue
        has_economic_value = any(
            parse_number_like(_cell_value(row_cells, binding.column_index)) is not None for binding in economic_bindings
        )
        if not has_economic_value:
            continue
        has_supporting_signal = any(_binding_has_data(row_cells, binding) for binding in supporting_bindings)
        if has_supporting_signal:
            matching_rows += 1
    return matching_rows > 0


def _binding_has_data(row_cells, binding: ColumnBinding) -> bool:
    value = _cell_value(row_cells, binding.column_index)
    if binding.field_name == "unidad":
        return bool(compact_text(value))
    return parse_number_like(value) is not None or bool(compact_text(value))


def _cell_value(row_cells, column_index: int):
    if column_index - 1 >= len(row_cells):
        return None
    return row_cells[column_index - 1].value


def _find_continuation_region_end(sheet, bindings: list[ColumnBinding], max_blank_rows: int) -> int:
    relevant_columns = {binding.column_index for binding in bindings}
    blank_streak = 0
    last_data_row = 0
    for row_number in range(1, len(sheet.rows) + 1):
        row_cells = sheet.rows[row_number - 1]
        values = [_cell_value(row_cells, column_index) for column_index in relevant_columns]
        has_data = any(compact_text(value) for value in values)
        if has_data:
            last_data_row = row_number
            blank_streak = 0
            continue
        blank_streak += 1
        if blank_streak > max_blank_rows:
            break
    return last_data_row
