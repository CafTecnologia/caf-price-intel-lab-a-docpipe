from __future__ import annotations

import json
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from docpipe.application.excel_pipeline import ExcelDocumentPipeline
from docpipe.core.config import load_pipeline_config


def main() -> None:
    root = ROOT
    config = load_pipeline_config(root / "config" / "excel_items.rules.json")
    pipeline = ExcelDocumentPipeline(config=config)
    result = pipeline.process(root / "examples" / "sample_procurement.csv")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
