from __future__ import annotations

import argparse
import json
from pathlib import Path

from docpipe.application.excel_pipeline import ExcelDocumentPipeline
from docpipe.core.config import load_pipeline_config
from docpipe.pdf.pdf_pipeline import PDFDocumentPipeline


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXCEL_CONFIG = ROOT / "config" / "excel_items.rules.json"
DEFAULT_PDF_CONFIG = ROOT / "config" / "pdf_items.rules.json"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Document extraction pipeline")
    parser.add_argument("--file", required=True, help="Path to Excel/CSV or native PDF file")
    parser.add_argument(
        "--engine",
        choices=("auto", "excel", "pdf"),
        default="auto",
        help="Extraction engine to use. Defaults to auto by file extension.",
    )
    parser.add_argument(
        "--config",
        help="Optional path to JSON or YAML config. If omitted, the default config for the chosen engine is used.",
    )
    return parser


def resolve_engine(file_path: Path, requested: str) -> str:
    if requested in {"excel", "pdf"}:
        return requested
    return "pdf" if file_path.suffix.lower() == ".pdf" else "excel"


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    file_path = Path(args.file)
    engine = resolve_engine(file_path, args.engine)
    config_path = Path(args.config) if args.config else (DEFAULT_PDF_CONFIG if engine == "pdf" else DEFAULT_EXCEL_CONFIG)
    config = load_pipeline_config(config_path)
    pipeline = PDFDocumentPipeline(config=config) if engine == "pdf" else ExcelDocumentPipeline(config=config)
    result = pipeline.process(file_path)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0
