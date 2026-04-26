from __future__ import annotations

from pathlib import Path

from openpyxl import load_workbook

from docpipe.core.models import CellData, SheetData, WorkbookData
from docpipe.core.utils import column_index_to_letter


class OpenpyxlWorkbookReader:
    SUPPORTED_EXTENSIONS = {".xlsx", ".xlsm", ".xltx", ".xltm"}

    def supports(self, file_path: Path) -> bool:
        return file_path.suffix.lower() in self.SUPPORTED_EXTENSIONS

    def read(self, file_path: Path) -> WorkbookData:
        workbook = load_workbook(file_path, data_only=True)
        sheets: list[SheetData] = []
        for sheet_index, worksheet in enumerate(workbook.worksheets):
            merged_map: dict[tuple[int, int], object] = {}
            merged_ranges = [str(merged_range) for merged_range in worksheet.merged_cells.ranges]
            for merged_range in worksheet.merged_cells.ranges:
                min_col, min_row, max_col, max_row = merged_range.bounds
                top_left = worksheet.cell(min_row, min_col).value
                for row in range(min_row, max_row + 1):
                    for col in range(min_col, max_col + 1):
                        merged_map[(row, col)] = top_left
            rows: list[list[CellData]] = []
            for row_index in range(1, worksheet.max_row + 1):
                row_hidden = bool(worksheet.row_dimensions[row_index].hidden)
                row_cells: list[CellData] = []
                for col_index in range(1, worksheet.max_column + 1):
                    column_letter = column_index_to_letter(col_index)
                    column_hidden = bool(worksheet.column_dimensions[column_letter].hidden)
                    value = worksheet.cell(row_index, col_index).value
                    if value is None and (row_index, col_index) in merged_map:
                        value = merged_map[(row_index, col_index)]
                    row_cells.append(
                        CellData(
                            row=row_index,
                            column_index=col_index,
                            value=value,
                            hidden=row_hidden or column_hidden,
                        )
                    )
                rows.append(row_cells)
            sheets.append(
                SheetData(
                    name=worksheet.title,
                    index=sheet_index,
                    rows=rows,
                    merged_ranges=merged_ranges,
                )
            )
        stats = file_path.stat()
        return WorkbookData(
            file_name=file_path.name,
            file_path=str(file_path),
            extension=file_path.suffix.lower(),
            size_bytes=stats.st_size,
            sheets=sheets,
        )
