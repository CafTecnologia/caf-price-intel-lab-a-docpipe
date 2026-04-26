from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _slugify(value: str) -> str:
    normalized = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return normalized or "resultado"


class ResultStore:
    def __init__(self, root_dir: Path) -> None:
        self._root_dir = root_dir
        self._root_dir.mkdir(parents=True, exist_ok=True)

    def save(
        self,
        *,
        name: str,
        payload: dict[str, Any],
        normalized_payload: dict[str, Any] | None = None,
        benchmark_payload: dict[str, Any] | None = None,
        budget_study_payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        slug = _slugify(name)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        run_id = f"{timestamp}-{slug}"
        record = {
            "run_id": run_id,
            "name": name.strip() or "Resultado temporal",
            "saved_at": datetime.now(timezone.utc).isoformat(),
            "payload": payload,
            "normalized_payload": normalized_payload if isinstance(normalized_payload, dict) else None,
            "benchmark_payload": benchmark_payload if isinstance(benchmark_payload, dict) else None,
            "budget_study_payload": budget_study_payload if isinstance(budget_study_payload, dict) else None,
        }
        target = self._root_dir / f"{run_id}.json"
        target.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        return self._build_summary(record)

    def list_saved(self) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        for path in sorted(self._root_dir.glob("*.json"), reverse=True):
            record = json.loads(path.read_text(encoding="utf-8"))
            results.append(self._build_summary(record))
        return results

    def load(self, run_id: str) -> dict[str, Any]:
        path = self._root_dir / f"{run_id}.json"
        record = json.loads(path.read_text(encoding="utf-8"))
        return record

    def summarize(self, record: dict[str, Any]) -> dict[str, Any]:
        return self._build_summary(record)

    def _build_summary(self, record: dict[str, Any]) -> dict[str, Any]:
        payload = record.get("payload", {})
        results = payload.get("results", [])
        batch_summary = payload.get("batch_summary", {})
        if not results and payload.get("document_type") == "excel":
            results = [payload]
        file_names = [
            str(result.get("uploaded_file_name") or result.get("file_name") or "").strip()
            for result in results
            if str(result.get("uploaded_file_name") or result.get("file_name") or "").strip()
        ]
        return {
            "run_id": record["run_id"],
            "name": record.get("name", record["run_id"]),
            "saved_at": record.get("saved_at"),
            "files_processed": batch_summary.get("files_processed", len(results)),
            "entities_extracted": batch_summary.get(
                "entities_extracted",
                sum(result.get("processing_summary", {}).get("entities_extracted", 0) for result in results),
            ),
            "warnings_count": batch_summary.get(
                "warnings_count",
                sum(result.get("processing_summary", {}).get("warnings_count", 0) for result in results),
            ),
            "has_normalized_payload": isinstance(record.get("normalized_payload"), dict),
            "has_benchmark_payload": isinstance(record.get("benchmark_payload"), dict),
            "has_budget_study_payload": isinstance(record.get("budget_study_payload"), dict),
            "file_names": file_names,
        }
