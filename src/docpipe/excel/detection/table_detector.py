from __future__ import annotations

from docpipe.ai.service import InferenceService
from docpipe.core.config import EntityConfig
from docpipe.core.models import CellData, DetectedRegion, SheetData
from docpipe.core.usability import assess_region_usability
from docpipe.core.utils import compact_text, parse_number_like
from docpipe.excel.extraction.header_mapper import map_headers


def detect_regions(
    sheet: SheetData,
    entity_configs: tuple[EntityConfig, ...],
    inference_service: InferenceService | None = None,
) -> list[DetectedRegion]:
    regions, _ = detect_regions_with_diagnostics(
        sheet,
        entity_configs,
        inference_service=inference_service,
    )
    return regions


def detect_regions_with_diagnostics(
    sheet: SheetData,
    entity_configs: tuple[EntityConfig, ...],
    inference_service: InferenceService | None = None,
) -> tuple[list[DetectedRegion], list[dict[str, object]]]:
    regions: list[DetectedRegion] = []
    diagnostics: list[dict[str, object]] = []
    row_pointer = 1
    total_rows = len(sheet.rows)
    while row_pointer <= total_rows:
        best_candidate: DetectedRegion | None = None
        best_reason = ""
        for entity_config in entity_configs:
            for header_cells, header_context_rows, header_row_end in _build_header_variants(sheet, row_pointer):
                mapping = map_headers(
                    row_cells=header_cells,
                    entity_config=entity_config,
                    sheet_name=sheet.name,
                    inference_service=inference_service,
                    header_context_rows=header_context_rows,
                )
                if mapping.matched_fields == 0:
                    diagnostics.append(
                        _candidate_diagnostic(
                            sheet=sheet,
                            entity_type=entity_config.entity_type,
                            row_pointer=row_pointer,
                            header_row_end=header_row_end,
                            header_cells=header_cells,
                            mapping=mapping,
                            selected=False,
                            rejection_reason="Sin campos mapeados",
                        )
                    )
                    continue
                if "descripcion" in entity_config.fields and "descripcion" not in mapping.bindings:
                    diagnostics.append(
                        _candidate_diagnostic(
                            sheet=sheet,
                            entity_type=entity_config.entity_type,
                            row_pointer=row_pointer,
                            header_row_end=header_row_end,
                            header_cells=header_cells,
                            mapping=mapping,
                            selected=False,
                            rejection_reason="No se encontró una columna de descripción confiable",
                        )
                    )
                    continue
                usability = assess_region_usability(entity_config, set(mapping.bindings))
                if usability.classification == "usable_full" and mapping.matched_fields < entity_config.header_min_matches:
                    diagnostics.append(
                        _candidate_diagnostic(
                            sheet=sheet,
                            entity_type=entity_config.entity_type,
                            row_pointer=row_pointer,
                            header_row_end=header_row_end,
                            header_cells=header_cells,
                            mapping=mapping,
                            classification=usability.classification,
                            selected=False,
                            rejection_reason="No alcanzó el mínimo de campos requeridos para una tabla usable_full",
                        )
                    )
                    continue
                admin_reason = _administrative_block_reason(header_cells, mapping.bindings)
                if admin_reason and not _has_economic_binding(entity_config, mapping.bindings):
                    diagnostics.append(
                        _candidate_diagnostic(
                            sheet=sheet,
                            entity_type=entity_config.entity_type,
                            row_pointer=row_pointer,
                            header_row_end=header_row_end,
                            header_cells=header_cells,
                            mapping=mapping,
                            classification=usability.classification,
                            selected=False,
                            rejection_reason=admin_reason,
                        )
                    )
                    continue
                data_start = header_row_end + 1
                data_end = _find_region_end(
                    sheet=sheet,
                    start_row=data_start,
                    bindings=list(mapping.bindings.values()),
                    max_blank_rows=entity_config.max_blank_rows,
                )
                if data_end < data_start:
                    diagnostics.append(
                        _candidate_diagnostic(
                            sheet=sheet,
                            entity_type=entity_config.entity_type,
                            row_pointer=row_pointer,
                            header_row_end=header_row_end,
                            header_cells=header_cells,
                            mapping=mapping,
                            classification=usability.classification,
                            selected=False,
                            rejection_reason="No se detectaron filas de datos después del encabezado",
                        )
                    )
                    continue
                columns = list(mapping.bindings.values())
                warnings = mapping.warnings + usability.reasons + (mapping.ai_notes or [])
                if header_row_end > row_pointer:
                    warnings = ["Multi-row header consolidated for detection"] + warnings
                candidate = DetectedRegion(
                    sheet_name=sheet.name,
                    sheet_index=sheet.index,
                    entity_type=entity_config.entity_type,
                    start_row=row_pointer,
                    end_row=data_end,
                    start_col=min(binding.column_index for binding in columns),
                    end_col=max(binding.column_index for binding in columns),
                    header_row=header_row_end,
                    confidence=mapping.average_confidence,
                    columns=columns,
                    usability=usability,
                    warnings=warnings,
                    ai_provider=mapping.ai_provider,
                    ai_mode=mapping.ai_mode,
                    ai_notes=list(mapping.ai_notes or []),
                    ai_decisions=list(mapping.ai_decisions or []),
                )
                candidate_reason = _selection_reason(candidate)
                if (
                    best_candidate is None
                    or _region_priority(candidate) > _region_priority(best_candidate)
                ):
                    if best_candidate is not None:
                        diagnostics.append(
                            _candidate_diagnostic(
                                sheet=sheet,
                                entity_type=best_candidate.entity_type,
                                row_pointer=best_candidate.start_row,
                                header_row_end=best_candidate.header_row,
                                header_cells=header_cells,
                                mapping=_mapping_from_region(best_candidate),
                                classification=best_candidate.usability.classification,
                                selected=False,
                                data_end=best_candidate.end_row,
                                rejection_reason="Descartado por otro candidato con mejor señal económica/estructural",
                            )
                        )
                    best_candidate = candidate
                    best_reason = candidate_reason
                else:
                    diagnostics.append(
                        _candidate_diagnostic(
                            sheet=sheet,
                            entity_type=entity_config.entity_type,
                            row_pointer=row_pointer,
                            header_row_end=header_row_end,
                            header_cells=header_cells,
                            mapping=mapping,
                            classification=usability.classification,
                            selected=False,
                            data_end=data_end,
                            rejection_reason="Había otro candidato con mejor prioridad estructural",
                        )
                    )
        if best_candidate is not None:
            regions.append(best_candidate)
            diagnostics.append(
                _candidate_diagnostic(
                    sheet=sheet,
                    entity_type=best_candidate.entity_type,
                    row_pointer=best_candidate.start_row,
                    header_row_end=best_candidate.header_row,
                    header_cells=sheet.rows[best_candidate.header_row - 1] if best_candidate.header_row > 0 else [],
                    mapping=_mapping_from_region(best_candidate),
                    classification=best_candidate.usability.classification,
                    selected=True,
                    data_end=best_candidate.end_row,
                    rejection_reason=best_reason,
                )
            )
            row_pointer = best_candidate.end_row + 1
        else:
            row_pointer += 1
    return regions, diagnostics


def _build_header_context_rows(sheet: SheetData, row_pointer: int, header_row_end: int | None = None) -> list[list[str]]:
    end_row = header_row_end or row_pointer
    start_row = max(1, row_pointer - 2)
    context_rows: list[list[str]] = []
    for row_number in range(start_row, end_row + 1):
        row_cells = sheet.rows[row_number - 1]
        context_rows.append([str(cell.value or "") for cell in row_cells if not cell.hidden])
    return context_rows


def _build_header_variants(sheet: SheetData, row_pointer: int) -> list[tuple[list[CellData], list[list[str]], int]]:
    current_row = sheet.rows[row_pointer - 1]
    variants: list[tuple[list[CellData], list[list[str]], int]] = [
        (current_row, _build_header_context_rows(sheet, row_pointer, row_pointer), row_pointer)
    ]
    if row_pointer >= len(sheet.rows):
        return variants
    if not any(compact_text(cell.value) for cell in current_row if not cell.hidden):
        return variants

    combined_cells = list(current_row)
    max_header_end = min(len(sheet.rows), row_pointer + 2)
    for header_row_end in range(row_pointer + 1, max_header_end + 1):
        next_row = sheet.rows[header_row_end - 1]
        if not any(compact_text(cell.value) for cell in next_row if not cell.hidden):
            break
        if not _looks_like_multirow_header(combined_cells, next_row):
            break
        combined_cells = _merge_header_rows(combined_cells, next_row)
        variants.append(
            (
                combined_cells,
                _build_header_context_rows(sheet, row_pointer, header_row_end),
                header_row_end,
            )
        )
    return variants


def _merge_header_rows(top_row: list[CellData], bottom_row: list[CellData]) -> list[CellData]:
    merged_cells: list[CellData] = []
    width = max(len(top_row), len(bottom_row))
    for index in range(width):
        current_cell = top_row[index] if index < len(top_row) else CellData(row=bottom_row[index].row, column_index=bottom_row[index].column_index, value="")
        next_cell = bottom_row[index] if index < len(bottom_row) else CellData(row=current_cell.row, column_index=current_cell.column_index, value="")
        top_value = compact_text(current_cell.value)
        bottom_value = compact_text(next_cell.value)
        if top_value and bottom_value and top_value.lower() == bottom_value.lower():
            merged_value = top_value
        elif top_value and bottom_value and len(top_value.split()) == 1 and len(bottom_value.split()) >= 2:
            merged_value = bottom_value
        else:
            merged_value = " ".join(part for part in [top_value, bottom_value] if part).strip()
        merged_cells.append(
            CellData(
                row=current_cell.row,
                column_index=current_cell.column_index,
                value=merged_value,
                hidden=current_cell.hidden and next_cell.hidden,
            )
        )
    return merged_cells


def _looks_like_multirow_header(current_row: list[CellData], next_row: list[CellData]) -> bool:
    current_values = [compact_text(cell.value) for cell in current_row if not cell.hidden and compact_text(cell.value)]
    next_values = [compact_text(cell.value) for cell in next_row if not cell.hidden and compact_text(cell.value)]
    if len(current_values) < 2 or len(next_values) < 2:
        return False

    next_numeric_count = sum(1 for value in next_values if parse_number_like(value) is not None)
    if next_numeric_count > 0:
        return False

    next_textual_count = sum(1 for value in next_values if parse_number_like(value) is None)
    return next_textual_count >= max(2, len(next_values) // 2)


def _find_region_end(
    sheet: SheetData,
    start_row: int,
    bindings: list,
    max_blank_rows: int,
) -> int:
    relevant_columns = {binding.column_index for binding in bindings}
    blank_streak = 0
    last_data_row = start_row - 1
    for row_number in range(start_row, len(sheet.rows) + 1):
        row_cells = sheet.rows[row_number - 1]
        values = [cell.value for cell in row_cells if cell.column_index in relevant_columns]
        has_data = any(compact_text(value) for value in values)
        if has_data:
            last_data_row = row_number
            blank_streak = 0
            continue
        blank_streak += 1
        if blank_streak > max_blank_rows:
            break
    return last_data_row


def _candidate_diagnostic(
    *,
    sheet: SheetData,
    entity_type: str,
    row_pointer: int,
    header_row_end: int,
    header_cells: list[CellData],
    mapping,
    selected: bool,
    rejection_reason: str,
    classification: str | None = None,
    data_end: int | None = None,
) -> dict[str, object]:
    start_col = min((binding.column_index for binding in mapping.bindings.values()), default=1)
    end_col = max((binding.column_index for binding in mapping.bindings.values()), default=max(len(header_cells), 1))
    end_row = data_end if data_end and data_end >= header_row_end else header_row_end
    return {
        "sheet_name": sheet.name,
        "sheet_index": sheet.index,
        "entity_type": entity_type,
        "header_row": header_row_end,
        "range": f"{_col_letter(start_col)}{row_pointer}:{_col_letter(end_col)}{end_row}",
        "matched_fields": sorted(mapping.bindings.keys()),
        "classification": classification or "unclassified",
        "confidence": round(mapping.average_confidence, 4),
        "selected": selected,
        "reason": rejection_reason,
        "header_preview": [compact_text(cell.value) for cell in header_cells if not cell.hidden and compact_text(cell.value)][:8],
    }


def _has_economic_binding(entity_config: EntityConfig, bindings: dict[str, ColumnBinding]) -> bool:
    return any(
        field_name in bindings and field.role == "economic"
        for field_name, field in entity_config.fields.items()
    )


def _administrative_block_reason(header_cells: list[CellData], bindings: dict[str, ColumnBinding]) -> str | None:
    preview = " ".join(compact_text(cell.value).lower() for cell in header_cells if not cell.hidden and compact_text(cell.value))
    if not preview:
        return None
    admin_signals = (
        "identificacion",
        "identificación",
        "nit",
        "oferente",
        "proponente",
        "firma",
        "firmas",
        "juridic",
        "jurídic",
        "representante legal",
    )
    if any(signal in preview for signal in admin_signals):
        if set(bindings.keys()) <= {"descripcion", "ficha_tecnica", "numero_item"}:
            return "Bloque administrativo descartado por señales de identificación/oferente/firma"
    return None


def _region_priority(region: DetectedRegion) -> tuple[int, int, int, float]:
    classification_rank = {
        "usable_full": 3,
        "usable_partial": 2,
        "not_usable": 1,
    }.get(region.usability.classification, 0)
    economic_fields = sum(1 for binding in region.columns if binding.field_name in {"precio_unitario", "valor_total", "precio_referencia"})
    support_fields = sum(1 for binding in region.columns if binding.field_name in {"descripcion", "cantidad", "unidad", "numero_item"})
    return (classification_rank, economic_fields, support_fields, region.confidence)


def _selection_reason(region: DetectedRegion) -> str:
    if region.usability.classification == "usable_full":
        return "Candidato elegido por mejor señal económica y estructura de ítems"
    if region.usability.classification == "usable_partial":
        return "Candidato elegido como mejor hipótesis disponible, pero requiere revisión"
    return "Candidato elegido por descarte"


def _mapping_from_region(region: DetectedRegion):
    class _Tmp:
        def __init__(self, bindings, average_confidence):
            self.bindings = bindings
            self.average_confidence = average_confidence
    return _Tmp(
        bindings={binding.field_name: binding for binding in region.columns},
        average_confidence=region.confidence,
    )


def _col_letter(index: int) -> str:
    result = ""
    current = max(index, 1)
    while current:
        current, remainder = divmod(current - 1, 26)
        result = chr(65 + remainder) + result
    return result
