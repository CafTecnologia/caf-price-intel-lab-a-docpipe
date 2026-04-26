from __future__ import annotations

import argparse
import json
import mimetypes
import uuid
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen


DEFAULT_BASE_URL = "http://127.0.0.1:8010"
DEFAULT_OUTPUT = Path("tmp/pdf_end_to_end_eval.json")
PROFILE_ORDER = ("local_only", "docling_rescue")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Evaluate PDF extraction + normalization via live app API")
    parser.add_argument("paths", nargs="+", help="PDF files or folders")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="App base URL")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT), help="JSON output path")
    parser.add_argument("--project-sample", type=int, default=0, help="Reserved for future project-flow sampling")
    parser.add_argument(
        "--profiles",
        default=",".join(PROFILE_ORDER),
        help="Comma-separated profiles to run. Supported: local_only, docling_rescue",
    )
    parser.add_argument("--resume", action="store_true", help="Resume from an existing output file when possible")
    parser.add_argument(
        "--match",
        action="append",
        default=[],
        help="Only evaluate PDFs whose file name contains this text (case-insensitive). Can be repeated.",
    )
    parser.add_argument("--limit", type=int, default=0, help="Maximum number of PDFs to evaluate after filtering")
    parser.add_argument("--process-timeout", type=int, default=1200, help="Timeout in seconds for /api/process")
    parser.add_argument("--normalize-timeout", type=int, default=300, help="Timeout in seconds for /api/normalize/current")
    return parser


def collect_pdf_paths(items: list[str]) -> list[Path]:
    discovered: list[Path] = []
    for raw in items:
        path = Path(raw)
        if path.is_dir():
            discovered.extend(sorted(candidate for candidate in path.rglob("*.pdf") if candidate.is_file()))
        elif path.is_file() and path.suffix.lower() == ".pdf":
            discovered.append(path)
    return discovered


def _filter_pdf_paths(pdf_paths: list[Path], matches: list[str], limit: int) -> list[Path]:
    filtered = pdf_paths
    if matches:
        normalized = [token.strip().lower() for token in matches if token.strip()]
        filtered = [path for path in filtered if any(token in path.name.lower() for token in normalized)]
    if limit > 0:
        filtered = filtered[:limit]
    return filtered


def _multipart_body(*, boundary: str, fields: dict[str, str], file_field: str, file_path: Path) -> bytes:
    parts: list[bytes] = []
    for name, value in fields.items():
        parts.append(f"--{boundary}\r\n".encode("utf-8"))
        parts.append(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("utf-8"))
        parts.append(str(value).encode("utf-8"))
        parts.append(b"\r\n")
    mime_type = mimetypes.guess_type(file_path.name)[0] or "application/pdf"
    parts.append(f"--{boundary}\r\n".encode("utf-8"))
    parts.append(
        (
            f'Content-Disposition: form-data; name="{file_field}"; filename="{file_path.name}"\r\n'
            f"Content-Type: {mime_type}\r\n\r\n"
        ).encode("utf-8")
    )
    parts.append(file_path.read_bytes())
    parts.append(b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode("utf-8"))
    return b"".join(parts)


def _read_json_response(request: Request, timeout: int = 300) -> dict[str, Any]:
    try:
        with urlopen(request, timeout=timeout) as response:
            data = response.read().decode("utf-8", errors="replace")
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code}: {detail[:2000]}") from exc
    payload = json.loads(data)
    if not isinstance(payload, dict):
        raise RuntimeError("The API returned a non-object JSON payload")
    return payload


def call_process(base_url: str, file_path: Path, *, rescue_enabled: bool, timeout: int) -> dict[str, Any]:
    boundary = f"----docpipe-eval-{uuid.uuid4().hex}"
    fields = {
        "document_engine": "pdf",
        "pdf_lab_policy": "deterministic_focused",
        "ai_available": "false",
        "pdf_rescue_enabled": "true" if rescue_enabled else "false",
        "pdf_rescue_provider": "docling",
        "docling_base_url": "http://127.0.0.1:5001",
        "docling_timeout_seconds": "180",
        "docling_ocr_mode": "auto",
        "docling_table_mode": "accurate",
    }
    body = _multipart_body(boundary=boundary, fields=fields, file_field="file", file_path=file_path)
    request = Request(
        f"{base_url.rstrip('/')}/api/process",
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    return _read_json_response(request, timeout=timeout)


def call_normalize(base_url: str, extraction_payload: dict[str, Any], *, timeout: int) -> dict[str, Any]:
    request = Request(
        f"{base_url.rstrip('/')}/api/normalize/current",
        data=json.dumps(
            {
                "payload": extraction_payload,
                "normalization_mode": "deterministic",
                "ai_available": "false",
                "ai_manual": "false",
                "ai_auto": "false",
            }
        ).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    return _read_json_response(request, timeout=timeout)


def extract_metrics(process_payload: dict[str, Any], normalize_payload: dict[str, Any]) -> dict[str, Any]:
    processing = process_payload.get("processing_summary") or {}
    acceptance = process_payload.get("acceptance_summary") or {}
    pdf_rescue = process_payload.get("pdf_rescue") or {}
    norm_summary = normalize_payload.get("summary") or normalize_payload.get("normalization_summary") or {}
    display_rows = normalize_payload.get("display_rows") or normalize_payload.get("rows") or []
    return {
        "extraction_status": acceptance.get("overall_status"),
        "entities": int(processing.get("entities_extracted", 0) or 0),
        "usable_full": int(processing.get("usable_full_entities", 0) or 0),
        "usable_partial": int(processing.get("usable_partial_entities", 0) or 0),
        "warnings": int(processing.get("warnings_count", 0) or 0),
        "docling_used": bool(pdf_rescue.get("used")),
        "docling_tables": int(pdf_rescue.get("tables_detected", 0) or 0),
        "ready_rows": int(norm_summary.get("ready_rows", 0) or 0),
        "review_rows": int(norm_summary.get("review_rows", 0) or 0),
        "rows_total": int(norm_summary.get("rows_total", len(display_rows)) or len(display_rows)),
        "docling_status": pdf_rescue.get("status"),
        "warnings_preview": (process_payload.get("global_warnings") or [])[:3],
    }


def status_rank(value: str | None) -> int:
    order = {"accepted": 3, "partial_review": 2, "rejected": 1, None: 0, "": 0}
    return order.get(value, 0)


def summarize_results(files: list[dict[str, Any]], profiles: tuple[str, ...] = PROFILE_ORDER) -> dict[str, Any]:
    aggregates: dict[str, dict[str, Any]] = {
        profile: {
            "files": 0,
            "accepted": 0,
            "partial_review": 0,
            "rejected": 0,
            "zero_entities": 0,
            "entities_total": 0,
            "ready_rows_total": 0,
            "review_rows_total": 0,
            "docling_selected": 0,
        }
        for profile in profiles
    }
    improvements = []
    for file_result in files:
        file_profiles = {item["profile"]: item for item in file_result["profiles"]}
        for profile_name, profile in file_profiles.items():
            if profile_name not in aggregates:
                continue
            agg = aggregates[profile_name]
            agg["files"] += 1
            agg[str(profile["metrics"]["extraction_status"])] = agg.get(str(profile["metrics"]["extraction_status"]), 0) + 1
            agg["entities_total"] += profile["metrics"]["entities"]
            agg["ready_rows_total"] += profile["metrics"]["ready_rows"]
            agg["review_rows_total"] += profile["metrics"]["review_rows"]
            if profile["metrics"]["entities"] == 0:
                agg["zero_entities"] += 1
            if profile["metrics"]["docling_used"]:
                agg["docling_selected"] += 1
        if "local_only" in file_profiles and "docling_rescue" in file_profiles:
            local = file_profiles["local_only"]["metrics"]
            docling = file_profiles["docling_rescue"]["metrics"]
            if (
                docling["entities"] > local["entities"]
                or docling["ready_rows"] > local["ready_rows"]
                or status_rank(docling["extraction_status"]) > status_rank(local["extraction_status"])
            ):
                improvements.append(
                    {
                        "file_name": file_result["file_name"],
                        "local_entities": local["entities"],
                        "docling_entities": docling["entities"],
                        "local_ready_rows": local["ready_rows"],
                        "docling_ready_rows": docling["ready_rows"],
                        "local_status": local["extraction_status"],
                        "docling_status": docling["extraction_status"],
                        "docling_used": docling["docling_used"],
                    }
                )
    return {
        "aggregates": aggregates,
        "improved_files": improvements,
        "improved_count": len(improvements),
    }


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    requested_profiles = tuple(
        profile.strip()
        for profile in args.profiles.split(",")
        if profile.strip() in PROFILE_ORDER
    )
    if not requested_profiles:
        parser.error("No valid profiles were selected")

    pdf_paths = _filter_pdf_paths(collect_pdf_paths(args.paths), args.match, args.limit)
    if not pdf_paths:
        parser.error("No PDF files were found")

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    existing_payload: dict[str, Any] = {}
    existing_files: dict[str, dict[str, Any]] = {}
    if args.resume and output_path.exists():
        existing_payload = json.loads(output_path.read_text(encoding="utf-8"))
        for item in existing_payload.get("files") or []:
            if isinstance(item, dict) and item.get("file_name"):
                existing_files[str(item["file_name"])] = item

    file_results = []
    for pdf_path in pdf_paths:
        existing = existing_files.get(pdf_path.name)
        if existing:
            existing_profiles = {
                item.get("profile"): item for item in existing.get("profiles") or [] if isinstance(item, dict)
            }
            if all(profile in existing_profiles for profile in requested_profiles):
                file_results.append(existing)
                print(f"Skipping already evaluated file: {pdf_path.name}")
                continue
            current = {
                "file_name": pdf_path.name,
                "path": str(pdf_path),
                "profiles": [existing_profiles[profile] for profile in existing_profiles],
            }
        else:
            current = {"file_name": pdf_path.name, "path": str(pdf_path), "profiles": []}

        completed_profiles = {item.get("profile") for item in current["profiles"] if isinstance(item, dict)}
        for profile_name in requested_profiles:
            if profile_name in completed_profiles:
                continue
            rescue_enabled = profile_name == "docling_rescue"
            try:
                process_payload = call_process(
                    args.base_url,
                    pdf_path,
                    rescue_enabled=rescue_enabled,
                    timeout=args.process_timeout,
                )
                normalize_payload = call_normalize(
                    args.base_url,
                    process_payload,
                    timeout=args.normalize_timeout,
                )
                current["profiles"].append(
                    {
                        "profile": profile_name,
                        "metrics": extract_metrics(process_payload, normalize_payload),
                        "pdf_rescue_runtime": process_payload.get("pdf_rescue_runtime"),
                    }
                )
            except Exception as exc:
                current["profiles"].append(
                    {
                        "profile": profile_name,
                        "metrics": {
                            "extraction_status": "error",
                            "entities": 0,
                            "usable_full": 0,
                            "usable_partial": 0,
                            "warnings": 0,
                            "docling_used": False,
                            "docling_tables": 0,
                            "ready_rows": 0,
                            "review_rows": 0,
                            "rows_total": 0,
                            "docling_status": "error",
                            "warnings_preview": [str(exc)],
                        },
                        "error": str(exc),
                    }
                )
        file_results.append(current)
        summary = summarize_results(file_results, requested_profiles)
        output_payload = {
            "base_url": args.base_url,
            "files_total": len(file_results),
            "profiles": list(requested_profiles),
            "summary": summary,
            "files": file_results,
        }
        output_path.write_text(json.dumps(output_payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Saved progress for {pdf_path.name}")

    summary = summarize_results(file_results, requested_profiles)
    output_payload = {
        "base_url": args.base_url,
        "files_total": len(file_results),
        "profiles": list(requested_profiles),
        "summary": summary,
        "files": file_results,
    }
    output_path.write_text(json.dumps(output_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Evaluated {len(file_results)} PDFs against live app: {args.base_url}")
    for profile_name in requested_profiles:
        agg = summary["aggregates"][profile_name]
        print(
            f"{profile_name}: accepted={agg['accepted']} partial={agg['partial_review']} rejected={agg['rejected']} "
            f"zero_entities={agg['zero_entities']} entities_total={agg['entities_total']} "
            f"ready_rows_total={agg['ready_rows_total']} review_rows_total={agg['review_rows_total']} "
            f"docling_selected={agg['docling_selected']}"
        )
    print(f"Improved files with Docling: {summary['improved_count']}")
    print(f"Output: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
