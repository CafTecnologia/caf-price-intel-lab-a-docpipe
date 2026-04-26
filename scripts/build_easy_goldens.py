from __future__ import annotations

import json
from pathlib import Path

from docpipe.application.excel_pipeline import ExcelDocumentPipeline
from docpipe.core.config import load_pipeline_config
from docpipe.testing.golden import build_canonical_entities


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    source_dir = Path(r"C:\Users\Cande\Downloads\Pruebas app")
    golden_dir = root / "tests" / "golden" / "easy"
    golden_dir.mkdir(parents=True, exist_ok=True)

    config = load_pipeline_config(root / "config" / "excel_items.rules.json")
    pipeline = ExcelDocumentPipeline(config=config)

    expected_result = pipeline.process(source_dir / "resultado esperado.xlsx")
    expected_entities = build_canonical_entities(expected_result)
    expected_payload = {
        "dataset_id": "easy_family_v1",
        "source_file": "resultado esperado.xlsx",
        "business_fields": ["numero_item", "descripcion", "unidad", "cantidad", "valor_total"],
        "expected_entities": expected_entities,
    }
    (golden_dir / "expected_entities.json").write_text(
        json.dumps(expected_payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    cases = []
    for path in sorted(source_dir.glob("Lista facil nivel *.xlsx")):
        result = pipeline.process(path)
        first_headers = result["extracted_entities"][0]["source"]["headers"] if result["extracted_entities"] else {}
        cases.append(
            {
                "file_name": path.name,
                "expected": {
                    "entities_extracted": expected_result["processing_summary"]["entities_extracted"],
                    "acceptance_status": "accepted",
                    "processed_sheets": [
                        sheet["sheet_name"] for sheet in result["sheets"] if sheet["status"] == "processed"
                    ],
                    "required_headers": list(first_headers.values()),
                },
            }
        )

    manifest = {
        "suite_id": "easy_files_suite_v1",
        "expected_entities_file": "expected_entities.json",
        "cases": cases,
    }
    (golden_dir / "suite_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
