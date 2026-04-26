from __future__ import annotations

import json
from pathlib import Path
from typing import Any


DEFAULT_AI_SETTINGS: dict[str, Any] = {
    "ai_available": True,
    "ai_manual": False,
    "ai_auto": True,
    "ai_provider": "deepseek",
    "ai_api_key": "",
    "ai_model": "deepseek-chat",
    "ai_base_url": "https://api.deepseek.com",
    "pdf_rescue": {
        "enabled": False,
        "provider": "docling",
        "base_url": "http://127.0.0.1:5001",
        "api_key": "",
        "timeout_seconds": 120,
        "ocr_mode": "auto",
        "table_mode": "accurate",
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


class AISettingsStore:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._path.parent.mkdir(parents=True, exist_ok=True)

    def load(self) -> dict[str, Any]:
        if not self._path.exists():
            return dict(DEFAULT_AI_SETTINGS)
        payload = json.loads(self._path.read_text(encoding="utf-8-sig"))
        return _deep_merge(DEFAULT_AI_SETTINGS, payload)

    def save(self, payload: dict[str, Any]) -> dict[str, Any]:
        current = self.load()
        merged = _deep_merge(current, payload)
        self._path.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
        return merged
