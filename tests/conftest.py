from __future__ import annotations

import shutil
import uuid
from pathlib import Path

import pytest

from docpipe.core.config import PipelineConfig, load_pipeline_config


@pytest.fixture()
def tmp_path() -> Path:
    base_dir = Path(__file__).resolve().parents[2] / "test-sandbox"
    base_dir.mkdir(exist_ok=True)
    temp_dir = base_dir / f"case_{uuid.uuid4().hex}"
    temp_dir.mkdir()
    try:
        yield temp_dir
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture()
def sample_config() -> PipelineConfig:
    return load_pipeline_config(
        data={
            "version": "1.0",
            "sheet_selection": {
                "exclude_patterns": ["resumen", "instrucciones"],
                "min_non_empty_rows": 2,
            },
            "ai_assist": {
                "enabled": False,
                "enable_header_resolution": False,
                "enable_auto_reliability_assist": False,
                "minimum_confidence_for_manual_review": 0.7,
                "auto_reliability_warning_codes": [
                    "missing_required_fields",
                    "missing_economic_fields",
                    "low_header_confidence",
                    "ambiguous_candidates",
                ],
            },
            "entities": [
                {
                    "entity_type": "item",
                    "header_min_matches": 2,
                    "max_blank_rows": 1,
                    "dedupe_key": ["descripcion", "cantidad", "unidad"],
                    "row_filters": {
                        "skip_if_any_field_contains": ["total", "subtotal", "gran total"]
                    },
                    "fields": {
                        "descripcion": {
                            "aliases": [
                                "descripcion",
                                "detalle",
                                "concepto",
                                "articulo",
                                "elemento",
                                "nombre del elemento",
                                "nombre del articulo",
                                "nombre comercial del producto",
                                "descripcion detallada ficha tecnica",
                                "descripcion detallada",
                                "ficha tecnica",
                            ],
                            "role": "description",
                            "required": True,
                            "rules": [
                                {"name": "trim"},
                                {"name": "collapse_whitespace"},
                                {"name": "uppercase"},
                            ],
                            "validators": [
                                {"name": "required"},
                                {"name": "non_empty"},
                            ],
                        },
                        "cantidad": {
                            "aliases": [
                                "cantidad",
                                "cant",
                                "qty",
                                "cantidades solicitadas",
                                "cantidades reales para iniciar el proceso despues del estudio de mercado",
                                "cantidades reales",
                                "cantidades necesidad real",
                                "cantidad necesidad real",
                            ],
                            "role": "quantity",
                            "required": False,
                            "rules": [
                                {"name": "trim"},
                                {"name": "parse_number"},
                            ],
                            "validators": [
                                {"name": "numeric"},
                            ],
                        },
                        "unidad": {
                            "aliases": ["unidad", "u.m", "um"],
                            "role": "auxiliary",
                            "default": "UND",
                            "rules": [
                                {"name": "trim"},
                                {"name": "uppercase"},
                                {
                                    "name": "map_value",
                                    "params": {
                                        "mapping": {
                                            "UNIDAD": "UND",
                                            "UND": "UND",
                                            "UN": "UND",
                                        }
                                    },
                                },
                            ],
                        },
                        "precio_unitario": {
                            "aliases": ["precio unitario", "valor unitario", "precio"],
                            "role": "economic",
                            "rules": [
                                {"name": "trim"},
                                {"name": "parse_number"},
                            ],
                            "validators": [
                                {"name": "numeric"},
                            ],
                        },
                        "valor_total": {
                            "aliases": [
                                "valor total",
                                "importe total",
                                "total",
                                "prec total con iva",
                                "precio total con iva",
                            ],
                            "role": "economic",
                            "rules": [
                                {"name": "trim"},
                                {"name": "parse_number"},
                            ],
                            "validators": [
                                {"name": "numeric"},
                            ],
                        },
                        "numero_item": {
                            "aliases": ["item", "n item", "no item", "numero item"],
                            "role": "item_ref",
                            "rules": [
                                {"name": "trim"},
                            ],
                        },
                        "numero_lote": {
                            "aliases": ["lote", "numero lote"],
                            "role": "lot_ref",
                            "rules": [
                                {"name": "trim"},
                            ],
                        },
                        "ficha_tecnica": {
                            "aliases": ["ficha tecnica", "especificaciones", "descripcion detallada", "descripcion tecnica"],
                            "role": "technical_detail",
                            "rules": [
                                {"name": "trim"},
                                {"name": "collapse_whitespace"},
                            ],
                        },
                    },
                }
            ],
        }
    )
