import json

from docpipe.core.models import CellData
from docpipe.core.config import load_pipeline_config
from docpipe.excel.extraction.header_mapper import map_headers
from docpipe.web.app import DEFAULT_CONFIG_PATH


def test_map_irregular_headers(sample_config):
    entity = sample_config.entities[0]
    row_cells = [
        CellData(row=4, column_index=1, value="Detalle del item"),
        CellData(row=4, column_index=2, value="Cant."),
        CellData(row=4, column_index=3, value="U.M"),
        CellData(row=4, column_index=4, value="Valor unitario"),
    ]

    result = map_headers(row_cells=row_cells, entity_config=entity, sheet_name="Items")

    assert result.matched_fields == 4
    assert result.bindings["descripcion"].column_index == 1
    assert result.bindings["cantidad"].column_index == 2
    assert result.bindings["unidad"].column_index == 3
    assert result.bindings["precio_unitario"].column_index == 4
    assert result.average_confidence >= 0.8


def test_description_does_not_bind_to_quantity_header(sample_config):
    entity = sample_config.entities[0]
    row_cells = [
        CellData(row=5, column_index=1, value="ITEM"),
        CellData(row=5, column_index=2, value="DESCRIPCION DETALLADA FICHA TECNICA"),
        CellData(row=5, column_index=3, value="UNIDAD DE MEDIDA"),
        CellData(
            row=5,
            column_index=4,
            value="CANTIDADES REALES PARA INICIAR EL PROCESO DESPUES DEL ESTUDIO DE MERCADO",
        ),
        CellData(row=5, column_index=5, value="PREC. TOTAL CON IVA"),
    ]

    result = map_headers(row_cells=row_cells, entity_config=entity, sheet_name="Hoja1")

    assert result.bindings["descripcion"].column_index == 2
    assert result.bindings["cantidad"].column_index == 4


def test_description_maps_nombre_del_elemento(sample_config):
    entity = sample_config.entities[0]
    row_cells = [
        CellData(row=1, column_index=1, value="ITEM"),
        CellData(row=1, column_index=2, value="NOMBRE DEL ELEMENTO"),
        CellData(row=1, column_index=3, value="Unidad de medida"),
        CellData(row=1, column_index=4, value="Cantidad"),
        CellData(row=1, column_index=5, value="VALOR UNITARIO SIN IVA"),
    ]

    result = map_headers(row_cells=row_cells, entity_config=entity, sheet_name="Hoja1")

    assert result.bindings["descripcion"].column_index == 2


def test_detailed_specs_header_maps_to_description(sample_config):
    raw_config = DEFAULT_CONFIG_PATH.read_text(encoding="utf-8")
    entity = load_pipeline_config(data=json.loads(raw_config)).entities[0]
    row_cells = [
        CellData(row=6, column_index=1, value="ITEM"),
        CellData(row=6, column_index=2, value="ESPECIFICACIONES TÉCNICAS DETALLADAS"),
        CellData(row=6, column_index=3, value="Und."),
        CellData(row=6, column_index=4, value="CANT."),
        CellData(row=6, column_index=5, value="VALOR UNITARIO ANTES DE IVA"),
        CellData(row=6, column_index=6, value="VALOR TOTAL ANTES DEL IVA"),
    ]

    result = map_headers(row_cells=row_cells, entity_config=entity, sheet_name="INSUMOS ESPECIALIZADOS")

    assert result.bindings["descripcion"].column_index == 2
    assert result.bindings["unidad"].column_index == 3
    assert result.bindings["cantidad"].column_index == 4


def test_adjusted_quantities_header_maps_to_quantity_not_total(sample_config):
    raw_config = DEFAULT_CONFIG_PATH.read_text(encoding="utf-8")
    entity = load_pipeline_config(data=json.loads(raw_config)).entities[0]
    row_cells = [
        CellData(row=2, column_index=1, value="ITEM"),
        CellData(row=2, column_index=2, value="NOMBRE ELEMENTO"),
        CellData(row=2, column_index=3, value="DESCRIPCIÓN"),
        CellData(row=2, column_index=5, value="CANTIDADES AJUSTADAS"),
        CellData(row=2, column_index=6, value="UNIDAD"),
        CellData(row=2, column_index=7, value="VALOR UNITARIO SIN IVA"),
        CellData(row=2, column_index=10, value="TOTAL (SUBTOTAL X CANTIDAD)"),
    ]

    result = map_headers(row_cells=row_cells, entity_config=entity, sheet_name="Hoja2")

    assert result.bindings["cantidad"].column_index == 5
    assert result.bindings["valor_total"].column_index == 10


def test_multirow_prefixed_headers_do_not_bind_elemento_as_valor_total(sample_config):
    entity = sample_config.entities[0]
    row_cells = [
        CellData(row=3, column_index=1, value="Valor total con ajuste de cantidades NECESIDAD DE LA ENTIDAD No. item"),
        CellData(row=3, column_index=2, value="Valor total con ajuste de cantidades NECESIDAD DE LA ENTIDAD ELEMENTO"),
        CellData(row=3, column_index=3, value="Valor total con ajuste de cantidades NECESIDAD DE LA ENTIDAD DESCRIPCION TECNICA"),
        CellData(row=3, column_index=4, value="Valor total con ajuste de cantidades NECESIDAD DE LA ENTIDAD UNIDAD DE MEDIDA"),
        CellData(row=3, column_index=5, value="Valor total con ajuste de cantidades NECESIDAD DE LA ENTIDAD CANTIDADES NECESIDAD REAL"),
        CellData(row=3, column_index=8, value="Valor total con ajuste de cantidades PRECIO DE REFERENCIA VALOR UNITARIO ANTES IVA"),
    ]

    result = map_headers(row_cells=row_cells, entity_config=entity, sheet_name="Table 1")

    assert result.bindings["numero_item"].column_index == 1
    assert result.bindings["descripcion"].column_index == 2
    assert result.bindings["ficha_tecnica"].column_index == 3
    assert result.bindings["unidad"].column_index == 4
    assert result.bindings["cantidad"].column_index == 5
    assert result.bindings["precio_unitario"].column_index == 8
    assert "valor_total" not in result.bindings


def test_contracting_headers_map_semantically_related_columns(sample_config):
    config = load_pipeline_config(
        data={
            "version": "1.0",
            "sheet_selection": {"min_non_empty_rows": 1},
            "ai_assist": {"enabled": False},
            "entities": [
                {
                    "entity_type": "item",
                    "fields": {
                        "descripcion": {"aliases": ["descripcion", "descripcion del bien y o servicio"], "role": "description", "required": True},
                        "cantidad": {"aliases": ["cantidad", "necesidad"], "role": "quantity"},
                        "unidad": {"aliases": ["unidad", "unidad medida"], "role": "auxiliary"},
                        "precio_unitario": {"aliases": ["precio unitario", "precio unitario de referencia"], "role": "economic"},
                        "numero_item": {"aliases": ["item"], "role": "item_ref"},
                    },
                }
            ],
        }
    )
    entity = config.entities[0]
    row_cells = [
        CellData(row=7, column_index=1, value="ITEM"),
        CellData(row=7, column_index=2, value="CÓDIGO DANE"),
        CellData(row=7, column_index=3, value="DESCRIPCIÓN DEL BIEN Y/O SERVICIO"),
        CellData(row=7, column_index=4, value="UNIDAD MEDIDA"),
        CellData(row=7, column_index=5, value="EXISTENCIAS"),
        CellData(row=7, column_index=6, value="NECESIDAD"),
        CellData(row=7, column_index=7, value="UNSPSC"),
        CellData(row=7, column_index=8, value="PRECIO UNITARIO DE REFERENCIA"),
    ]

    result = map_headers(row_cells=row_cells, entity_config=entity, sheet_name="Hoja1")

    assert result.bindings["numero_item"].column_index == 1
    assert result.bindings["descripcion"].column_index == 3
    assert result.bindings["unidad"].column_index == 4
    assert result.bindings["cantidad"].column_index == 6
    assert result.bindings["precio_unitario"].column_index == 8
