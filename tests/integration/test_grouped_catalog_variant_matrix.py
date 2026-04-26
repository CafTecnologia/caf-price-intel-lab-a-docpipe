from __future__ import annotations

from itertools import product
from pathlib import Path

from openpyxl import Workbook, load_workbook

from docpipe.application.excel_pipeline import ExcelDocumentPipeline
from docpipe.core.config import load_pipeline_config
from docpipe.testing.golden import compare_case_to_golden


ROOT = Path(__file__).resolve().parents[2]
BUSINESS_FIELDS = ("numero_item", "descripcion", "unidad", "cantidad", "precio_unitario")
EXPECTED_ENTITIES = [
    {
        "numero_item": "2.1",
        "descripcion": "KONICA MINOLTA BITZUB 363 Toner Original\nTn414 Tn-414 - ORIGINAL",
        "unidad": "Unidad",
        "cantidad": 1,
        "precio_unitario": 390911,
    },
    {
        "numero_item": "3.1",
        "descripcion": "Epson L355 T6642 - ORIGINAL",
        "unidad": "Botella x 70 Ml",
        "cantidad": 1,
        "precio_unitario": 55577,
    },
    {
        "numero_item": "3.2",
        "descripcion": "Epson L355 T6643 - ORIGINAL",
        "unidad": "Botella x 70 Ml",
        "cantidad": 1,
        "precio_unitario": 55577,
    },
]


def test_grouped_catalog_variant_matrix(tmp_path: Path):
    config = load_pipeline_config(ROOT / "config" / "excel_items.rules.json")
    pipeline = ExcelDocumentPipeline(config=config)

    offsets = [0, 2, 5]
    left_offsets = [0, 1]
    title_rows = [0, 2]
    blank_rows = [0, 1]
    merge_group_rows = [False, True]
    alias_headers = [False, True]
    formatted_currency = [False, True]
    decorative_sheet = [False]

    variant_count = 0
    for combination in product(
        offsets,
        left_offsets,
        title_rows,
        blank_rows,
        merge_group_rows,
        alias_headers,
        formatted_currency,
        decorative_sheet,
    ):
        variant_count += 1
        (
            top_offset,
            left_offset,
            extra_title_rows,
            blank_between_groups,
            merge_group_row,
            use_alias_headers,
            use_formatted_currency,
            add_decorative_sheet,
        ) = combination
        workbook = _build_grouped_catalog_workbook(
            top_offset=top_offset,
            left_offset=left_offset,
            extra_title_rows=extra_title_rows,
            blank_between_groups=blank_between_groups,
            merge_group_row=merge_group_row,
            use_alias_headers=use_alias_headers,
            use_formatted_currency=use_formatted_currency,
            add_decorative_sheet=add_decorative_sheet,
        )
        file_path = tmp_path / f"grouped_variant_{variant_count}.xlsx"
        workbook.save(file_path)

        actual = pipeline.process(file_path)
        report = compare_case_to_golden(
            actual_result=actual,
            expected_case={
                "file_name": file_path.name,
                "expected": {
                    "entities_extracted": len(EXPECTED_ENTITIES),
                    "acceptance_status": "accepted",
                    "processed_sheets": ["OFERTA"] if not add_decorative_sheet else ["OFERTA"],
                    "required_headers": [],
                },
            },
            expected_entities=EXPECTED_ENTITIES,
            business_fields=BUSINESS_FIELDS,
        )
        assert report.passed, {
            "variant": variant_count,
            "params": {
                "top_offset": top_offset,
                "left_offset": left_offset,
                "extra_title_rows": extra_title_rows,
                "blank_between_groups": blank_between_groups,
                "merge_group_row": merge_group_row,
                "use_alias_headers": use_alias_headers,
                "use_formatted_currency": use_formatted_currency,
                "add_decorative_sheet": add_decorative_sheet,
            },
            "report": report.to_dict(),
        }

    assert 100 <= variant_count <= 300


def _build_grouped_catalog_workbook(
    *,
    top_offset: int,
    left_offset: int,
    extra_title_rows: int,
    blank_between_groups: int,
    merge_group_row: bool,
    use_alias_headers: bool,
    use_formatted_currency: bool,
    add_decorative_sheet: bool,
) -> Workbook:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "OFERTA"

    current_row = 1 + top_offset
    if extra_title_rows:
        for index in range(extra_title_rows):
            sheet.cell(current_row, 2 + left_offset, f"FORMULARIO DE PRUEBA {index + 1}")
            current_row += 1

    headers = {
        "item": "# Item" if use_alias_headers else "ITEM",
        "descripcion": "Detalle" if use_alias_headers else "DESCRIPCION",
        "unidad": "U.M" if use_alias_headers else "UNIDAD DE MEDIDA",
        "cantidad": "Cant." if use_alias_headers else "CANTIDAD",
        "precio": "Valor unitario" if use_alias_headers else "PRECIO REDONDEADO PRECIO DE REFERENCIA",
    }

    header_row = current_row
    sheet.cell(header_row, 2 + left_offset, headers["item"])
    sheet.cell(header_row, 3 + left_offset, headers["descripcion"])
    sheet.cell(header_row, 4 + left_offset, headers["unidad"])
    sheet.cell(header_row, 5 + left_offset, headers["cantidad"])
    sheet.cell(header_row, 6 + left_offset, headers["precio"])
    current_row += 1

    current_row = _write_group(
        sheet,
        current_row=current_row,
        left_offset=left_offset,
        group_number=1,
        group_title="KONICA MINOLTA BITZUB 363",
        item_number="2.1",
        item_description="KONICA MINOLTA BITZUB 363 Toner Original",
        continuation_description="Tn414 Tn-414 - ORIGINAL",
        unidad="Unidad",
        cantidad=1,
        precio=390911,
        merge_group_row=merge_group_row,
        use_formatted_currency=use_formatted_currency,
    )
    current_row += blank_between_groups
    current_row = _write_group(
        sheet,
        current_row=current_row,
        left_offset=left_offset,
        group_number=3,
        group_title="EPSON L355",
        item_number="3.1",
        item_description="Epson L355 T6642 - ORIGINAL",
        continuation_description=None,
        unidad="Botella x 70 Ml",
        cantidad=1,
        precio=55577,
        merge_group_row=merge_group_row,
        use_formatted_currency=use_formatted_currency,
    )
    current_row = _write_child_item(
        sheet,
        current_row=current_row,
        left_offset=left_offset,
        item_number="3.2",
        description="Epson L355 T6643 - ORIGINAL",
        unidad="Botella x 70 Ml",
        cantidad=1,
        precio=55577,
        use_formatted_currency=use_formatted_currency,
    )

    if add_decorative_sheet:
        extra = workbook.create_sheet("Resumen irrelevante")
        extra["A1"] = "No procesar"
        extra["A2"] = "Proveedor"
        extra["B2"] = "Demo SAS"

    return workbook


def _write_group(
    sheet,
    *,
    current_row: int,
    left_offset: int,
    group_number: int,
    group_title: str,
    item_number: str,
    item_description: str,
    continuation_description: str | None,
    unidad: str,
    cantidad: int,
    precio: int,
    merge_group_row: bool,
    use_formatted_currency: bool,
) -> int:
    sheet.cell(current_row, 2 + left_offset, group_number)
    sheet.cell(current_row, 3 + left_offset, group_title)
    if merge_group_row:
        sheet.merge_cells(
            start_row=current_row,
            start_column=3 + left_offset,
            end_row=current_row,
            end_column=5 + left_offset,
        )
    current_row += 1
    current_row = _write_child_item(
        sheet,
        current_row=current_row,
        left_offset=left_offset,
        item_number=item_number,
        description=item_description,
        unidad=unidad,
        cantidad=cantidad,
        precio=precio,
        use_formatted_currency=use_formatted_currency,
    )
    if continuation_description:
        sheet.cell(current_row, 3 + left_offset, continuation_description)
        current_row += 1
    return current_row


def _write_child_item(
    sheet,
    *,
    current_row: int,
    left_offset: int,
    item_number: str,
    description: str,
    unidad: str,
    cantidad: int,
    precio: int,
    use_formatted_currency: bool,
) -> int:
    sheet.cell(current_row, 2 + left_offset, item_number)
    sheet.cell(current_row, 3 + left_offset, description)
    sheet.cell(current_row, 4 + left_offset, unidad)
    sheet.cell(current_row, 5 + left_offset, cantidad)
    price_cell = sheet.cell(current_row, 6 + left_offset, precio)
    if use_formatted_currency:
        price_cell.number_format = '"$"#,##0.00'
    return current_row + 1
