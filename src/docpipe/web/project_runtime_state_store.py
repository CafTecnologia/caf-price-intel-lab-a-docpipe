from __future__ import annotations

import json
import threading
import time
from uuid import uuid4
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _default_state(project_id: str) -> dict[str, Any]:
    return {
        "project_id": project_id,
        "updated_at": None,
        "batch_payload": None,
        "normalized_payload": None,
        "benchmark_payload": None,
        "budget_payload": None,
        "processing": None,
        "benchmark_settings": None,
        "module_settings": {
            "extraction": True,
            "normalization": True,
            "benchmark": True,
            "budget": True,
        },
        "benchmark_job_token": None,
        "benchmark_cancel_requested": False,
        "review_notes": {
            "general": "",
            "source": "",
            "extraction": "",
            "normalization": "",
            "benchmark": "",
            "budget": "",
        },
    }


class ProjectRuntimeStateStore:
    def __init__(self, root_dir: Path) -> None:
        self._root_dir = root_dir
        self._root_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def load(self, project_id: str) -> dict[str, Any]:
        path = self._root_dir / f"{project_id}.json"
        if not path.exists():
            return _default_state(project_id)
        last_error: json.JSONDecodeError | None = None
        last_permission_error: OSError | None = None
        for _ in range(12):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                return {**_default_state(project_id), **data}
            except PermissionError as exc:
                last_permission_error = exc
                time.sleep(0.05)
            except OSError as exc:
                if getattr(exc, "winerror", None) in {5, 32}:
                    last_permission_error = exc
                    time.sleep(0.05)
                    continue
                raise
            except json.JSONDecodeError as exc:
                last_error = exc
                time.sleep(0.05)
        if last_error is not None:
            raise last_error
        if last_permission_error is not None:
            raise last_permission_error
        return _default_state(project_id)

    def save(self, project_id: str, state: dict[str, Any]) -> dict[str, Any]:
        record = {**_default_state(project_id), **state, "project_id": project_id, "updated_at": datetime.now(timezone.utc).isoformat()}
        path = self._root_dir / f"{project_id}.json"
        payload = json.dumps(record, ensure_ascii=False, indent=2)
        with self._lock:
            last_error: PermissionError | None = None
            for _ in range(5):
                tmp_path = path.with_name(f"{path.stem}.{uuid4().hex}.json.tmp")
                try:
                    tmp_path.write_text(payload, encoding="utf-8")
                    tmp_path.replace(path)
                    last_error = None
                    break
                except PermissionError as exc:
                    last_error = exc
                    tmp_path.unlink(missing_ok=True)
                    time.sleep(0.05)
            if last_error is not None:
                raise last_error
        return record

    def update(self, project_id: str, updates: dict[str, Any]) -> dict[str, Any]:
        current = self.load(project_id)
        current.update(updates)
        return self.save(project_id, current)

    def delete(self, project_id: str) -> None:
        path = self._root_dir / f"{project_id}.json"
        last_error: OSError | None = None
        for _ in range(12):
            try:
                path.unlink(missing_ok=True)
                return
            except PermissionError as exc:
                last_error = exc
                time.sleep(0.05)
            except OSError as exc:
                if getattr(exc, "winerror", None) in {5, 32}:
                    last_error = exc
                    time.sleep(0.05)
                    continue
                raise
        if last_error is not None:
            raise last_error

    def summarize(self, project_id: str) -> dict[str, Any]:
        state = self.load(project_id)
        benchmark_summary = (state.get("benchmark_payload") or {}).get("summary") or {}
        return {
            "processing": state.get("processing"),
            "benchmark_summary": {
                "processed_rows": benchmark_summary.get("processed_rows", 0),
                "rows_total": benchmark_summary.get("rows_total", 0),
                "rows_with_cost": benchmark_summary.get("rows_with_cost", 0),
                "pending_rows": benchmark_summary.get("pending_rows", 0),
            "progress": benchmark_summary.get("progress") or {},
        },
        "module_settings": state.get("module_settings") or _default_state(project_id).get("module_settings"),
        "has_batch": isinstance(state.get("batch_payload"), dict),
        "has_normalized": isinstance(state.get("normalized_payload"), dict),
        "has_benchmark": isinstance(state.get("benchmark_payload"), dict),
            "has_budget": isinstance(state.get("budget_payload"), dict),
            "updated_at": state.get("updated_at"),
        }
