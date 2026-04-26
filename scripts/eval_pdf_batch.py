from __future__ import annotations

import argparse
import json
from pathlib import Path

from docpipe.core.config import load_pipeline_config
from docpipe.pdf.pdf_pipeline import PDFDocumentPipeline


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "config" / "pdf_items.rules.json"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Evaluate native PDF extraction in batch mode")
    parser.add_argument("paths", nargs="+", help="PDF files or folders with PDFs")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG), help="Path to PDF rules config")
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of plain text summary")
    return parser


def collect_pdf_paths(items: list[str]) -> list[Path]:
    discovered: list[Path] = []
    for raw in items:
        path = Path(raw)
        if path.is_dir():
            discovered.extend(sorted(candidate for candidate in path.rglob("*.pdf") if candidate.is_file()))
        elif path.suffix.lower() == ".pdf" and path.is_file():
            discovered.append(path)
    return discovered


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    pdf_paths = collect_pdf_paths(args.paths)
    if not pdf_paths:
        parser.error("No PDF files were found in the supplied paths")

    pipeline = PDFDocumentPipeline(config=load_pipeline_config(Path(args.config)))
    evaluations = []
    for pdf_path in pdf_paths:
        result = pipeline.process(pdf_path)
        summary = result.get("processing_summary", {})
        evaluations.append(
            {
                "file_name": pdf_path.name,
                "path": str(pdf_path),
                "status": result.get("acceptance_summary", {}).get("overall_status"),
                "pages": summary.get("pages_total", 0),
                "entities": summary.get("entities_extracted", 0),
                "usable_full": summary.get("usable_full_entities", 0),
                "usable_partial": summary.get("usable_partial_entities", 0),
                "warnings": summary.get("warnings_count", 0),
                "sections": len(result.get("sections", [])),
            }
        )

    if args.json:
        print(json.dumps({"files": evaluations}, indent=2, ensure_ascii=False))
        return 0

    print("PDF batch evaluation")
    print("=" * 72)
    for item in evaluations:
        print(
            f"{item['file_name']}: status={item['status']} pages={item['pages']} "
            f"entities={item['entities']} usable_full={item['usable_full']} "
            f"usable_partial={item['usable_partial']} warnings={item['warnings']} sections={item['sections']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
