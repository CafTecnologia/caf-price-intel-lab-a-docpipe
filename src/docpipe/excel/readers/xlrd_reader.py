from __future__ import annotations

from pathlib import Path

from docpipe.core.exceptions import UnsupportedFormatError
from docpipe.core.models import CellData, SheetData, WorkbookData


class XlrdWorkbookReader:
    SUPPORTED_EXTENSIONS = {".xls"}

    def supports(self, file_path: Path) -> bool:
        return file_path.suffix.lower() in self.SUPPORTED_EXTENSIONS

    def read(self, file_path: Path) -> WorkbookData:
        try:
            import xlrd
        except ImportError as exc:
            raise UnsupportedFormatError(
                "Reading .xls requires optional dependency xlrd. Install with .[xls]"
            ) from exc
        workbook = xlrd.open_workbook(file_path)
        sheets: list[SheetData] = []
        for sheet_index in range(workbook.nsheets):
            worksheet = workbook.sheet_by_index(sheet_index)
            rows: list[list[CellData]] = []
            for row_index in range(worksheet.nrows):
                row_cells = [
                    CellData(
                        row=row_index + 1,
                        column_index=col_index + 1,
                        value=worksheet.cell_value(row_index, col_index),
                        hidden=False,
                    )
                    for col_index in range(worksheet.ncols)
                ]
                rows.append(row_cells)
            sheets.append(SheetData(name=worksheet.name, index=sheet_index, rows=rows))
        stats = file_path.stat()
        return WorkbookData(
            file_name=file_path.name,
            file_path=str(file_path),
            extension=file_path.suffix.lower(),
            size_bytes=stats.st_size,
            sheets=sheets,
        )
