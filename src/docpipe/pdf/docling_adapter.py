from __future__ import annotations

import json
import mimetypes
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from urllib.request import Request, urlopen

from docpipe.core.utils import compact_text


@dataclass(frozen=True, slots=True)
class DoclingSettings:
    enabled: bool = False
    base_url: str = "http://127.0.0.1:5001"
    api_key: str = ""
    timeout_seconds: int = 120
    ocr_mode: str = "auto"
    table_mode: str = "accurate"


@dataclass(slots=True)
class DoclingTable:
    table_id: str
    rows: list[list[str]]
    page_number: int | None = None
    source_format: str = "unknown"
    caption: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class DoclingExtraction:
    provider: str
    status: str
    tables: list[DoclingTable]
    markdown: str = ""
    text: str = ""
    errors: list[str] = field(default_factory=list)
    raw_response: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)


class DoclingPdfAdapter:
    """Small HTTP client for a self-hosted docling-serve instance."""

    def __init__(self, settings: DoclingSettings) -> None:
        self._settings = settings

    @property
    def public_base_url(self) -> str:
        return _normalize_base_url(self._settings.base_url)

    def healthcheck(self) -> dict[str, Any]:
        base_url = self.public_base_url
        last_error = "sin respuesta"
        for path in ("/health", "/openapi.json", "/docs"):
            try:
                request = Request(urljoin(base_url, path.lstrip("/")), method="GET")
                with urlopen(request, timeout=min(max(self._settings.timeout_seconds, 5), 20)) as response:
                    return {
                        "ok": 200 <= int(response.status) < 500,
                        "status_code": int(response.status),
                        "base_url": base_url,
                        "checked_path": path,
                    }
            except Exception as exc:  # pragma: no cover - exercised through endpoint integration.
                last_error = str(exc)
        return {"ok": False, "status_code": None, "base_url": base_url, "error": last_error}

    def extract(self, file_path: str | Path) -> DoclingExtraction:
        path = Path(file_path)
        payload = self._post_convert_file(path)
        document = payload.get("document") if isinstance(payload.get("document"), dict) else payload
        json_content = document.get("json_content") if isinstance(document, dict) else None
        markdown = _extract_string(document, ("md_content", "markdown", "markdown_content"))
        text = _extract_string(document, ("text_content", "text"))
        tables = _extract_tables_from_json(json_content)
        if not tables and markdown:
            tables = _extract_tables_from_markdown(markdown)
        return DoclingExtraction(
            provider="docling",
            status=str(payload.get("status") or "ok"),
            tables=tables,
            markdown=markdown,
            text=text,
            errors=[compact_text(item) for item in payload.get("errors", []) if compact_text(item)]
            if isinstance(payload.get("errors"), list)
            else [],
            raw_response=_compact_raw_response(payload),
        )

    def _post_convert_file(self, file_path: Path) -> dict[str, Any]:
        boundary = f"----docpipe-docling-{uuid.uuid4().hex}"
        fields: list[tuple[str, str]] = [
            ("target_type", "inbody"),
            ("to_formats", "json"),
            ("to_formats", "md"),
            ("options[to_formats]", "json"),
            ("options[to_formats]", "md"),
            ("table_mode", self._settings.table_mode or "accurate"),
            ("options[table_mode]", self._settings.table_mode or "accurate"),
        ]
        if self._settings.ocr_mode == "on":
            fields.extend([("do_ocr", "true"), ("options[do_ocr]", "true")])
        if self._settings.ocr_mode == "force":
            fields.extend(
                [
                    ("do_ocr", "true"),
                    ("options[do_ocr]", "true"),
                    ("force_ocr", "true"),
                    ("options[force_ocr]", "true"),
                ]
            )
        body = _build_multipart_body(
            boundary=boundary,
            fields=fields,
            file_field="files",
            file_path=file_path,
        )
        headers = {
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Accept": "application/json",
        }
        if self._settings.api_key:
            headers["Authorization"] = f"Bearer {self._settings.api_key}"
            headers["X-API-Key"] = self._settings.api_key
        request = Request(
            urljoin(self.public_base_url, "v1/convert/file"),
            data=body,
            headers=headers,
            method="POST",
        )
        try:
            with urlopen(request, timeout=self._settings.timeout_seconds) as response:
                response_text = response.read().decode("utf-8", errors="replace")
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Docling devolvió HTTP {exc.code}: {detail[:800]}") from exc
        except URLError as exc:
            raise RuntimeError(f"No fue posible conectar con Docling Serve: {exc.reason}") from exc
        except TimeoutError as exc:
            raise RuntimeError("Docling Serve agotó el tiempo de espera") from exc
        try:
            payload = json.loads(response_text)
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"Docling no devolvió JSON válido: {response_text[:800]}") from exc
        if not isinstance(payload, dict):
            raise RuntimeError("Docling devolvió una respuesta JSON no soportada")
        return payload


def _normalize_base_url(value: str) -> str:
    base_url = compact_text(value) or "http://127.0.0.1:5001"
    return base_url.rstrip("/") + "/"


def _build_multipart_body(
    *,
    boundary: str,
    fields: list[tuple[str, str]],
    file_field: str,
    file_path: Path,
) -> bytes:
    chunks: list[bytes] = []
    for name, value in fields:
        chunks.append(f"--{boundary}\r\n".encode("utf-8"))
        chunks.append(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("utf-8"))
        chunks.append(str(value).encode("utf-8"))
        chunks.append(b"\r\n")
    mime_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
    chunks.append(f"--{boundary}\r\n".encode("utf-8"))
    chunks.append(
        (
            f'Content-Disposition: form-data; name="{file_field}"; filename="{file_path.name}"\r\n'
            f"Content-Type: {mime_type}\r\n\r\n"
        ).encode("utf-8")
    )
    chunks.append(file_path.read_bytes())
    chunks.append(b"\r\n")
    chunks.append(f"--{boundary}--\r\n".encode("utf-8"))
    return b"".join(chunks)


def _extract_string(document: Any, keys: tuple[str, ...]) -> str:
    if not isinstance(document, dict):
        return ""
    for key in keys:
        value = document.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return ""


def _extract_tables_from_json(json_content: Any) -> list[DoclingTable]:
    tables: list[DoclingTable] = []
    for index, table_payload in enumerate(_iter_table_payloads(json_content), start=1):
        rows = _rows_from_table_payload(table_payload)
        if not rows:
            continue
        tables.append(
            DoclingTable(
                table_id=str(table_payload.get("self_ref") or table_payload.get("id") or f"docling-table-{index}"),
                rows=rows,
                page_number=_extract_page_number(table_payload),
                source_format="json",
                caption=compact_text(table_payload.get("caption") or table_payload.get("text") or ""),
                metadata={
                    "raw_keys": sorted(str(key) for key in table_payload.keys())[:20],
                },
            )
        )
    return tables


def _iter_table_payloads(value: Any) -> list[dict[str, Any]]:
    if isinstance(value, dict):
        direct = value.get("tables")
        if isinstance(direct, list):
            return [item for item in direct if isinstance(item, dict)]
        collected: list[dict[str, Any]] = []
        for child in value.values():
            collected.extend(_iter_table_payloads(child))
        return collected
    if isinstance(value, list):
        collected = []
        for item in value:
            collected.extend(_iter_table_payloads(item))
        return collected
    return []


def _rows_from_table_payload(table_payload: dict[str, Any]) -> list[list[str]]:
    for key in ("rows", "grid", "data"):
        rows = table_payload.get(key)
        normalized = _normalize_grid_rows(rows)
        if normalized:
            return normalized
    data = table_payload.get("data")
    if isinstance(data, dict):
        for key in ("rows", "grid", "table_cells"):
            normalized = _normalize_grid_rows(data.get(key))
            if normalized:
                return normalized
    cells = table_payload.get("table_cells") or (data.get("table_cells") if isinstance(data, dict) else None)
    cell_rows = _rows_from_cells(cells)
    if cell_rows:
        return cell_rows
    html_text = compact_text(table_payload.get("html") or table_payload.get("html_content") or "")
    if html_text:
        return _rows_from_simple_html_table(html_text)
    return []


def _normalize_grid_rows(value: Any) -> list[list[str]]:
    if not isinstance(value, list):
        return []
    rows: list[list[str]] = []
    for row in value:
        if isinstance(row, dict):
            cells = row.get("cells") or row.get("values") or row.get("data")
        else:
            cells = row
        if not isinstance(cells, list):
            continue
        normalized = [_cell_text(cell) for cell in cells]
        if any(normalized):
            rows.append(normalized)
    return _trim_empty_columns(rows)


def _rows_from_cells(cells: Any) -> list[list[str]]:
    if not isinstance(cells, list):
        return []
    positioned: dict[tuple[int, int], str] = {}
    max_row = 0
    max_col = 0
    for cell in cells:
        if not isinstance(cell, dict):
            continue
        row = _int_from_any(cell.get("row") or cell.get("row_index") or cell.get("start_row_offset_idx"))
        col = _int_from_any(cell.get("col") or cell.get("column") or cell.get("col_index") or cell.get("start_col_offset_idx"))
        text = _cell_text(cell)
        if row is None or col is None or not text:
            continue
        row += 1 if row == 0 else 0
        col += 1 if col == 0 else 0
        positioned[(row, col)] = text
        max_row = max(max_row, row)
        max_col = max(max_col, col)
    rows = [[positioned.get((row, col), "") for col in range(1, max_col + 1)] for row in range(1, max_row + 1)]
    return _trim_empty_columns([row for row in rows if any(compact_text(cell) for cell in row)])


def _cell_text(cell: Any) -> str:
    if isinstance(cell, dict):
        for key in ("text", "value", "content", "label"):
            value = cell.get(key)
            if value is not None:
                return compact_text(value)
        return compact_text(" ".join(str(value) for value in cell.values() if isinstance(value, (str, int, float))))
    return compact_text(cell)


def _int_from_any(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _extract_page_number(table_payload: dict[str, Any]) -> int | None:
    candidates = [
        table_payload.get("page"),
        table_payload.get("page_number"),
        (table_payload.get("metadata") or {}).get("page_number") if isinstance(table_payload.get("metadata"), dict) else None,
    ]
    prov = table_payload.get("prov")
    if isinstance(prov, list) and prov and isinstance(prov[0], dict):
        candidates.append(prov[0].get("page_no"))
    for candidate in candidates:
        value = _int_from_any(candidate)
        if value is not None and value > 0:
            return value
    return None


def _rows_from_simple_html_table(html_text: str) -> list[list[str]]:
    rows: list[list[str]] = []
    for row_html in re.findall(r"<tr[^>]*>(.*?)</tr>", html_text, flags=re.IGNORECASE | re.DOTALL):
        cells = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row_html, flags=re.IGNORECASE | re.DOTALL)
        row = [compact_text(re.sub(r"<[^>]+>", " ", cell)) for cell in cells]
        if any(row):
            rows.append(row)
    return _trim_empty_columns(rows)


def _extract_tables_from_markdown(markdown: str) -> list[DoclingTable]:
    tables: list[DoclingTable] = []
    current: list[list[str]] = []
    for line in markdown.splitlines():
        stripped = line.strip()
        if "|" not in stripped:
            if len(current) >= 2:
                tables.append(_table_from_markdown_rows(current, len(tables) + 1))
            current = []
            continue
        cells = [compact_text(cell) for cell in stripped.strip("|").split("|")]
        if cells and all(re.fullmatch(r":?-{2,}:?", cell.replace(" ", "")) for cell in cells):
            continue
        if any(cells):
            current.append(cells)
    if len(current) >= 2:
        tables.append(_table_from_markdown_rows(current, len(tables) + 1))
    return tables


def _table_from_markdown_rows(rows: list[list[str]], index: int) -> DoclingTable:
    return DoclingTable(
        table_id=f"docling-markdown-table-{index}",
        rows=_trim_empty_columns(rows),
        source_format="markdown",
    )


def _trim_empty_columns(rows: list[list[str]]) -> list[list[str]]:
    if not rows:
        return []
    width = max(len(row) for row in rows)
    padded = [row + [""] * (width - len(row)) for row in rows]
    keep = [
        index
        for index in range(width)
        if any(compact_text(row[index]) for row in padded)
    ]
    return [[row[index] for index in keep] for row in padded] if keep else []


def _compact_raw_response(payload: dict[str, Any]) -> dict[str, Any]:
    document = payload.get("document") if isinstance(payload.get("document"), dict) else {}
    json_content = document.get("json_content") if isinstance(document, dict) else None
    tables_count = len(_iter_table_payloads(json_content))
    return {
        "status": payload.get("status"),
        "errors": payload.get("errors") if isinstance(payload.get("errors"), list) else [],
        "document_keys": sorted(str(key) for key in document.keys())[:30] if isinstance(document, dict) else [],
        "json_tables_count": tables_count,
        "has_markdown": bool(_extract_string(document, ("md_content", "markdown", "markdown_content"))),
        "has_text": bool(_extract_string(document, ("text_content", "text"))),
    }
