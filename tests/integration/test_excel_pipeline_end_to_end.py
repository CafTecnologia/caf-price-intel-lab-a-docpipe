from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook

from docpipe.application.excel_pipeline import ExcelDocumentPipeline


def test_pipeline_processes_xlsx_with_offset_header(tmp_path: Path, sample_config):
    workbook = Workbook()
    ws = workbook.active
    ws.title = "Items"
    ws["A1"] = "Entidad Demo"
    ws.merge_cells("A1:D1")
    ws["A4"] = "Detalle"
    ws["B4"] = "Cantidad"
    ws["C4"] = "U.M"
    ws["D4"] = "Precio Unitario"
    ws["A5"] = "Disco duro SSD 1TB"
    ws["B5"] = "2"
    ws["C5"] = "un"
    ws["D5"] = "1.250,50"
    ws["A6"] = "Mouse ergonomico"
    ws["B6"] = 5
    ws["C6"] = "UND"
    ws["D6"] = "25.5"
    ws["A7"] = "Subtotal"

    ws2 = workbook.create_sheet("Resumen")
    ws2["A1"] = "No procesar"

    file_path = tmp_path / "licitacion.xlsx"
    workbook.save(file_path)

    pipeline = ExcelDocumentPipeline(config=sample_config)
    result = pipeline.process(file_path)

    assert result["processing_summary"]["entities_extracted"] == 2
    assert result["sheets"][0]["detected_regions"][0]["range"] == "A4:D7"
    assert result["sheets"][0]["detected_regions"][0]["classification"] == "usable_full"
    assert result["extracted_entities"][0]["mapped_data"]["descripcion"] == "Disco duro SSD 1TB"
    assert result["extracted_entities"][0]["mapped_data"]["cantidad"] == "2"
    assert result["extracted_entities"][0]["mapped_data"]["unidad"] == "un"
    assert result["extracted_entities"][0]["mapped_data"]["precio_unitario"] == "1.250,50"
    assert result["extracted_entities"][0]["source"]["headers"]["descripcion"] == "Detalle"
    assert result["extracted_entities"][0]["classification"] == "usable_full"
    assert result["acceptance_summary"]["overall_status"] == "accepted"
    assert result["sheets"][1]["status"] == "skipped"


def test_pipeline_processes_csv_example(sample_config):
    root = Path(__file__).resolve().parents[2]
    pipeline = ExcelDocumentPipeline(config=sample_config)
    result = pipeline.process(root / "examples" / "sample_procurement.csv")

    assert result["processing_summary"]["entities_extracted"] == 2
    assert result["extracted_entities"][1]["mapped_data"]["unidad"] == "UN"
    assert any(event["stage"] == "serialization" for event in result["processing_log"])
    assert result["acceptance_summary"]["entity_counts"]["usable_full"] == 2


def test_pipeline_marks_partial_when_description_exists_without_value(tmp_path: Path, sample_config):
    workbook = Workbook()
    ws = workbook.active
    ws.title = "Items Parciales"
    ws["A3"] = "Descripcion"
    ws["A4"] = "Cable HDMI 2m"
    ws["A5"] = "Base refrigerante"

    file_path = tmp_path / "parcial.xlsx"
    workbook.save(file_path)

    pipeline = ExcelDocumentPipeline(config=sample_config)
    result = pipeline.process(file_path)

    assert result["processing_summary"]["entities_extracted"] == 2
    assert result["sheets"][0]["detected_regions"][0]["classification"] == "usable_partial"
    assert result["extracted_entities"][0]["classification"] == "usable_partial"
    assert result["extracted_entities"][0]["acceptance"]["has_description"] is True
    assert result["extracted_entities"][0]["acceptance"]["has_economic_value"] is False
    assert result["acceptance_summary"]["overall_status"] == "partial_review"
    assert any(
        warning["code"] == "missing_economic_value"
        for warning in result["extracted_entities"][0]["validation"]["warnings"]
    )


def test_pipeline_rejects_noise_table_without_description_or_value(tmp_path: Path, sample_config):
    workbook = Workbook()
    ws = workbook.active
    ws.title = "Proveedores"
    ws["A2"] = "Proveedor"
    ws["B2"] = "NIT"
    ws["A3"] = "ACME SAS"
    ws["B3"] = "900123"

    file_path = tmp_path / "ruido.xlsx"
    workbook.save(file_path)

    pipeline = ExcelDocumentPipeline(config=sample_config)
    result = pipeline.process(file_path)

    assert result["processing_summary"]["entities_extracted"] == 0
    assert result["acceptance_summary"]["overall_status"] == "rejected"
    assert result["sheets"][0]["detected_regions"] == []
    assert "No table-like regions detected" in result["sheets"][0]["warnings"]


def test_pipeline_uses_visible_quantity_and_long_technical_description_as_base_description(
    tmp_path: Path, sample_config
):
    workbook = Workbook()
    ws = workbook.active
    ws.title = "Comparativo"
    ws["A1"] = "ITEM"
    ws["B1"] = "DESCRIPCION DETALLADA FICHA TÉCNICA"
    ws["C1"] = "CANTIDADES SOLICITADAS"
    ws["D1"] = "CANTIDADES REALES PARA INICIAR EL PROCESO DESPUES DEL ESTUDIO DE MERCADO"
    ws["E1"] = "PREC. TOTAL CON IVA"
    ws.column_dimensions["C"].hidden = True

    ws["A2"] = 1
    ws["B2"] = "Embudos de separación de 125 ml con llave y tapa"
    ws["C2"] = 999
    ws["D2"] = 1
    ws["E2"] = 204828.75

    file_path = tmp_path / "visible_quantity.xlsx"
    workbook.save(file_path)

    pipeline = ExcelDocumentPipeline(config=sample_config)
    result = pipeline.process(file_path)

    assert result["processing_summary"]["entities_extracted"] == 1
    entity = result["extracted_entities"][0]
    assert entity["classification"] == "usable_full"
    assert entity["mapped_data"]["descripcion"] == "Embudos de separación de 125 ml con llave y tapa"
    assert entity["mapped_data"]["cantidad"] == 1
    assert entity["mapped_data"]["valor_total"] == 204828.75
    assert entity["source"]["headers"]["descripcion"] == "DESCRIPCION DETALLADA FICHA TÉCNICA"
    assert entity["source"]["headers"]["cantidad"] == "CANTIDADES REALES PARA INICIAR EL PROCESO DESPUES DEL ESTUDIO DE MERCADO"
    region_columns = result["sheets"][0]["detected_regions"][0]["columns"]
    assert region_columns["cantidad"]["column"] == "D"


def test_pipeline_skips_group_headers_and_merges_continuation_rows(tmp_path: Path, sample_config):
    workbook = Workbook()
    ws = workbook.active
    ws.title = "OFERTA"
    ws["B4"] = "ITEM"
    ws["C4"] = "DESCRIPCION"
    ws["D4"] = "UNIDAD DE MEDIDA"
    ws["E4"] = "CANTIDAD"
    ws["F4"] = "PRECIO REDONDEADO PRECIO DE REFERENCIA"

    ws["B5"] = 1
    ws["C5"] = "KONICA MINOLTA BITZUB 363"
    ws.merge_cells("C5:E5")
    ws["F5"] = "VALOR INCLUIDO IVA"

    ws["B6"] = "2.1"
    ws["C6"] = "KONICA MINOLTA BITZUB 363 Toner Original"
    ws["D6"] = "Unidad"
    ws["E6"] = 1
    ws["F6"] = 390911

    ws["C7"] = "Tn414 Tn-414 - ORIGINAL"

    file_path = tmp_path / "grouped_catalog.xlsx"
    workbook.save(file_path)

    pipeline = ExcelDocumentPipeline(config=sample_config)
    result = pipeline.process(file_path)

    assert result["processing_summary"]["entities_extracted"] == 1
    entity = result["extracted_entities"][0]
    assert entity["mapped_data"]["numero_item"] == "2.1"
    assert "KONICA MINOLTA BITZUB 363" in entity["mapped_data"]["descripcion"]
    assert "Tn414 Tn-414 - ORIGINAL" in entity["mapped_data"]["descripcion"]
    assert entity["mapped_data"]["precio_unitario"] == 390911
    assert entity["classification"] == "usable_full"


def test_pipeline_detects_multirow_headers_with_commercial_name_and_average_price(tmp_path: Path, sample_config):
    workbook = Workbook()
    ws = workbook.active
    ws.title = "Hoja2"

    ws["A1"] = "ÍTEM"
    ws["B1"] = "Nombre Comercial del Producto"
    ws["C1"] = "Unidad de medida"
    ws["D1"] = "Cantidad"
    ws["E1"] = "PROMEDIO"
    ws.merge_cells("A1:A2")
    ws.merge_cells("B1:B2")
    ws.merge_cells("C1:C2")
    ws.merge_cells("D1:D2")
    ws.merge_cells("E1:H1")

    ws["E2"] = "VALOR UNITARIO SIN IVA (PROMEDIO)"
    ws["F2"] = "VALOR IVA (PROMEDIO)"
    ws["G2"] = "VALOR UNITARIO CON IVA (PROMEDIO)"
    ws["H2"] = "VALOR TOTAL CON IVA (PROMEDIO)"

    ws["A3"] = 1
    ws["B3"] = "IMPRESORA 3D BAMBU LAB P1S COMBO"
    ws["C3"] = "Unidad"
    ws["D3"] = 1
    ws["E3"] = 7602150
    ws["F3"] = 1444409
    ws["G3"] = 9046559
    ws["H3"] = 9046559

    file_path = tmp_path / "multirow_header.xlsx"
    workbook.save(file_path)

    pipeline = ExcelDocumentPipeline(config=sample_config)
    result = pipeline.process(file_path)

    assert result["processing_summary"]["entities_extracted"] == 1
    assert result["acceptance_summary"]["overall_status"] == "accepted"
    region = result["sheets"][0]["detected_regions"][0]
    assert region["classification"] == "usable_full"
    assert region["header_row"] == 2
    entity = result["extracted_entities"][0]
    assert entity["source"]["headers"]["descripcion"] == "Nombre Comercial del Producto"
    assert entity["source"]["headers"]["precio_unitario"] == "VALOR UNITARIO SIN IVA (PROMEDIO)"
    assert entity["mapped_data"]["descripcion"] == "IMPRESORA 3D BAMBU LAB P1S COMBO"
    assert entity["mapped_data"]["precio_unitario"] == 7602150


def test_pipeline_reuses_previous_sheet_bindings_for_continuation_sheets_without_headers(
    tmp_path: Path, sample_config
):
    workbook = Workbook()
    ws1 = workbook.active
    ws1.title = "Table 1"
    ws1["A2"] = "ÍTEM"
    ws1["B2"] = "DESCRIPCION"
    ws1["C2"] = "UNIDAD"
    ws1["D2"] = "CANTIDAD"
    ws1["E2"] = "VALOR TOTAL IVA NO INCLUIDO"
    ws1["A3"] = 1
    ws1["B3"] = "Cable THHN 12 AWG"
    ws1["C3"] = "UNIDAD"
    ws1["D3"] = 100
    ws1["E3"] = 250000

    ws2 = workbook.create_sheet("Table 2")
    ws2["A1"] = 2
    ws2["B1"] = "Tomacorriente doble con polo a tierra"
    ws2["C1"] = "UNIDAD"
    ws2["D1"] = 25
    ws2["E1"] = 125000
    ws2["A2"] = 3
    ws2["B2"] = "Interruptor sencillo"
    ws2["C2"] = "UNIDAD"
    ws2["D2"] = 30
    ws2["E2"] = 90000

    file_path = tmp_path / "continuation_without_headers.xlsx"
    workbook.save(file_path)

    pipeline = ExcelDocumentPipeline(config=sample_config)
    result = pipeline.process(file_path)

    assert result["processing_summary"]["entities_extracted"] == 3
    assert result["processing_summary"]["usable_full_entities"] == 3
    sheet_two_region = result["sheets"][1]["detected_regions"][0]
    assert sheet_two_region["classification"] == "usable_full"
    assert sheet_two_region["header_row"] == 0
    assert any("Continuation sheet detected" in warning for warning in sheet_two_region["warnings"])
    second_sheet_entities = [
        entity for entity in result["extracted_entities"] if entity["source"]["sheet_name"] == "Table 2"
    ]
    assert len(second_sheet_entities) == 2
    assert second_sheet_entities[0]["mapped_data"]["valor_total"] == 125000
    assert second_sheet_entities[1]["mapped_data"]["valor_total"] == 90000
