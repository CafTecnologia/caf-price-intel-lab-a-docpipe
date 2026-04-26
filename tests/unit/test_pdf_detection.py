from __future__ import annotations

from docpipe.core.models import CellData, ColumnBinding, DetectedRegion, SheetData
from docpipe.core.usability import UsabilityAssessment
from docpipe.pdf.detection.section_detector import assign_sections_to_tables, detect_sections
from docpipe.pdf.detection.table_ranker import rank_table_candidate
from docpipe.pdf.extraction.clues import analyze_region_clues
from docpipe.pdf.layout.page_layout import _looks_like_document_header_table, _looks_like_single_row_candidate
from docpipe.pdf.models import PDFBlock, PDFDocumentData, PDFPageData, PDFSectionCandidate, PDFTableCandidate
from docpipe.pdf.pdf_pipeline import _policy_mode, _select_focus_pages, _should_skip_partial_region_extraction
from docpipe.pdf.reconstruction.table_reconstructor import SyntheticSheetBundle, build_synthetic_sheet, merge_multipage_candidates


def test_detect_sections_finds_procurement_headings():
    document = PDFDocumentData(
        file_name="demo.pdf",
        file_path="demo.pdf",
        extension=".pdf",
        size_bytes=1234,
        page_count=1,
        metadata={},
        pages=[
            PDFPageData(
                page_number=1,
                width=612,
                height=792,
                text="ESTUDIO DE MERCADO",
                blocks=[
                    PDFBlock(
                        page_number=1,
                        block_id="b1",
                        text="ESTUDIO DE MERCADO",
                        bbox=(48, 72, 260, 94),
                    )
                ],
            )
        ],
    )

    sections = detect_sections(document)

    assert len(sections) == 1
    assert sections[0].title == "ESTUDIO DE MERCADO"
    assert "estudio de mercado" in sections[0].matched_keywords
    assert sections[0].score >= 0.65


def test_assign_sections_to_tables_prefers_latest_heading_above_table():
    table = PDFTableCandidate(
        table_id="p1_t1",
        page_start=1,
        page_end=1,
        rows=[["ITEM", "DESCRIPCION"], ["1", "Mouse USB"]],
        bbox=(40, 140, 400, 260),
        source_pages=[1],
    )
    sections = [
        PDFSectionCandidate("s1", 1, "INTRODUCCION", (30, 60, 220, 80), [], 0.4),
        PDFSectionCandidate("s2", 1, "ESTUDIO DE MERCADO", (30, 100, 260, 120), ["estudio de mercado"], 0.95),
    ]

    assigned = assign_sections_to_tables([table], sections)

    assert assigned[0].section_title == "ESTUDIO DE MERCADO"
    assert assigned[0].section_id == "s2"


def test_rank_table_candidate_prioritizes_full_tables():
    full_candidate = PDFTableCandidate("p1_t1", 1, 1, rows=[["h"], ["v"]], section_title="ESTUDIO", source_pages=[1])
    partial_candidate = PDFTableCandidate("p1_t2", 1, 1, rows=[["h"], ["v"]], source_pages=[1])
    noisy_candidate = PDFTableCandidate("p1_t3", 1, 1, rows=[["h"], ["v"]], warnings=["subtotal row"], source_pages=[1])

    full_score = rank_table_candidate(
        full_candidate,
        classification="usable_full",
        matched_fields=["descripcion", "cantidad", "precio_referencia"],
        row_count=8,
    )
    partial_score = rank_table_candidate(
        partial_candidate,
        classification="usable_partial",
        matched_fields=["descripcion", "cantidad"],
        row_count=4,
    )
    noisy_score = rank_table_candidate(
        noisy_candidate,
        classification="not_usable",
        matched_fields=[],
        row_count=2,
    )

    assert full_score > partial_score > noisy_score


def test_focus_pages_include_early_and_late_relevant_windows():
    sections = [
        PDFSectionCandidate("s1", 2, "4. Estudio de mercado 12", (0, 0, 10, 10), ["estudio de mercado"], 0.75),
        PDFSectionCandidate("s1b", 29, "10.11 ESPECIFICACIONES TÉCNICAS", (0, 0, 10, 10), ["especificaciones tecnicas"], 0.92),
        PDFSectionCandidate("s2", 22, "4. Estudio de mercado", (0, 0, 10, 10), ["estudio de mercado"], 0.75),
        PDFSectionCandidate("s3", 22, "4.1.2. Análisis de Precios", (0, 0, 10, 10), ["análisis de precios"], 0.8),
        PDFSectionCandidate("s4", 53, "1. CRITERIOS DE EVALUACIÓN", (0, 0, 10, 10), ["estudio de mercado", "analisis del sector"], 0.8),
    ]

    pages = _select_focus_pages(75, sections, policy="deterministic_focused")

    assert 22 in pages
    assert 29 in pages
    assert 30 in pages
    assert 34 in pages
    assert 53 in pages


def test_select_focus_pages_baseline_scans_everything():
    pages = _select_focus_pages(5, [], policy="deterministic_baseline")
    assert pages == {1, 2, 3, 4, 5}


def test_policy_mode_labels_are_stable():
    assert _policy_mode("deterministic_baseline") == "deterministic_baseline"
    assert _policy_mode("ai_measured") == "ai_measured_ready"
    assert _policy_mode("ai_aggressive") == "ai_aggressive_ready"


def test_partial_description_only_pdf_region_is_skipped():
    region = DetectedRegion(
        sheet_name="PDF p30_t2",
        sheet_index=29,
        entity_type="item",
        start_row=2,
        end_row=20,
        start_col=1,
        end_col=2,
        header_row=2,
        confidence=0.82,
        columns=[ColumnBinding("descripcion", 2, "especificación", 0.82, "especificacion tecnica")],
        usability=UsabilityAssessment("usable_partial", True, False, False, []),
    )

    assert _should_skip_partial_region_extraction(region) is True


def test_merge_candidates_allows_continuation_pages_without_repeated_header():
    left = PDFTableCandidate(
        table_id="p22_t1",
        page_start=22,
        page_end=22,
        rows=[
            ["DESCRIPCION", "UNIDAD", "CANTIDAD", "VALOR MERCADO"],
            ["Item A", "UND", "2", "$ 100"],
        ],
        section_title="Analisis de Precios",
        source_pages=[22],
    )
    right = PDFTableCandidate(
        table_id="p23_t1",
        page_start=23,
        page_end=23,
        rows=[
            ["continuacion del detalle tecnico del item anterior", "", "", ""],
            ["Item B", "UND", "3", "$ 120"],
        ],
        section_title="Cotización #2 Proveedor",
        source_pages=[23],
    )

    merged = merge_multipage_candidates([left, right])

    assert len(merged) == 1
    assert merged[0].page_end == 23
    assert merged[0].source_pages == [22, 23]


def test_merge_candidates_allows_item_rows_on_headerless_continuation_pages():
    left = PDFTableCandidate(
        table_id="p12_t2",
        page_start=12,
        page_end=12,
        rows=[
            ["", "ITEM", "RUBRO", "DESCRIPCION", "FICHA TECNICA", "CANT", ""],
            ["", "21", "02-01", "CAJA DE HERRAMIENTAS", "Detalle item 21", "2", ""],
            ["", "22", "02-01", "JUEGO DE PINZAS", "Detalle item 22", "2", ""],
        ],
        source_pages=[12],
    )
    right = PDFTableCandidate(
        table_id="p13_t2",
        page_start=13,
        page_end=13,
        rows=[
            ["", "", "", "", "continuación del detalle técnico del item anterior", "", ""],
            ["", "23", "02-01", "MAQUINA DE RECUPERACION", "Detalle item 23", ""],
        ],
        source_pages=[13],
    )

    merged = merge_multipage_candidates([left, right])

    assert len(merged) == 1
    assert merged[0].page_end == 13
    assert merged[0].source_pages == [12, 13]


def test_merge_candidates_allows_repeated_header_even_when_section_title_drifts():
    left = PDFTableCandidate(
        table_id="p1_t1",
        page_start=1,
        page_end=1,
        rows=[
            ["ITEM", "ELEMENTOS", "UNIDAD", "CANT", "VALOR PROMEDIO", "VALOR TOTAL"],
            ["1", "Adaptador", "UND", "51", "$ 321", "$ 16.371"],
        ],
        section_title="VALOR ESTIMADO DEL CONTRATO",
        source_pages=[1],
    )
    right = PDFTableCandidate(
        table_id="p2_t1",
        page_start=2,
        page_end=2,
        rows=[
            ["ITEM", "ELEMENTOS", "UNIDAD", "CANT", "VALOR PROMEDIO", "VALOR TOTAL"],
            ["2", "Reflector", "UND", "3", "$ 225.386", "$ 676.159"],
        ],
        section_title="REFLECTOR TIPO LED",
        source_pages=[2],
    )

    merged = merge_multipage_candidates([left, right])

    assert len(merged) == 1
    assert merged[0].page_end == 2
    assert merged[0].rows[-1][1] == "Reflector"


def test_build_synthetic_sheet_aligns_sparse_pdf_cells_to_header_columns():
    candidate = PDFTableCandidate(
        table_id="p1_t1",
        page_start=1,
        page_end=1,
        rows=[
            ["ITEM", "ELEMENTOS ELECTRICOS", "", "", "UNIDAD", "CANT", "", "", "", "VALOR PROMEDIO", "", "VALOR TOTAL"],
            ["6", "", "CABLE COAXIAL RG59", "", "METRO", "", "305", "", "$ 2.342,00", "", "", "$ 714.310,00"],
        ],
        source_pages=[1],
    )

    bundle = build_synthetic_sheet(candidate)
    row = bundle.sheet.rows[1]

    assert row[1].value == "CABLE COAXIAL RG59"
    assert row[5].value == "305"
    assert row[9].value == "$ 2.342,00"
    assert row[11].value == "$ 714.310,00"


def test_repeated_pdf_header_with_shorter_continuation_keeps_prices_out_of_quantity():
    left = PDFTableCandidate(
        table_id="p1_t1",
        page_start=1,
        page_end=1,
        rows=[
            ["ITEM", "ELEMENTOS", "", "", "UNIDAD", "CANT", "", "", "", "VALOR PROMEDIO", "", "VALOR TOTAL"],
            ["1", "Adaptador", "", "", "UND", "2", "", "", "$ 100", "", "", "$ 200"],
        ],
        source_pages=[1],
    )
    right = PDFTableCandidate(
        table_id="p2_t1",
        page_start=2,
        page_end=2,
        rows=[
            ["ITEM", "ELEMENTOS", "", "", "UNIDAD", "CANT", "", "VALOR PROMEDIO", "", "VALOR TOTAL"],
            ["2", "Reflector", "", "", "UND", "3", "$ 225.386,50", "", "", "$ 676.159,50"],
        ],
        source_pages=[2],
    )

    merged = merge_multipage_candidates([left, right])
    bundle = build_synthetic_sheet(merged[0])
    row = bundle.sheet.rows[-1]

    assert row[5].value == "3"
    assert row[9].value == "$ 225.386,50"
    assert row[11].value == "$ 676.159,50"


def test_pdf_layout_ignores_document_header_table():
    rows = [
        ["", "FUERZA AEROESPACIAL COLOMBIANA", "Código:", "DE-DEAJU-FR-012"],
        ["", "FORMATO ESTUDIOS Y DOCUMENTOS PREVIOS – MÍNIMA CUANTÍA", "Versión N°:", "09"],
        ["", "", "Vigencia:", "13-03-2026"],
    ]

    assert _looks_like_document_header_table(rows) is True


def test_pdf_layout_accepts_single_row_continuation_candidate():
    rows = [["", "", "", "", "continuación del detalle técnico del item", "1", ""]]

    assert _looks_like_single_row_candidate(rows) is True


def test_analyze_region_clues_detects_declared_total_statement():
    candidate = PDFTableCandidate(
        table_id="p22_t1",
        page_start=22,
        page_end=35,
        rows=[],
        section_title="4.1.2. Análisis de Precios",
        source_pages=[22, 35],
    )
    region = DetectedRegion(
        sheet_name="PDF p22_t1",
        sheet_index=21,
        entity_type="item",
        start_row=1,
        end_row=3,
        start_col=1,
        end_col=3,
        header_row=1,
        confidence=0.9,
        columns=[
            ColumnBinding("descripcion", 1, "DESCRIPCION", 0.9, "descripcion"),
            ColumnBinding("cantidad", 2, "CANTIDAD", 0.9, "cantidad"),
            ColumnBinding("precio_referencia", 3, "VALOR MERCADO", 0.9, "precio_referencia"),
        ],
        usability=UsabilityAssessment("usable_full", True, True, True, []),
    )
    bundle = SyntheticSheetBundle(
        sheet=SheetData(
            name="PDF p22_t1",
            index=21,
            rows=[
                [
                    CellData(1, 1, "DESCRIPCION"),
                    CellData(1, 2, "CANTIDAD"),
                    CellData(1, 3, "VALOR MERCADO"),
                ],
                [
                    CellData(2, 1, "Item A"),
                    CellData(2, 2, "2"),
                    CellData(2, 3, "$ 126.672"),
                ],
            ],
        ),
        row_metadata={},
    )
    document = PDFDocumentData(
        file_name="e-sector.pdf",
        file_path="e-sector.pdf",
        extension=".pdf",
        size_bytes=1,
        page_count=35,
        metadata={},
        pages=[
            PDFPageData(page_number=22, width=612, height=792, text="", blocks=[]),
            PDFPageData(
                page_number=35,
                width=612,
                height=792,
                text="El valor estimado por la Institución ... ($48.726.108) incluido IVA.",
                blocks=[
                    PDFBlock(
                        page_number=35,
                        block_id="p35_b17",
                        text="El valor estimado por la Institución de acuerdo el precio del mercado es de un valor de: CUARENTA Y OCHO MILLONES SETECIENTOS VEINTISÉIS MIL CIENTO OCHO PESOS M/CTE ($48.726.108) incluido IVA.",
                        bbox=(40, 300, 500, 380),
                    )
                ],
            ),
        ],
    )

    clues = analyze_region_clues(candidate=candidate, region=region, bundle=bundle, document=document)

    assert "declared_total_detected" in clues["signals"]
    assert clues["declared_totals"][0]["amount"] == 48726108
    assert clues["declared_totals"][0]["page_number"] == 35
