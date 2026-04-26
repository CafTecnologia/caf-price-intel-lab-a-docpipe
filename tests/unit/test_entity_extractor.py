from __future__ import annotations

import json
from types import SimpleNamespace

from docpipe.core.config import load_pipeline_config
from docpipe.excel.extraction.entity_extractor import (
    _classify_row_role,
    _should_merge_as_continuation,
    _should_skip_row,
)
from docpipe.web.app import DEFAULT_CONFIG_PATH


def test_total_keyword_inside_valid_item_description_does_not_skip_row():
    raw_config = json.loads(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))
    config = load_pipeline_config(data=raw_config)
    entity_config = config.entities[0]

    row = {
        "numero_item": "5",
        "descripcion": "Barra disyuntora con longitud total de 10 pulgadas y acabado cromado.",
        "cantidad": "2",
        "unidad": None,
        "precio_unitario": None,
        "valor_total": None,
        "precio_referencia": None,
        "numero_lote": None,
        "ficha_tecnica": None,
        "iva_mode": None,
        "moneda": None,
    }

    assert _should_skip_row(row, entity_config) is False


def test_sparse_total_row_is_still_skipped():
    raw_config = json.loads(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))
    config = load_pipeline_config(data=raw_config)
    entity_config = config.entities[0]

    row = {
        "numero_item": "",
        "descripcion": "Presupuesto total del proceso",
        "cantidad": None,
        "unidad": None,
        "precio_unitario": None,
        "valor_total": None,
        "precio_referencia": None,
        "numero_lote": None,
        "ficha_tecnica": None,
        "iva_mode": None,
        "moneda": None,
    }

    assert _should_skip_row(row, entity_config) is True


def test_placeholder_budget_row_with_item_but_without_description_is_skipped():
    raw_config = json.loads(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))
    config = load_pipeline_config(data=raw_config)
    entity_config = config.entities[0]

    row = {
        "numero_item": "37",
        "descripcion": "",
        "cantidad": "1",
        "unidad": "",
        "precio_unitario": None,
        "valor_total": "0",
        "precio_referencia": None,
        "numero_lote": None,
        "ficha_tecnica": None,
        "iva_mode": None,
        "moneda": None,
    }

    assert _should_skip_row(row, entity_config) is True


def test_placeholder_offer_row_with_zero_description_is_skipped():
    raw_config = json.loads(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))
    config = load_pipeline_config(data=raw_config)
    entity_config = config.entities[0]

    row = {
        "numero_item": "8",
        "descripcion": "0",
        "cantidad": "0",
        "unidad": "0",
        "precio_unitario": "0",
        "valor_total": "0",
        "precio_referencia": None,
        "numero_lote": None,
        "ficha_tecnica": None,
        "iva_mode": None,
        "moneda": None,
    }

    assert _should_skip_row(row, entity_config) is True


def test_header_continuation_row_is_skipped():
    raw_config = json.loads(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))
    config = load_pipeline_config(data=raw_config)
    entity_config = config.entities[0]

    row = {
        "numero_item": "ÍTEM",
        "descripcion": "DETALLADA",
        "cantidad": None,
        "unidad": None,
        "precio_unitario": None,
        "valor_total": None,
        "precio_referencia": None,
        "numero_lote": None,
        "ficha_tecnica": None,
        "iva_mode": None,
        "moneda": None,
    }

    assert _should_skip_row(row, entity_config) is True


def test_reference_requested_label_row_is_skipped():
    raw_config = json.loads(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))
    config = load_pipeline_config(data=raw_config)
    entity_config = config.entities[0]

    row = {
        "numero_item": "",
        "descripcion": '"REFERENCIA SOLICITADA"',
        "cantidad": None,
        "unidad": None,
        "precio_unitario": None,
        "valor_total": None,
        "precio_referencia": None,
        "numero_lote": None,
        "ficha_tecnica": None,
        "iva_mode": None,
        "moneda": None,
    }

    assert _should_skip_row(row, entity_config) is True


def test_total_row_with_numeric_value_is_still_skipped():
    raw_config = json.loads(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))
    config = load_pipeline_config(data=raw_config)
    entity_config = config.entities[0]

    row = {
        "numero_item": "SUBTOTAL",
        "descripcion": "SUBTOTAL",
        "cantidad": None,
        "unidad": None,
        "precio_unitario": None,
        "valor_total": "16393972",
        "precio_referencia": None,
        "numero_lote": None,
        "ficha_tecnica": None,
        "iva_mode": None,
        "moneda": None,
    }

    assert _should_skip_row(row, entity_config) is True


def test_exact_total_label_row_is_skipped():
    raw_config = json.loads(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))
    config = load_pipeline_config(data=raw_config)
    entity_config = config.entities[0]

    row = {
        "numero_item": "TOTAL",
        "descripcion": "",
        "cantidad": None,
        "unidad": None,
        "precio_unitario": "95823044.73",
        "valor_total": None,
        "precio_referencia": None,
        "numero_lote": None,
        "ficha_tecnica": None,
        "iva_mode": None,
        "moneda": None,
    }

    assert _should_skip_row(row, entity_config) is True


def test_regular_description_with_word_containing_iva_is_not_skipped():
    raw_config = json.loads(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))
    config = load_pipeline_config(data=raw_config)
    entity_config = config.entities[0]

    row = {
        "numero_item": None,
        "descripcion": "Controlador avanzado con Aplicación móvil para activación remota",
        "cantidad": 1,
        "unidad": "Unidad",
        "precio_unitario": 999800,
        "valor_total": 189962,
        "precio_referencia": None,
        "numero_lote": None,
        "ficha_tecnica": None,
        "iva_mode": None,
        "moneda": None,
    }

    assert _should_skip_row(row, entity_config) is False


def test_administrative_footer_row_is_skipped():
    raw_config = json.loads(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))
    config = load_pipeline_config(data=raw_config)
    entity_config = config.entities[0]

    row = {
        "numero_item": "RAZON SOCIAL",
        "descripcion": "RAZON SOCIAL",
        "cantidad": "RAZON SOCIAL",
        "unidad": "RAZON SOCIAL",
        "precio_unitario": "Grupo CAF Tecnologia S.A.S",
        "valor_total": "Grupo CAF Tecnologia S.A.S",
        "precio_referencia": None,
        "numero_lote": None,
        "ficha_tecnica": None,
        "iva_mode": None,
        "moneda": None,
    }

    assert _should_skip_row(row, entity_config) is True


def test_instructional_offer_row_with_repeated_text_is_skipped():
    raw_config = json.loads(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))
    config = load_pipeline_config(data=raw_config)
    entity_config = config.entities[0]

    row = {
        "numero_item": "Seleccione la tarifa de IVA que se aplica a cada uno de los ítems. El formato tiene lista desplegable de tarifas de IVA.",
        "descripcion": "Seleccione la tarifa de IVA que se aplica a cada uno de los ítems. El formato tiene lista desplegable de tarifas de IVA.",
        "cantidad": "Seleccione la tarifa de IVA que se aplica a cada uno de los ítems. El formato tiene lista desplegable de tarifas de IVA.",
        "unidad": "Seleccione la tarifa de IVA que se aplica a cada uno de los ítems. El formato tiene lista desplegable de tarifas de IVA.",
        "precio_unitario": "Tarifas de IVA",
        "valor_total": 0,
        "precio_referencia": None,
        "numero_lote": None,
        "ficha_tecnica": None,
        "iva_mode": None,
        "moneda": None,
    }

    assert _should_skip_row(row, entity_config) is True


def test_instructional_row_with_a_todo_costo_is_skipped():
    raw_config = json.loads(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))
    config = load_pipeline_config(data=raw_config)
    entity_config = config.entities[0]

    row = {
        "numero_item": "",
        "descripcion": "A todo costo por parte del contratista",
        "cantidad": "",
        "unidad": "UN",
        "precio_unitario": None,
        "valor_total": None,
        "precio_referencia": None,
        "numero_lote": None,
        "ficha_tecnica": None,
        "iva_mode": None,
        "moneda": None,
    }

    assert _should_skip_row(row, entity_config) is True


def test_total_promedio_row_is_skipped():
    raw_config = json.loads(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))
    config = load_pipeline_config(data=raw_config)
    entity_config = config.entities[0]

    row = {
        "numero_item": "TOTAL PROMEDIO",
        "descripcion": "",
        "cantidad": None,
        "unidad": None,
        "precio_unitario": "42613662.96",
        "valor_total": None,
        "precio_referencia": None,
        "numero_lote": None,
        "ficha_tecnica": None,
        "iva_mode": None,
        "moneda": None,
    }

    assert _should_skip_row(row, entity_config) is True


def test_valor_del_iva_row_is_skipped():
    raw_config = json.loads(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))
    config = load_pipeline_config(data=raw_config)
    entity_config = config.entities[0]

    row = {
        "numero_item": "VALOR DEL IVA",
        "descripcion": "",
        "cantidad": None,
        "unidad": None,
        "precio_unitario": None,
        "valor_total": "1482000",
        "precio_referencia": None,
        "numero_lote": None,
        "ficha_tecnica": None,
        "iva_mode": None,
        "moneda": None,
    }

    assert _should_skip_row(row, entity_config) is True


def test_administrative_address_row_is_skipped():
    raw_config = json.loads(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))
    config = load_pipeline_config(data=raw_config)
    entity_config = config.entities[0]

    row = {
        "numero_item": "Dirección completa del proponente:",
        "descripcion": "",
        "cantidad": None,
        "unidad": "Dirección completa del proponente:",
        "precio_unitario": "Cll 25d #34a-05",
        "valor_total": None,
        "precio_referencia": None,
        "numero_lote": None,
        "ficha_tecnica": None,
        "iva_mode": None,
        "moneda": None,
    }

    assert _should_skip_row(row, entity_config) is True


def test_continuation_row_without_item_merges_into_previous_item():
    last_entity = SimpleNamespace(
        raw_data={
            "numero_item": "23",
            "cantidad": None,
            "unidad": None,
            "precio_unitario": None,
            "valor_total": None,
            "precio_referencia": None,
        }
    )
    row = {
        "numero_item": "",
        "descripcion": "Continuación del detalle técnico del ítem anterior.",
        "cantidad": "1",
        "unidad": None,
        "precio_unitario": None,
        "valor_total": None,
        "precio_referencia": None,
    }

    assert _should_merge_as_continuation(row, last_entity) is True


def test_long_item_without_quantity_is_not_misclassified_as_group_header():
    row = {
        "numero_item": "17",
        "descripcion": "Juego de 40 piezas de dados para puntas cortas con accionamiento de 1/4 y contenido técnico detallado.",
        "cantidad": "",
        "unidad": None,
        "precio_unitario": None,
        "valor_total": None,
        "precio_referencia": None,
    }

    assert _classify_row_role(row) == "item_row"
