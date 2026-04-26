from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from docpipe.normalization import DEFAULT_NUMBER_FORMAT


class NumberFormatStore:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._path.parent.mkdir(parents=True, exist_ok=True)

    def load(self) -> dict[str, Any]:
        if not self._path.exists():
            return dict(DEFAULT_NUMBER_FORMAT)
        payload = json.loads(self._path.read_text(encoding="utf-8"))
        return {
            **DEFAULT_NUMBER_FORMAT,
            **payload,
        }

    def save(self, payload: dict[str, Any]) -> dict[str, Any]:
        current = self.load()
        merged = {
            **current,
            **payload,
        }
        self._path.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
        return merged
