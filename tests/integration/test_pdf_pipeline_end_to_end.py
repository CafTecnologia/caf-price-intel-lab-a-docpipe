from __future__ import annotations

from pathlib import Path

import pytest

from docpipe.core.config import load_pipeline_config
from docpipe.pdf.pdf_pipeline import PDFDocumentPipeline
from tests.pdf_builders import PDFTableSpec, build_pdf_with_tables


ROOT = Path(__file__).resolve().parents[2]
PDF_CONFIG_PATH = ROOT / "config" / "pdf_items.rules.json"


def _build_pipeline() -> PDFDocumentPipeline:
    return PDFDocumentPipeline(config=load_pipeline_config(PDF_CONFIG_PATH))


def _build_pipeline_with_policy(policy: str) -> PDFDocumentPipeline:
    return PDFDocumentPipeline(config=load_pipeline_config(PDF_CONFIG_PATH), lab_policy=policy)


def test_pdf_pipeline_extracts_simple_reference_table(tmp_path):
    pdf_path = build_pdf_with_tables(
        tmp_path / "simple_items.pdf",
        pages=[
            [
                PDFTableSpec(
                    heading="ESTUDIO DE MERCADO",
                    rows=[
                        [
                            "ITEM",
                            "DESCRIPCION DEL BIEN Y/O SERVICIO",
                            "UNIDAD DE MEDIDA",
                            "CANTIDAD",
                            "VALOR UNITARIO SIN IVA",
                            "VALOR TOTAL CON IVA",
                        ],
                        ["1", "TONER HP 35A ORIGINAL", "Unidad", "2", "$ 100.000", "$ 238.000"],
                        ["2", "DRUM BROTHER DR420", "Unidad", "1", "$ 180.000", "$ 214.200"],
                    ],
                )
            ]
        ],
    )

    result = _build_pipeline().process(pdf_path)

    assert result["document_type"] == "pdf"
    assert result["acceptance_summary"]["overall_status"] == "accepted"
    assert result["processing_summary"]["entities_extracted"] == 2
    assert result["processing_summary"]["pages_processed"] == 1
    assert result["sections"][0]["title"] == "ESTUDIO DE MERCADO"
    assert result["extracted_entities"][0]["source"]["metadata"]["section_title"] == "ESTUDIO DE MERCADO"
    assert result["extracted_entities"][0]["source"]["metadata"]["table_id"] == "p1_t1"


def test_pdf_pipeline_merges_tables_split_across_pages(tmp_path):
    header = [
        "ITEM",
        "DESCRIPCION DEL BIEN Y/O SERVICIO",
        "UNIDAD DE MEDIDA",
        "CANTIDAD",
        "VALOR UNITARIO SIN IVA",
        "VALOR TOTAL CON IVA",
    ]
    pdf_path = build_pdf_with_tables(
        tmp_path / "multipage_items.pdf",
        pages=[
            [
                PDFTableSpec(
                    heading="ESTUDIO DE MERCADO",
                    rows=[
                        header,
                        ["1", "TONER A", "Unidad", "1", "$ 10.000", "$ 11.900"],
                        ["2", "TONER B", "Unidad", "1", "$ 20.000", "$ 23.800"],
                    ],
                )
            ],
            [
                PDFTableSpec(
                    rows=[
                        header,
                        ["3", "TONER C", "Unidad", "1", "$ 30.000", "$ 35.700"],
                        ["4", "TONER D", "Unidad", "1", "$ 40.000", "$ 47.600"],
                    ],
                )
            ],
        ],
    )

    result = _build_pipeline().process(pdf_path)

    assert result["acceptance_summary"]["overall_status"] == "accepted"
    assert result["processing_summary"]["entities_extracted"] == 4
    assert result["acceptance_summary"]["region_counts"]["usable_full"] == 1
    assert result["pages"][0]["detected_regions"][0]["source_pages"] == [1, 2]


def test_pdf_pipeline_marks_partial_when_price_columns_are_missing(tmp_path):
    pdf_path = build_pdf_with_tables(
        tmp_path / "partial_items.pdf",
        pages=[
            [
                PDFTableSpec(
                    heading="ANEXO TECNICO",
                    rows=[
                        ["ITEM", "DESCRIPCION DEL BIEN Y/O SERVICIO", "UNIDAD DE MEDIDA", "CANTIDAD"],
                        ["1", "SERVICIO DE MANTENIMIENTO", "Unidad", "1"],
                    ],
                )
            ]
        ],
    )

    result = _build_pipeline().process(pdf_path)

    assert result["acceptance_summary"]["overall_status"] == "partial_review"
    assert result["processing_summary"]["usable_partial_entities"] == 1
    assert result["extracted_entities"][0]["classification"] == "usable_partial"
    assert "economic value" in " ".join(result["extracted_entities"][0]["acceptance"]["reasons"]).lower()


def test_pdf_pipeline_selects_relevant_table_when_multiple_candidates_exist(tmp_path):
    pdf_path = build_pdf_with_tables(
        tmp_path / "multiple_tables.pdf",
        pages=[
            [
                PDFTableSpec(
                    heading="ESTUDIO DE MERCADO",
                    rows=[
                        ["RESUMEN", "VALOR TOTAL"],
                        ["Subtotal", "$ 100.000"],
                    ],
                ),
                PDFTableSpec(
                    rows=[
                        [
                            "ITEM",
                            "DESCRIPCION DEL BIEN Y/O SERVICIO",
                            "UNIDAD DE MEDIDA",
                            "CANTIDAD",
                            "PRECIO DE REFERENCIA",
                        ],
                        ["1", "MOUSE USB", "Unidad", "3", "$ 25.000"],
                    ],
                ),
            ]
        ],
    )

    result = _build_pipeline().process(pdf_path)

    assert result["acceptance_summary"]["overall_status"] == "accepted"
    assert result["acceptance_summary"]["region_counts"]["not_usable"] == 1
    assert result["processing_summary"]["entities_extracted"] == 1
    assert result["extracted_entities"][0]["raw_original_columns"]["DESCRIPCION DEL BIEN Y/O SERVICIO"] == "MOUSE USB"


def test_pdf_lab_policies_keep_output_close_on_simple_market_table(tmp_path):
    pdf_path = build_pdf_with_tables(
        tmp_path / "lab_compare.pdf",
        pages=[
            [
                PDFTableSpec(
                    heading="4.1.2. Analisis de Precios",
                    rows=[
                        ["ITEM", "DESCRIPCION DEL BIEN Y/O SERVICIO", "UNIDAD DE MEDIDA", "CANTIDAD", "VALOR MERCADO"],
                        ["1", "PINTURA ACRILICA", "UND", "4", "$ 25.000"],
                        ["2", "LIENZO", "UND", "2", "$ 35.000"],
                    ],
                )
            ]
        ],
    )

    baseline = _build_pipeline_with_policy("deterministic_baseline").process(pdf_path)
    focused = _build_pipeline_with_policy("deterministic_focused").process(pdf_path)

    assert baseline["processing_summary"]["entities_extracted"] == focused["processing_summary"]["entities_extracted"] == 2
    assert baseline["acceptance_summary"]["overall_status"] == focused["acceptance_summary"]["overall_status"] == "accepted"
    assert focused["lab_metrics"]["pages_scanned"] <= baseline["lab_metrics"]["pages_scanned"]


@pytest.mark.parametrize(
    ("name", "pages", "expected_entities"),
    [
        (
            "single_page_value_market",
            [
                [
                    PDFTableSpec(
                        heading="4.1.2. Analisis de Precios",
                        rows=[
                            ["ITEM", "DESCRIPCION DEL BIEN Y/O SERVICIO", "UNIDAD DE MEDIDA", "CANTIDAD", "VALOR MERCADO"],
                            ["1", "TEMPERA ESCOLAR", "UND", "60", "$ 1.563.025"],
                            ["2", "KIT DE PINCELES", "UND", "120", "$ 1.333.000"],
                        ],
                    )
                ]
            ],
            2,
        ),
        (
            "index_then_market_section",
            [
                [
                    PDFTableSpec(
                        heading="CONTENIDO",
                        rows=[
                            ["SECCION", "PAGINA"],
                            ["4.1.2. Analisis de Precios", "2"],
                        ],
                    )
                ],
                [
                    PDFTableSpec(
                        heading="4.1.2. Analisis de Precios",
                        rows=[
                            ["ITEM", "DESCRIPCION DEL BIEN Y/O SERVICIO", "UNIDAD DE MEDIDA", "CANTIDAD", "VALOR MERCADO"],
                            ["1", "TELAR METALICO", "UND", "60", "$ 1.563.025"],
                            ["2", "VINILOS ACRILICOS", "UND", "100", "$ 1.200.000"],
                        ],
                    )
                ],
            ],
            2,
        ),
        (
            "summary_noise_before_market_table",
            [
                [
                    PDFTableSpec(
                        heading="ESTUDIO DE MERCADO",
                        rows=[
                            ["RESUMEN", "VALOR TOTAL"],
                            ["Subtotal", "$ 10.000.000"],
                        ],
                    ),
                    PDFTableSpec(
                        rows=[
                            ["ITEM", "DESCRIPCION DEL BIEN Y/O SERVICIO", "UNIDAD DE MEDIDA", "CANTIDAD", "VALOR MERCADO"],
                            ["1", "TELAR METALICO", "UND", "60", "$ 1.563.025"],
                            ["2", "KIT DE PINCELES", "UND", "120", "$ 1.333.000"],
                        ],
                    ),
                ]
            ],
            2,
        ),
    ],
)
def test_pdf_pipeline_keeps_market_reference_rows_full_under_layout_variants(tmp_path, name, pages, expected_entities):
    pdf_path = build_pdf_with_tables(tmp_path / f"{name}.pdf", pages=pages)

    result = _build_pipeline_with_policy("deterministic_focused").process(pdf_path)

    assert result["acceptance_summary"]["overall_status"] == "accepted"
    assert result["processing_summary"]["entities_extracted"] == expected_entities
    assert result["processing_summary"]["usable_partial_entities"] == 0
    assert result["processing_summary"]["usable_full_entities"] == expected_entities


def test_pdf_pipeline_merges_multipage_market_table_with_dot_thousands(tmp_path):
    header = ["ITEM", "DESCRIPCION DEL BIEN Y/O SERVICIO", "UNIDAD DE MEDIDA", "CANTIDAD", "VALOR MERCADO"]
    pdf_path = build_pdf_with_tables(
        tmp_path / "market_multipage_dot_thousands.pdf",
        pages=[
            [
                PDFTableSpec(
                    heading="4.1.2. Analisis de Precios",
                    rows=[
                        header,
                        ["1", "TELAR METALICO", "UND", "60", "$ 1.563.025"],
                        ["2", "VINILOS ACRILICOS", "UND", "100", "$ 1.200.000"],
                    ],
                )
            ],
            [
                PDFTableSpec(
                    heading="Cotizacion proveedor 2",
                    repeat_header=False,
                    rows=[
                        ["3", "KIT DE PINCELES", "UND", "120", "$ 1.333.000"],
                        ["4", "TEMPERA ESCOLAR", "UND", "80", "$ 1.100.500"],
                    ],
                )
            ],
        ],
    )

    result = _build_pipeline_with_policy("deterministic_focused").process(pdf_path)

    assert result["acceptance_summary"]["overall_status"] == "accepted"
    assert result["processing_summary"]["entities_extracted"] == 4
    assert result["processing_summary"]["usable_partial_entities"] == 0
    assert result["pages"][0]["detected_regions"][0]["source_pages"] == [1, 2]


def test_pdf_pipeline_detects_market_value_total_clues_without_reclassifying_in_extraction(tmp_path):
    pdf_path = build_pdf_with_tables(
        tmp_path / "market_total_with_footer.pdf",
        pages=[
            [
                PDFTableSpec(
                    heading="4.1.2. Analisis de Precios",
                    rows=[
                        ["ITEM", "DESCRIPCION DEL BIEN Y/O SERVICIO", "UNIDAD DE MEDIDA", "CANTIDAD", "VALOR MERCADO"],
                        ["1", "CHAQUIRA CHECA MATE AZUL", "LB", "2", "$ 126.672"],
                        ["2", "CHAQUIRA MIYUKI NARANJA", "FRASCO", "32", "$ 232.605"],
                        ["3", "KIT DE PINCELES", "UND", "4", "$ 100.000"],
                        ["TOTAL", "", "", "", "$ 459.277"],
                    ],
                )
            ]
        ],
    )

    result = _build_pipeline_with_policy("deterministic_focused").process(pdf_path)

    assert result["acceptance_summary"]["overall_status"] == "accepted"
    assert result["processing_summary"]["entities_extracted"] == 3
    region = result["pages"][0]["detected_regions"][0]
    assert "precio_referencia" in region["columns"]
    assert "valor_total" not in region["columns"]
    assert region["extraction_clues"]["footer_totals"]
    first = result["extracted_entities"][0]
    assert first["raw_data"]["precio_referencia"] == "$ 126.672"
    assert first["raw_data"]["valor_total"] is None
