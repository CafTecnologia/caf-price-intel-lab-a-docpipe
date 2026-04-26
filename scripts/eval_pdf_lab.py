from __future__ import annotations

import argparse
import json
from pathlib import Path

from docpipe.core.config import load_pipeline_config
from docpipe.pdf.pdf_pipeline import PDFDocumentPipeline


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "config" / "pdf_items.rules.json"
POLICIES = ("deterministic_baseline", "deterministic_focused", "ai_measured", "ai_aggressive")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Compare PDF lab policies on the same input files")
    parser.add_argument("paths", nargs="+", help="PDF files or folders")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG), help="Path to PDF rules config")
    parser.add_argument("--policies", nargs="*", default=list(POLICIES), help="Policies to evaluate")
    parser.add_argument("--json", action="store_true", help="Emit JSON summary")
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


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    pdf_paths = collect_pdf_paths(args.paths)
    if not pdf_paths:
        parser.error("No PDF files were found")

    config = load_pipeline_config(Path(args.config))
    evaluations = []
    for pdf_path in pdf_paths:
        file_result = {"file_name": pdf_path.name, "path": str(pdf_path), "policies": []}
        for policy in args.policies:
            pipeline = PDFDocumentPipeline(config=config, lab_policy=policy)
            payload = pipeline.process(pdf_path)
            summary = payload.get("processing_summary", {})
            lab_metrics = payload.get("lab_metrics", {})
            file_result["policies"].append(
                {
                    "policy": policy,
                    "status": payload.get("acceptance_summary", {}).get("overall_status"),
                    "entities": summary.get("entities_extracted", 0),
                    "usable_full": summary.get("usable_full_entities", 0),
                    "usable_partial": summary.get("usable_partial_entities", 0),
                    "warnings": summary.get("warnings_count", 0),
                    "processing_seconds": lab_metrics.get("processing_seconds"),
                    "pages_scanned": lab_metrics.get("pages_scanned"),
                    "raw_table_candidates": lab_metrics.get("raw_table_candidates"),
                    "merged_table_candidates": lab_metrics.get("merged_table_candidates"),
                }
            )
        evaluations.append(file_result)

    if args.json:
        print(json.dumps({"files": evaluations}, indent=2, ensure_ascii=False))
        return 0

    print("PDF lab comparison")
    print("=" * 88)
    for item in evaluations:
        print(item["file_name"])
        for policy in item["policies"]:
            print(
                f"  {policy['policy']}: status={policy['status']} entities={policy['entities']} "
                f"usable_full={policy['usable_full']} usable_partial={policy['usable_partial']} "
                f"warnings={policy['warnings']} seconds={policy['processing_seconds']} "
                f"pages_scanned={policy['pages_scanned']} raw_tables={policy['raw_table_candidates']}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
