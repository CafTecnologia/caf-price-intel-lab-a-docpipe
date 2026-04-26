from __future__ import annotations

from pathlib import Path

from docpipe.core.exceptions import UnsupportedFormatError
from docpipe.core.interfaces import WorkbookReader

from .csv_reader import CsvWorkbookReader
from .openpyxl_reader import OpenpyxlWorkbookReader
from .xlrd_reader import XlrdWorkbookReader


class WorkbookReaderFactory:
    def __init__(self, readers: list[WorkbookReader] | None = None) -> None:
        self._readers = readers or [
            OpenpyxlWorkbookReader(),
            CsvWorkbookReader(),
            XlrdWorkbookReader(),
        ]

    def get_reader(self, file_path: Path) -> WorkbookReader:
        for reader in self._readers:
            if reader.supports(file_path):
                return reader
        raise UnsupportedFormatError(f"No reader available for extension {file_path.suffix.lower()}")
