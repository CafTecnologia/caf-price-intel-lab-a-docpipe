from __future__ import annotations

from docpipe.core.config import PipelineConfig
from docpipe.core.models import SheetData
from docpipe.core.utils import compact_text, normalize_text


def select_candidate_sheets(sheets: list[SheetData], config: PipelineConfig) -> tuple[list[SheetData], dict[int, list[str]]]:
    selected: list[SheetData] = []
    warnings: dict[int, list[str]] = {}
    include_patterns = tuple(normalize_text(value) for value in config.sheet_selection.include_patterns)
    exclude_patterns = tuple(normalize_text(value) for value in config.sheet_selection.exclude_patterns)
    for sheet in sheets:
        sheet_warnings: list[str] = []
        normalized_name = normalize_text(sheet.name)
        if exclude_patterns and any(pattern in normalized_name for pattern in exclude_patterns):
            sheet_warnings.append("Sheet excluded by name pattern")
        if include_patterns and not any(pattern in normalized_name for pattern in include_patterns):
            sheet_warnings.append("Sheet skipped because it does not match include patterns")
        non_empty_rows = sum(1 for row in sheet.rows if any(compact_text(cell.value) for cell in row))
        if non_empty_rows < config.sheet_selection.min_non_empty_rows:
            sheet_warnings.append("Sheet skipped because it does not contain enough non-empty rows")
        if sheet_warnings:
            warnings[sheet.index] = sheet_warnings
            continue
        selected.append(sheet)
    selected = _prefer_budget_source_sheets(selected, warnings)
    return selected, warnings


def _prefer_budget_source_sheets(selected: list[SheetData], warnings: dict[int, list[str]]) -> list[SheetData]:
    normalized_names = {sheet.index: normalize_text(sheet.name) for sheet in selected}
    has_budget_sheet = any("presupuesto" in name for name in normalized_names.values())
    if not has_budget_sheet:
        return selected

    prioritized: list[SheetData] = []
    for sheet in selected:
        normalized_name = normalized_names[sheet.index]
        if "utilidades" in normalized_name:
            warnings.setdefault(sheet.index, []).append(
                "Sheet skipped because workbook already contains a stronger presupuesto sheet"
            )
            continue
        if "oferta" in normalized_name and "presentar" in normalized_name:
            warnings.setdefault(sheet.index, []).append(
                "Sheet skipped because workbook already contains a stronger presupuesto sheet"
            )
            continue
        prioritized.append(sheet)
    return prioritized or selected
