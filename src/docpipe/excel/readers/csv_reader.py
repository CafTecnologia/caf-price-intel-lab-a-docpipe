from __future__ import annotations

import csv
from io import StringIO
from pathlib import Path

from docpipe.core.models import CellData, SheetData, WorkbookData


class CsvWorkbookReader:
    SUPPORTED_EXTENSIONS = {".csv"}

    def supports(self, file_path: Path) -> bool:
        return file_path.suffix.lower() in self.SUPPORTED_EXTENSIONS

    def read(self, file_path: Path) -> WorkbookData:
        raw_bytes = file_path.read_bytes()
        try:
            text = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw_bytes.decode("latin-1")
        sample = text[:1024] if text else ","
        try:
            dialect = csv.Sniffer().sniff(sample)
        except csv.Error:
            dialect = csv.excel
        reader = csv.reader(StringIO(text), dialect=dialect)
        rows: list[list[CellData]] = []
        for row_index, values in enumerate(reader, start=1):
            rows.append(
                [
                    CellData(row=row_index, column_index=col_index, value=value, hidden=False)
                    for col_index, value in enumerate(values, start=1)
                ]
            )
        stats = file_path.stat()
        sheet = SheetData(name=file_path.stem or "csv", index=0, rows=rows)
        return WorkbookData(
            file_name=file_path.name,
            file_path=str(file_path),
            extension=file_path.suffix.lower(),
            size_bytes=stats.st_size,
            sheets=[sheet],
        )
