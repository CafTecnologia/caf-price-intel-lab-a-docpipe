from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
import shutil

from openpyxl.styles import Font, PatternFill
from openpyxl import Workbook, load_workbook
from openpyxl.utils import column_index_from_string, get_column_letter, range_boundaries
from openpyxl.worksheet.worksheet import Worksheet

from docpipe.core.utils import normalize_text


HEADER_ALIASES = {
    "item": "# Item",
    "descripcion detallada ficha tecnica": "Detalle",
    "unidad de medida": "U.M",
    "cantidades reales para iniciar el proceso despues del estudio de mercado": "Cant.",
    "prec total con iva": "Valor total",
}

Transformation = Callable[[Path, Path], Path]


def create_variant_with_offset(source: Path, target: Path, top_rows: int = 2, left_cols: int = 1) -> Path:
    source_workbook = load_workbook(source)
    target_workbook = Workbook()
    target_workbook.remove(target_workbook.active)

    for source_sheet in source_workbook.worksheets:
        target_sheet = target_workbook.create_sheet(source_sheet.title)

        for row in source_sheet.iter_rows():
            for cell in row:
                if cell.value is None:
                    continue
                target_sheet.cell(
                    row=cell.row + top_rows,
                    column=cell.column + left_cols,
                    value=cell.value,
                )

        for row_index, dimensions in source_sheet.row_dimensions.items():
            target_dimensions = target_sheet.row_dimensions[row_index + top_rows]
            target_dimensions.hidden = dimensions.hidden

        for column_letter, dimensions in source_sheet.column_dimensions.items():
            column_index = column_index_from_string(column_letter)
            shifted_letter = get_column_letter(column_index + left_cols)
            target_dimensions = target_sheet.column_dimensions[shifted_letter]
            target_dimensions.hidden = dimensions.hidden
            if dimensions.width is not None:
                target_dimensions.width = dimensions.width

        for merged_range in source_sheet.merged_cells.ranges:
            min_col, min_row, max_col, max_row = range_boundaries(str(merged_range))
            target_sheet.merge_cells(
                start_row=min_row + top_rows,
                start_column=min_col + left_cols,
                end_row=max_row + top_rows,
                end_column=max_col + left_cols,
            )

    if source_workbook.sheetnames:
        target_workbook.active = 0
    target_workbook.save(target)
    return target


def create_variant_with_irrelevant_sheet(source: Path, target: Path) -> Path:
    workbook = load_workbook(source)
    extra = workbook.create_sheet("Resumen irrelevante")
    extra["A1"] = "Este bloque no debe procesarse"
    extra["A2"] = "Proveedor"
    extra["B2"] = "NIT"
    extra["A3"] = "Demo SAS"
    extra["B3"] = "900123"
    workbook.save(target)
    return target


def create_variant_with_noise_rows(source: Path, target: Path) -> Path:
    workbook = load_workbook(source)
    sheet = workbook.active
    sheet.insert_rows(1, amount=3)
    sheet["A1"] = "COTIZACIONES"
    sheet["A2"] = "Proceso: compra laboratorio"
    sheet["A3"] = "Proveedor: varios"
    workbook.save(target)
    return target


def create_variant_with_header_aliases(source: Path, target: Path) -> Path:
    workbook = load_workbook(source)
    for sheet in workbook.worksheets:
        for cell in _iter_header_cells(sheet):
            normalized = normalize_text(cell.value)
            if normalized in HEADER_ALIASES:
                cell.value = HEADER_ALIASES[normalized]
    workbook.save(target)
    return target


def create_variant_with_header_case_changes(source: Path, target: Path) -> Path:
    workbook = load_workbook(source)
    for sheet in workbook.worksheets:
        for index, cell in enumerate(_iter_header_cells(sheet)):
            text = str(cell.value or "")
            cell.value = text.lower() if index % 2 == 0 else text.title()
    workbook.save(target)
    return target


def create_variant_with_visual_format_changes(source: Path, target: Path) -> Path:
    workbook = load_workbook(source)
    for sheet in workbook.worksheets:
        sheet.freeze_panes = "C3"
        for column_letter in ("A", "B", "C", "D", "E", "F", "G", "H"):
            sheet.column_dimensions[column_letter].width = 18
        for row_index in range(1, min(sheet.max_row, 5) + 1):
            sheet.row_dimensions[row_index].height = 26
        for cell in _iter_header_cells(sheet):
            cell.fill = PatternFill(fill_type="solid", fgColor="D9EAF7")
            cell.font = Font(bold=True, italic=False)
    workbook.save(target)
    return target


def create_variant_with_trailing_noise(source: Path, target: Path) -> Path:
    workbook = load_workbook(source)
    sheet = _find_primary_sheet(workbook)
    target_row = sheet.max_row + 2
    sheet.cell(target_row, 1, "SUBTOTAL")
    sheet.cell(target_row, 2, "Bloque administrativo")
    sheet.cell(target_row, 6, 999999)
    sheet.cell(target_row + 1, 1, "Observaciones")
    sheet.cell(target_row + 1, 2, "Texto narrativo no util")
    workbook.save(target)
    return target


def create_variant_with_interleaved_blank_rows(source: Path, target: Path, every: int = 10) -> Path:
    workbook = load_workbook(source)
    sheet = _find_primary_sheet(workbook)
    header_row = _find_header_row(sheet)
    inserted = 0
    row = header_row + 2
    while row <= sheet.max_row + inserted:
        sheet.insert_rows(row, amount=1)
        inserted += 1
        row += every + 1
    workbook.save(target)
    return target


def create_composite_variant(source: Path, target: Path, transformations: list[Transformation]) -> Path:
    if not transformations:
        shutil.copy2(source, target)
        return target

    workspace = target.parent / f"{target.stem}__steps"
    workspace.mkdir(parents=True, exist_ok=True)

    current = source
    for index, transformation in enumerate(transformations, start=1):
        step_target = target if index == len(transformations) else workspace / f"step_{index}.xlsx"
        current = transformation(current, step_target)
    return current


def _find_primary_sheet(workbook) -> Worksheet:
    best_sheet = workbook.worksheets[0]
    best_score = -1
    for sheet in workbook.worksheets:
        score = sum(1 for _ in _iter_header_cells(sheet))
        if score > best_score:
            best_score = score
            best_sheet = sheet
    return best_sheet


def _find_header_row(sheet: Worksheet) -> int:
    best_row = 1
    best_score = -1
    for row_index in range(1, sheet.max_row + 1):
        score = 0
        for column_index in range(1, sheet.max_column + 1):
            normalized = normalize_text(sheet.cell(row_index, column_index).value)
            if normalized in HEADER_ALIASES:
                score += 1
        if score > best_score:
            best_score = score
            best_row = row_index
    return best_row


def _iter_header_cells(sheet: Worksheet):
    header_row = _find_header_row(sheet)
    for column_index in range(1, sheet.max_column + 1):
        cell = sheet.cell(header_row, column_index)
        if normalize_text(cell.value) in HEADER_ALIASES:
            yield cell
