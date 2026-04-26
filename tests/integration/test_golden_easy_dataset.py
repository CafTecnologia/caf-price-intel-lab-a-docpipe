from __future__ import annotations

import json
from pathlib import Path

from docpipe.application.excel_pipeline import ExcelDocumentPipeline
from docpipe.core.config import load_pipeline_config
from docpipe.testing.golden import compare_case_to_golden
from docpipe.testing.metamorphic import (
    create_composite_variant,
    create_variant_with_header_aliases,
    create_variant_with_header_case_changes,
    create_variant_with_interleaved_blank_rows,
    create_variant_with_irrelevant_sheet,
    create_variant_with_noise_rows,
    create_variant_with_offset,
    create_variant_with_trailing_noise,
    create_variant_with_visual_format_changes,
)


ROOT = Path(__file__).resolve().parents[2]
GOLDEN_DIR = ROOT / "tests" / "golden" / "easy"
SOURCE_DIR = Path(r"C:\Users\Cande\Downloads\Pruebas app")


def _load_suite() -> tuple[dict, dict]:
    manifest = json.loads((GOLDEN_DIR / "suite_manifest.json").read_text(encoding="utf-8"))
    expected = json.loads((GOLDEN_DIR / manifest["expected_entities_file"]).read_text(encoding="utf-8"))
    return manifest, expected


def _build_pipeline() -> ExcelDocumentPipeline:
    config = load_pipeline_config(ROOT / "config" / "excel_items.rules.json")
    return ExcelDocumentPipeline(config=config)


def test_easy_files_match_golden_dataset():
    manifest, expected = _load_suite()
    pipeline = _build_pipeline()

    for case in manifest["cases"]:
        actual = pipeline.process(SOURCE_DIR / case["file_name"])
        report = compare_case_to_golden(
            actual_result=actual,
            expected_case=case,
            expected_entities=expected["expected_entities"],
            business_fields=tuple(expected["business_fields"]),
        )
        assert report.passed, report.to_dict()


def test_metamorphic_variants_keep_easy_output_equivalent(tmp_path: Path):
    manifest, expected = _load_suite()
    pipeline = _build_pipeline()
    variant_builders = [
        ("offset", lambda source, target: create_variant_with_offset(source, target, top_rows=7, left_cols=3)),
        ("extra_sheet", create_variant_with_irrelevant_sheet),
        ("noise_top", create_variant_with_noise_rows),
        ("header_aliases", create_variant_with_header_aliases),
        ("header_case", create_variant_with_header_case_changes),
        ("visual_only", create_variant_with_visual_format_changes),
        ("noise_bottom", create_variant_with_trailing_noise),
        ("blank_rows", lambda source, target: create_variant_with_interleaved_blank_rows(source, target, every=8)),
    ]

    for case in manifest["cases"]:
        source = SOURCE_DIR / case["file_name"]
        case_dir = tmp_path / source.stem
        case_dir.mkdir()
        for variant_name, builder in variant_builders:
            variant = builder(source, case_dir / f"{variant_name}.xlsx")
            actual = pipeline.process(variant)
            synthetic_case = {
                "file_name": variant.name,
                "expected": {
                    **case["expected"],
                    "required_headers": [],
                },
            }
            report = compare_case_to_golden(
                actual_result=actual,
                expected_case=synthetic_case,
                expected_entities=expected["expected_entities"],
                business_fields=tuple(expected["business_fields"]),
            )
            assert report.passed, {
                "source": case["file_name"],
                "variant": variant.name,
                "report": report.to_dict(),
            }


def test_second_layer_metamorphic_combinations_keep_easy_output_equivalent(tmp_path: Path):
    manifest, expected = _load_suite()
    pipeline = _build_pipeline()
    variant_builders = [
        (
            "stack_layout_noise",
            [
                lambda source, target: create_variant_with_offset(source, target, top_rows=9, left_cols=4),
                create_variant_with_noise_rows,
                create_variant_with_irrelevant_sheet,
                create_variant_with_visual_format_changes,
            ],
        ),
        (
            "stack_alias_blank_noise",
            [
                create_variant_with_header_aliases,
                lambda source, target: create_variant_with_interleaved_blank_rows(source, target, every=7),
                create_variant_with_trailing_noise,
                create_variant_with_irrelevant_sheet,
            ],
        ),
        (
            "stack_case_offset_bottom",
            [
                create_variant_with_header_case_changes,
                lambda source, target: create_variant_with_offset(source, target, top_rows=5, left_cols=2),
                create_variant_with_trailing_noise,
                create_variant_with_visual_format_changes,
            ],
        ),
    ]

    for case in manifest["cases"]:
        source = SOURCE_DIR / case["file_name"]
        case_dir = tmp_path / f"{source.stem}_combo"
        case_dir.mkdir()
        for variant_name, transformations in variant_builders:
            variant = create_composite_variant(
                source,
                case_dir / f"{variant_name}.xlsx",
                transformations=transformations,
            )
            actual = pipeline.process(variant)
            synthetic_case = {
                "file_name": variant.name,
                "expected": {
                    **case["expected"],
                    "required_headers": [],
                },
            }
            report = compare_case_to_golden(
                actual_result=actual,
                expected_case=synthetic_case,
                expected_entities=expected["expected_entities"],
                business_fields=tuple(expected["business_fields"]),
            )
            assert report.passed, {
                "source": case["file_name"],
                "variant": variant.name,
                "report": report.to_dict(),
            }
