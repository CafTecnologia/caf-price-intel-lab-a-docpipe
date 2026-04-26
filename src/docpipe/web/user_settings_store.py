from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from docpipe.normalization import DEFAULT_NUMBER_FORMAT


DEFAULT_USER_SETTINGS: dict[str, Any] = {
    "ai": {
        "ai_available": True,
        "ai_manual": False,
        "ai_auto": True,
        "ai_provider": "deepseek",
        "ai_api_key": "",
        "ai_model": "deepseek-chat",
        "ai_base_url": "https://api.deepseek.com",
    },
    "benchmark": {
        "provider": "gemini",
        "api_key": "",
        "model": "gemini-3-flash-preview",
        "base_url": "https://generativelanguage.googleapis.com",
        "country_focus": "Colombia",
        "alternate_countries": [],
        "allow_international_refs": False,
        "import_markup_percent": 30.0,
        "allow_marketplace": True,
        "minimum_compatibility": "equivalente",
        "confidence_threshold": 0.55,
        "ai_batch_size": 10,
        "target_sources_per_item": 3,
    },
    "pdf_rescue": {
        "enabled": False,
        "provider": "docling",
        "base_url": "http://127.0.0.1:5001",
        "api_key": "",
        "timeout_seconds": 120,
        "ocr_mode": "auto",
        "table_mode": "accurate",
    },
    "regional": {
        "country": "Colombia",
        "state": "Bogotá D.C.",
        "city": "Bogotá",
        "currency": "COP",
        "timezone": "America/Bogota",
        "language": "es",
        **DEFAULT_NUMBER_FORMAT,
    },
    "user": {
        "first_name": "",
        "last_name": "",
        "company": "",
        "email": "",
    },
}


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


class UserSettingsStore:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._path.parent.mkdir(parents=True, exist_ok=True)

    def load(self) -> dict[str, Any]:
        if not self._path.exists():
            return json.loads(json.dumps(DEFAULT_USER_SETTINGS))
        payload = json.loads(self._path.read_text(encoding="utf-8-sig"))
        return _deep_merge(DEFAULT_USER_SETTINGS, payload)

    def save(self, payload: dict[str, Any]) -> dict[str, Any]:
        current = self.load()
        merged = _deep_merge(current, payload)
        self._path.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
        return merged
