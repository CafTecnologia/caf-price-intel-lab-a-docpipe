from __future__ import annotations

import json
import re
import shutil
from uuid import uuid4
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _slugify(value: str) -> str:
    normalized = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return normalized or "proyecto"


class ProjectStore:
    def __init__(self, root_dir: Path) -> None:
        self._root_dir = root_dir
        self._root_dir.mkdir(parents=True, exist_ok=True)
        self._files_root = self._root_dir / "_source_files"
        self._files_root.mkdir(parents=True, exist_ok=True)

    def create(self, *, name: str = "", source_name: str = "") -> dict[str, Any]:
        clean_name = (name or "").strip()
        if not clean_name:
            clean_name = self._build_name_from_source(source_name)
        clean_name = self._make_unique_name(clean_name)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        project_id = f"{timestamp}-{_slugify(clean_name)}"
        record = {
            "project_id": project_id,
            "name": clean_name,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "status": "active",
            "source_files": [],
            "modules": {
                "extraction": {
                    "saved_run_ids": [],
                },
            },
        }
        self._write_record(record)
        return self._build_summary(record)

    def _build_name_from_source(self, source_name: str) -> str:
        stem = Path(source_name or "").stem.strip()
        return stem or "Proyecto sin nombre"

    def _make_unique_name(self, candidate: str) -> str:
        base = candidate.strip() or "Proyecto sin nombre"
        existing = {project.get("name", "").strip().casefold() for project in self.list_projects()}
        if base.casefold() not in existing:
            return base
        index = 2
        while True:
            option = f"{base} ({index})"
            if option.casefold() not in existing:
                return option
            index += 1

    def list_projects(self) -> list[dict[str, Any]]:
        projects: list[dict[str, Any]] = []
        for path in sorted(self._root_dir.glob("*.json"), reverse=True):
            record = json.loads(path.read_text(encoding="utf-8"))
            projects.append(self._build_summary(record))
        return projects

    def load(self, project_id: str) -> dict[str, Any]:
        path = self._root_dir / f"{project_id}.json"
        return json.loads(path.read_text(encoding="utf-8"))

    def delete(self, project_id: str) -> dict[str, Any]:
        record = self.load(project_id)
        path = self._root_dir / f"{project_id}.json"
        path.unlink(missing_ok=False)
        project_files_dir = self._project_files_dir(project_id)
        if project_files_dir.exists():
            try:
                shutil.rmtree(project_files_dir, ignore_errors=False)
            except OSError:
                # On Windows a recent file handle can briefly block directory removal.
                # The project record is already gone, so leave best-effort cleanup here
                # instead of failing the whole delete flow for the user.
                pass
        return self._build_summary(record)

    def attach_saved_run(self, *, project_id: str, run_id: str) -> dict[str, Any]:
        record = self.load(project_id)
        run_ids = list(record.get("modules", {}).get("extraction", {}).get("saved_run_ids", []))
        if run_id not in run_ids:
            run_ids.append(run_id)
        record["modules"]["extraction"]["saved_run_ids"] = run_ids
        record["updated_at"] = datetime.now(timezone.utc).isoformat()
        self._write_record(record)
        return self._build_summary(record)

    def save_source_files(self, *, project_id: str, files: list[tuple[str, bytes]]) -> list[dict[str, Any]]:
        record = self.load(project_id)
        stored = list(record.get("source_files", []))
        project_dir = self._project_files_dir(project_id)
        project_dir.mkdir(parents=True, exist_ok=True)
        for original_name, content in files:
            name = Path(original_name or "archivo").name
            file_id = uuid4().hex
            suffix = Path(name).suffix
            storage_name = f"{file_id}{suffix}"
            target = project_dir / storage_name
            target.write_bytes(content)
            stored.append(
                {
                    "file_id": file_id,
                    "name": name,
                    "storage_name": storage_name,
                    "saved_at": datetime.now(timezone.utc).isoformat(),
                    "size_bytes": len(content),
                }
            )
        record["source_files"] = stored
        record["updated_at"] = datetime.now(timezone.utc).isoformat()
        self._write_record(record)
        return list(record["source_files"])

    def list_source_files(self, project_id: str) -> list[dict[str, Any]]:
        record = self.load(project_id)
        return list(record.get("source_files", []))

    def delete_source_file(self, *, project_id: str, file_id: str) -> dict[str, Any]:
        record = self.load(project_id)
        source_files = list(record.get("source_files", []))
        selected = next((item for item in source_files if item.get("file_id") == file_id), None)
        if not selected:
            raise FileNotFoundError(file_id)
        target = self._project_files_dir(project_id) / str(selected.get("storage_name") or "")
        target.unlink(missing_ok=True)
        record["source_files"] = [item for item in source_files if item.get("file_id") != file_id]
        record["updated_at"] = datetime.now(timezone.utc).isoformat()
        self._write_record(record)
        return selected

    def get_source_file(self, *, project_id: str, file_id: str) -> tuple[Path, dict[str, Any]]:
        record = self.load(project_id)
        source_files = list(record.get("source_files", []))
        selected = next((item for item in source_files if item.get("file_id") == file_id), None)
        if not selected:
            raise FileNotFoundError(file_id)
        path = self._project_files_dir(project_id) / str(selected.get("storage_name") or "")
        if not path.exists():
            raise FileNotFoundError(file_id)
        return path, selected

    def iter_source_file_paths(self, project_id: str) -> list[tuple[Path, str]]:
        record = self.load(project_id)
        output: list[tuple[Path, str]] = []
        for item in record.get("source_files", []):
            path = self._project_files_dir(project_id) / str(item.get("storage_name") or "")
            if path.exists():
                output.append((path, str(item.get("name") or path.name)))
        return output

    def _project_files_dir(self, project_id: str) -> Path:
        return self._files_root / project_id

    def _write_record(self, record: dict[str, Any]) -> None:
        target = self._root_dir / f"{record['project_id']}.json"
        target.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")

    @staticmethod
    def _build_summary(record: dict[str, Any]) -> dict[str, Any]:
        extraction = record.get("modules", {}).get("extraction", {})
        return {
            "project_id": record["project_id"],
            "name": record.get("name", record["project_id"]),
            "created_at": record.get("created_at"),
            "updated_at": record.get("updated_at"),
            "status": record.get("status", "active"),
            "saved_runs": len(extraction.get("saved_run_ids", [])),
            "source_files": len(record.get("source_files", [])),
        }
