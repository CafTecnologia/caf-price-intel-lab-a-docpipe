from __future__ import annotations

from pathlib import Path
from typing import Protocol

from .models import WorkbookData


class WorkbookReader(Protocol):
    def supports(self, file_path: Path) -> bool:
        ...

    def read(self, file_path: Path) -> WorkbookData:
        ...
