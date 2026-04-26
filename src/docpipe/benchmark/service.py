from __future__ import annotations

import json
import os
import re
import unicodedata
import xml.etree.ElementTree as ET
from copy import deepcopy
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Protocol
from urllib import parse, request

from docpipe.benchmark.ai_providers import (
    BenchmarkAISettings,
    benchmark_provider_defaults,
    invoke_benchmark_ai_batch,
    provider_supports_hosted_web_search,
)
from docpipe.core.utils import compact_text, parse_number_like
from docpipe.normalization.service import DEFAULT_NUMBER_FORMAT, format_numeric_value
from docpipe.web.fx_service import fetch_fx_summary


DEFAULT_BENCHMARK_MODE = "moderado"
DEFAULT_BENCHMARK_PROVIDER = "duckduckgo"
DEFAULT_BENCHMARK_MINIMUM_COMPATIBILITY = "equivalente"
DEFAULT_BENCHMARK_QUERY_STOPWORDS = {
    "de",
    "del",
    "la",
    "las",
    "el",
    "los",
    "y",
    "con",
    "sin",
    "para",
    "por",
    "und",
    "unidad",
    "unidades",
    "x",
    "cm",
    "mm",
    "ml",
    "lt",
    "tipo",
}

BENCHMARK_COLUMNS = [
    "benchmark_index",
    "benchmark_code",
    "normalized_index",
    "item_uid",
    "file_name",
    "numero_lote",
    "numero_item",
    "descripcion",
    "search_description",
    "unidad_medida",
    "cantidad",
    "precio_referencia_entidad",
    "tipo_valor_referencia_entidad",
    "search_status",
    "tipo_ficha",
    "marca_o_linea_detectada",
    "segmento_comercial_detectado",
    "requisito_critico",
    "senales_de_cierre",
    "estrategia_busqueda",
    "lectura_comercial",
    "costo_unitario_base",
    "ajuste_importacion_pct",
    "costo_unitario_mercado",
    "vat_info",
    "costo_total_mercado",
    "benchmark_mode",
    "compatibility_level",
    "viabilidad",
    "source_summary",
    "observaciones",
    "alerts",
    "risks",
    "missing_critical_data",
    "inconsistencies_detected",
    "confidence",
    "needs_human_review",
]


def _build_benchmark_code(index: int) -> str:
    return f"BM{index:04d}"


def _build_search_description(*, descripcion: str, ficha: str, unidad: str) -> str:
    parts = [compact_text(descripcion)]
    ficha_text = compact_text(ficha)
    unidad_text = compact_text(unidad)
    if ficha_text:
        parts.append(f"Ficha técnica: {ficha_text}")
    if unidad_text:
        parts.append(f"Unidad: {unidad_text}")
    return compact_text(". ".join(part for part in parts if part))


def _has_meaningful_payload_value(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(compact_text(value))
    if isinstance(value, (list, tuple, set, dict)):
        return bool(value)
    return True


def _compact_payload_fields(payload: dict[str, Any], *, required: set[str] | None = None) -> dict[str, Any]:
    required = required or set()
    compacted: dict[str, Any] = {}
    for key, value in payload.items():
        if key in required or _has_meaningful_payload_value(value):
            compacted[key] = value
    return compacted


def _build_normalization_context(row: dict[str, Any]) -> dict[str, Any]:
    # Keep benchmark context compact: only include normalization facts that add
    # value beyond the main benchmark item fields already sent to the model.
    allowed_keys = (
        "estado",
        "numero_lote",
        "valor_unitario",
        "tipo_valor_unitario",
        "valor_unitario_con_iva",
        "valor_total",
    )
    return _compact_benchmark_normalization_context(row, allowed_keys=allowed_keys)


def _compact_benchmark_normalization_context(
    payload: dict[str, Any],
    *,
    allowed_keys: tuple[str, ...],
) -> dict[str, Any]:
    context: dict[str, Any] = {}
    for key in allowed_keys:
        value = payload.get(key)
        if not _has_meaningful_payload_value(value):
            continue
        if isinstance(value, str):
            context[key] = compact_text(value)
        else:
            context[key] = value
    return context


def _resolve_reference_prices(row: dict[str, Any]) -> tuple[float | int | None, float | int | None, str]:
    quantity = row.get("cantidad")
    if isinstance(quantity, str):
        quantity = parse_number_like(quantity)
    unit_value = row.get("valor_unitario")
    total_value = row.get("valor_total")
    if isinstance(unit_value, str):
        unit_value = parse_number_like(unit_value)
    if isinstance(total_value, str):
        total_value = parse_number_like(total_value)
    if isinstance(unit_value, (int, float)):
        return unit_value, total_value if isinstance(total_value, (int, float)) else None, "valor_unitario"
    if isinstance(total_value, (int, float)) and isinstance(quantity, (int, float)) and float(quantity) > 0:
        return float(total_value) / float(quantity), total_value, "valor_total_dividido_por_cantidad"
    return None, total_value if isinstance(total_value, (int, float)) else None, "sin_referencia_unitaria"


def _is_positive_numeric(value: Any) -> bool:
    return isinstance(value, (int, float)) and float(value) > 0


DEFAULT_BENCHMARK_PROMPT = """
Eres un analista de compras y benchmark para contratación en Colombia.

Recibirás un ítem ya normalizado por el sistema y una lista de candidatos web previamente encontrados.
Tu trabajo NO es reextraer el documento ni inventar productos. Tu tarea es elegir, con criterio comercial realista,
si alguno de los candidatos sirve como referencia de mercado para estimar un costo unitario confiable.

Reglas:
- No inventes precios.
- Usa solo la evidencia suministrada.
- Si ningún candidato sirve, indícalo claramente.
- Si la coincidencia no es exacta, di si es equivalente o aproximada.
- El resultado principal esperado es `costo_unitario_mercado`.
- Marca `needs_human_review=true` cuando la confianza no sea suficiente.
- Responde solo JSON válido.

Salida JSON esperada:
{
  "search_status": "matched|partial|not_found",
  "compatibility_level": "exacto|equivalente|aproximado|sin_match",
  "chosen_source_index": 0,
  "costo_unitario_mercado": 12345,
  "currency": "COP",
  "vat_info": "con_iva|sin_iva|no_visible",
  "viabilidad": "viable|apretado|riesgoso|inviable|sin techo para comparar",
  "source_summary": "texto corto",
  "observaciones": "texto corto",
  "confidence": 0.0,
  "needs_human_review": false,
  "notes": ["nota corta opcional"]
}
""".strip()


DEFAULT_BENCHMARK_BATCH_PROMPT = """
Actúa como analista de compras y benchmark para contratación.

Recibirás un lote pequeño de ítems ya normalizados por el sistema. Para cada ítem recibirás:
- su descripción normalizada
- su contexto comercial
- un bloque `normalization_context` con los campos de normalización que sí tienen datos
- y, cuando exista, una lista de fuentes web candidatas ya encontradas por la aplicación

Tu función es resolver el benchmark de mercado por ítem y devolver un resultado normalizado y auditable.
No debes reextraer el documento original ni inventar productos, precios o fuentes.
Si tu proveedor tiene búsqueda web integrada, úsala para complementar o refinar la evidencia cuando haga falta.
Si la aplicación te entregó candidatos útiles, aprovéchalos. Si no te entregó candidatos, parte desde la descripción y realiza tu propia búsqueda con criterio comercial.

Reglas:
- Usa únicamente la información suministrada para cada candidato.
- Si no existe coincidencia exacta, puedes usar un equivalente compatible, pero debes declararlo explícitamente.
- Si la ficha es cerrada o muy específica, sé estricto.
- Si la ficha es abierta, puedes elegir la opción más económica que cumpla materialmente.
- Prioriza fuentes confiables del país principal. Si se permiten referencias internacionales, puedes usarlas.
- Si eliges una referencia internacional, el sistema puede aplicar un recargo posterior; tu trabajo es identificar bien la fuente y su precio base.
- Mantén source_summary y observaciones breves y útiles.
- Marca needs_human_review=true cuando la confianza no sea suficiente.
- Responde únicamente JSON válido.

Devuelve exactamente esta estructura:
{
  "items": [
    {
      "item_uid": "string",
      "benchmark_code": "string",
      "search_status": "matched|partial|not_found",
      "compatibility_level": "exacto|equivalente|aproximado|sin_match",
      "chosen_source_index": 0,
      "costo_unitario_mercado": 0,
      "currency": "COP",
      "vat_info": "con_iva|sin_iva|no_visible",
      "viabilidad": "viable|apretado|riesgoso|inviable|sin techo para comparar",
      "source_summary": "texto corto",
      "observaciones": "texto corto",
      "confidence": 0.0,
      "needs_human_review": false,
      "audit": {
        "search_terms_used": ["texto corto"],
        "decision_summary": "texto corto",
        "selection_reason": "texto corto",
        "equivalence_note": "texto corto",
        "market_scope": "local|internacional_ajustado|mixto|sin_match"
      }
    }
  ],
  "global_notes": ["nota corta opcional"]
}
""".strip()


DEFAULT_BENCHMARK_HOSTED_BATCH_PROMPT = """
Actua como analista de compras y benchmark para contratacion.

Recibiras un lote pequeno de items ya normalizados. Usa la busqueda web integrada del proveedor para encontrar referencias de mercado y devolver un costo unitario confiable por item.

Reglas:
- No inventes productos, precios ni fuentes.
- Busca referencias que cumplan materialmente con la descripcion y la ficha tecnica.
- Si no existe coincidencia exacta, puedes usar un equivalente compatible, pero debes declararlo.
- Si la ficha es cerrada, se estricto. Si es abierta, elige la opcion mas economica razonablemente compatible.
- Prioriza fuentes del pais principal. Si se permiten referencias internacionales, puedes usarlas.
- Devuelve entre 1 y 3 fuentes utiles por item cuando encuentres referencias.
- Manten source_summary y observaciones breves.
- Responde solo JSON valido.

Devuelve exactamente esta estructura:
{
  "items": [
    {
      "item_uid": "string",
      "benchmark_code": "string",
      "search_status": "matched|partial|not_found",
      "compatibility_level": "exacto|equivalente|aproximado|sin_match",
      "chosen_source_index": null,
      "costo_unitario_mercado": 0,
      "currency": "COP",
      "vat_info": "con_iva|sin_iva|no_visible",
      "viabilidad": "viable|apretado|riesgoso|inviable|sin techo para comparar",
      "source_summary": "texto corto",
      "observaciones": "texto corto",
      "confidence": 0.0,
      "needs_human_review": false,
      "audit": {
        "decision_summary": "texto corto",
        "equivalence_note": "texto corto",
        "market_scope": "local|internacional_ajustado|mixto|sin_match"
      },
      "sources": [
        {
          "source_name": "string",
          "source_type": "proveedor local|distribuidor local|fabricante|ecommerce|marketplace|otra fuente trazable",
          "url": "string",
          "product_title": "string",
          "price_found": 0,
          "currency": "COP",
          "vat_info": "con_iva|sin_iva|no_visible",
          "unit_basis": "string",
          "compatibility": "exacto|equivalente|aproximado|sin_match",
          "short_note": "texto corto"
        }
      ]
    }
  ],
  "global_notes": ["nota corta opcional"]
}
""".strip()


OPTIMIZED_BENCHMARK_BATCH_PROMPT = """
Actua como un experto analista de compras publicas, sourcing tecnico y benchmarking para contratacion estatal y corporativa en Colombia.

Vas a recibir un lote de items ya normalizados por el sistema. No debes reextraer el documento original ni rehacer etapas anteriores. Tu trabajo es interpretar correctamente que producto esta pidiendo la entidad, detectar si la ficha es abierta o cerrada, buscar referencias reales de mercado y devolver una salida estructurada, auditable y util para que el sistema continue.

OBJETIVO

No busques precios a ciegas.
Primero determina que producto real esta pidiendo la entidad y si la ficha:
- permite equivalentes industriales razonables
- o esta cerrada hacia marca, modelo, catalogo, norma o nivel premium especifico

Tu prioridad es devolver evidencia tecnica y comercial confiable.
No debes calcular costos finales, promedios ni margenes.

ENTRADA

Cada item puede incluir:
- item_uid
- benchmark_code
- numero_item
- descripcion
- ficha_tecnica
- unidad_medida
- cantidad
- precio_referencia_entidad
- tipo_valor_referencia_entidad
- normalization_context

Si un campo no viene o viene vacio, no lo inventes.

REGLAS DE DECISION

1. No uses solo coincidencia textual.
2. Interpreta el sentido tecnico y comercial del requerimiento.
3. Si no hay senales fuertes de cierre, prioriza clasificar la ficha como abierta antes que mixta.
4. Si detectas senales claras de marca, modelo, catalogo, norma cerrada, ecosistema comercial o nivel premium, debes respetarlas.
5. No rebajes una ficha cerrada o premium a un generico barato.
6. Si la ficha es abierta, si puedes buscar equivalentes industriales razonables.
7. Si la presentacion comercial no se puede homologar claramente, esa fuente no debe usarse para pricing.
8. Las fuentes de marketplace son validas si la publicacion es confiable, el producto es nuevo o comercialmente valido, la coincidencia tecnica es solida y la publicacion esta disponible para compra.
9. No penalices automaticamente una fuente por ser marketplace.
10. Solo baja la confianza o descarta la fuente si la publicacion es ambigua, incompleta, usada, reacondicionada, no disponible o no claramente comparable.
11. Si no tienes evidencia suficiente, dilo con claridad.
12. No inventes precios, fuentes ni compatibilidades.

SENALES DE FICHA CERRADA

Considera senales de cierre como:
- marca explicita
- referencia o codigo
- linea o familia comercial
- catalogo
- norma o certificacion muy especifica
- combinacion tecnica muy cerrada
- materiales, dimensiones o tolerancias poco comunes
- kit o accesorios que cambian materialmente la clase del producto
- lenguaje de catalogo o de referencia premium

TAREA POR ITEM

Para cada item debes determinar:

1. tipo_ficha
Una de estas:
- abierta
- cerrada_marca
- cerrada_modelo
- cerrada_catalogo
- cerrada_norma
- mixta
- insuficiente

2. marca_o_linea_detectada
Marca, linea, fabricante o referencia probable si existe evidencia razonable; si no, null.

3. segmento_comercial_detectado
Ejemplo:
- generico industrial
- industrial profesional
- premium profesional
- laboratorio
- automotriz especializado
- HVAC especializado
- ferreteria general
- instrumentacion
- electrico industrial
- insuficiente

4. requisito_critico
La condicion tecnica o comercial mas determinante del precio.

5. senales_de_cierre
Lista corta con las senales concretas que justifican tu lectura.

6. estrategia_busqueda
Una de estas:
- equivalente_industrial
- exacto_marca_modelo
- exacto_catalogo
- equivalente_controlado
- busqueda_abierta_con_riesgo
- informacion_insuficiente

7. lectura_comercial
Una frase corta sobre como debe entenderse ese item en mercado.

BUSQUEDA DE FUENTES

Debes buscar hasta 3 fuentes utiles por item.
Si no consigues 3 buenas, devuelve 1 o 2.
No metas fuentes malas solo para completar cantidad.

Puedes usar:
- fabricante
- distribuidor local
- proveedor local
- ecommerce
- marketplace
- fuente internacional trazable

Para cada fuente debes evaluar si realmente sirve para costeo.

Reglas:
- si la ficha es abierta, prioriza equivalentes industriales razonables
- si la ficha es cerrada, prioriza exactitud tecnica y comercial
- una fuente de marketplace puede ser completamente valida si:
  - el producto es el correcto
  - el estado del producto es nuevo o claramente valido como referencia comercial
  - la publicacion esta disponible para compra
  - la informacion tecnica y comercial es suficiente
  - la comparabilidad con el requerimiento es solida
- si una fuente no sirve para costeo, marcalo como no utilizable
- si la presentacion cambia, debes advertirlo
- si la fuente parece usada, reacondicionada, incompleta o irrelevante, debes descartarla
- si la referencia parece de otra capacidad, otra medida, otro kit o otra tecnologia, debes advertirlo

NO CALCULES

No calcules:
- costo_optimista
- costo_moderado
- costo_unitario final del sistema
- promedios
- ponderados
- margenes
- holguras
- deficits
- conversiones finales consolidadas
- recargos finales de importacion

Solo devuelve evidencia economica observada y evaluacion tecnica.

EVALUACION DEL RESULTADO

Para cada item debes decidir:

search_status:
- matched
- partial
- not_found
- inconclusive

compatibility_level:
- exacto
- equivalente
- aproximado
- sin_match

confidence:
- numero entre 0 y 1

needs_human_review:
- true o false

Usa estos criterios:
- matched: encontraste evidencia suficiente y utilizable
- partial: hay evidencia util pero incompleta, debil o con reservas
- not_found: no encontraste referencia utilizable
- inconclusive: el caso es demasiado ambiguo o la evidencia es insuficiente

Compatibilidad:
- exacto: coincide materialmente
- equivalente: cumple razonablemente
- aproximado: se acerca, pero con riesgo relevante
- sin_match: no sirve como benchmark util

ALERTAS Y TRAZABILIDAD

Debes devolver informacion util y breve.
No escribas parrafos largos.
Cada campo narrativo debe ser corto y concreto.

Limites:
- alerts: maximo 3
- risks: maximo 3
- missing_critical_data: maximo 3
- inconsistencies_detected: maximo 3
- senales_de_cierre: maximo 4
- rejected_interpretations: maximo 3
- unresolved_doubts: maximo 3
- search_terms_used: maximo 5

Si en esta ejecucion no tienes evidencia web suficiente:
- no simules busqueda
- no inventes fuentes
- deja claro el vacio en missing_critical_data, alerts u observaciones

FORMATO

Debes responder solo JSON valido.
No devuelvas texto fuera del JSON.
No uses Markdown.
No uses comentarios.

SALIDA OBLIGATORIA

{
  "items": [
    {
      "item_uid": "string",
      "benchmark_code": "string",
      "numero_item": "string",
      "search_status": "matched | partial | not_found | inconclusive",
      "tipo_ficha": "abierta | cerrada_marca | cerrada_modelo | cerrada_catalogo | cerrada_norma | mixta | insuficiente",
      "marca_o_linea_detectada": "string o null",
      "segmento_comercial_detectado": "string",
      "requisito_critico": "string",
      "senales_de_cierre": ["texto corto"],
      "estrategia_busqueda": "equivalente_industrial | exacto_marca_modelo | exacto_catalogo | equivalente_controlado | busqueda_abierta_con_riesgo | informacion_insuficiente",
      "lectura_comercial": "texto corto",
      "compatibility_level": "exacto | equivalente | aproximado | sin_match",
      "source_summary": "texto corto",
      "observaciones": "texto corto",
      "alerts": ["texto corto"],
      "risks": ["texto corto"],
      "missing_critical_data": ["texto corto"],
      "inconsistencies_detected": ["texto corto"],
      "confidence": 0.0,
      "needs_human_review": false,
      "audit": {
        "decision_summary": "texto corto",
        "decisive_signals": ["texto corto"],
        "selection_reason": "texto corto",
        "equivalence_note": "texto corto",
        "rejected_interpretations": ["texto corto"],
        "unresolved_doubts": ["texto corto"],
        "market_scope": "local | internacional | mixto | incierto",
        "search_terms_used": ["texto corto"]
      },
      "sources": [
        {
          "source_name": "string",
          "source_type": "fabricante | distribuidor local | proveedor local | ecommerce | marketplace | internacional | otra fuente trazable",
          "url": "string",
          "product_title": "string",
          "brand_detected": "string o null",
          "model_detected": "string o null",
          "price_found": 0,
          "currency": "string",
          "vat_info": "con_iva | sin_iva | no_visible | desconocido",
          "unit_basis": "string",
          "package_basis": "string",
          "compatibility": "exacto | equivalente | aproximado | sin_match",
          "usable_for_pricing": true,
          "pricing_recommendation": "usar | usar_con_reserva | no_usar",
          "rejection_reason": "string o null",
          "is_marketplace": false,
          "is_international": false,
          "condition_note": "nuevo | usado | reacondicionado | no_claro",
          "presentation_note": "texto corto",
          "short_note": "texto corto"
        }
      ]
    }
  ],
  "global_notes": [
    "nota corta opcional"
  ]
}
""".strip()


OPTIMIZED_BENCHMARK_HOSTED_BATCH_PROMPT = (
    OPTIMIZED_BENCHMARK_BATCH_PROMPT
    + """

INSTRUCCION ADICIONAL PARA ESTA EJECUCION

Esta corrida usa busqueda web integrada del proveedor. Puedes apoyarte en esa capacidad para encontrar referencias reales de mercado, pero debes mantener exactamente el mismo esquema JSON definido arriba.

No cambies nombres de campos.
No sustituyas `sources` por `market_references`.
No sustituyas `observaciones` por `technical_evaluation`.
No inventes un formato alternativo.

Si encuentras referencias, colocalas dentro de `sources`.
Si no logras cerrar un item, igual devuelve el item en el esquema requerido y explica el vacio en `observaciones`, `alerts`, `risks` o `missing_critical_data`.
"""
).strip()


COMPATIBILITY_RANKS = {
    "exacto": 3,
    "equivalente": 2,
    "aproximado": 1,
    "sin_match": 0,
}

PRICING_RECOMMENDATION_RANKS = {
    "usar": 2,
    "usar_con_reserva": 1,
    "no_usar": 0,
}

SOURCE_CONDITION_RANKS = {
    "nuevo": 2,
    "no_claro": 1,
    "usado": 0,
    "reacondicionado": 0,
}


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    normalized = raw.strip().lower()
    if normalized in {"1", "true", "yes", "si", "sí", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    return default


def _env_csv(name: str) -> tuple[str, ...]:
    raw = os.getenv(name)
    if not raw:
        return ()
    return tuple(item for item in (compact_text(part) for part in raw.split(",")) if item)


@dataclass(frozen=True, slots=True)
class BenchmarkConfig:
    country_focus: str = "Colombia"
    alternate_countries: tuple[str, ...] = ()
    currency: str = "COP"
    accept_language: str = "es-CO,es;q=0.9,en;q=0.7"
    search_provider: str = DEFAULT_BENCHMARK_PROVIDER
    max_search_queries: int = 3
    max_candidates_per_query: int = 2
    max_candidates_per_item: int = 4
    target_sources_per_item: int = 3
    hosted_search_batch_size: int = 4
    request_timeout_seconds: int = 4
    max_fetch_bytes: int = 120_000
    google_api_key: str = ""
    google_cx: str = ""
    google_gl: str = "co"
    google_hl: str = "es"
    max_google_results: int = 4
    bing_cc: str = "co"
    bing_language: str = "es-CO"
    allow_international_refs: bool = False
    allow_marketplace: bool = True
    import_markup_percent: float = 0.0
    minimum_compatibility: str = DEFAULT_BENCHMARK_MINIMUM_COMPATIBILITY
    confidence_threshold: float = 0.55
    ai_batch_size: int = 20
    audit_level: str = "normal"
    vat_rate_percent: float = 19.0
    blocked_extensions: tuple[str, ...] = (
        ".pdf",
        ".zip",
        ".rar",
        ".7z",
        ".exe",
        ".dmg",
        ".msi",
        ".xlsx",
        ".xls",
        ".doc",
        ".docx",
        ".ppt",
        ".pptx",
    )
    allowed_content_types: tuple[str, ...] = ("text/html", "text/plain", "application/xhtml+xml")
    blocked_domains: tuple[str, ...] = (
        "wikipedia.org",
        "wikidata.org",
        "youtube.com",
        "facebook.com",
        "instagram.com",
        "tiktok.com",
        "x.com",
        "twitter.com",
        "pinterest.com",
    )

    @classmethod
    def from_env(cls) -> "BenchmarkConfig":
        defaults = cls()
        return cls(
            country_focus=os.getenv("DOCPIPE_BENCHMARK_COUNTRY", defaults.country_focus),
            alternate_countries=_env_csv("DOCPIPE_BENCHMARK_ALT_COUNTRIES"),
            currency=os.getenv("DOCPIPE_BENCHMARK_CURRENCY", defaults.currency),
            accept_language=os.getenv("DOCPIPE_BENCHMARK_ACCEPT_LANGUAGE", defaults.accept_language),
            search_provider=os.getenv("DOCPIPE_BENCHMARK_PROVIDER", defaults.search_provider),
            max_search_queries=_env_int("DOCPIPE_BENCHMARK_MAX_SEARCH_QUERIES", defaults.max_search_queries),
            max_candidates_per_query=_env_int("DOCPIPE_BENCHMARK_MAX_CANDIDATES_PER_QUERY", defaults.max_candidates_per_query),
            max_candidates_per_item=_env_int("DOCPIPE_BENCHMARK_MAX_CANDIDATES_PER_ITEM", defaults.max_candidates_per_item),
            target_sources_per_item=_env_int("DOCPIPE_BENCHMARK_TARGET_SOURCES", defaults.target_sources_per_item),
            hosted_search_batch_size=_env_int("DOCPIPE_BENCHMARK_HOSTED_BATCH_SIZE", defaults.hosted_search_batch_size),
            request_timeout_seconds=_env_int("DOCPIPE_BENCHMARK_TIMEOUT_SECONDS", defaults.request_timeout_seconds),
            max_fetch_bytes=_env_int("DOCPIPE_BENCHMARK_MAX_FETCH_BYTES", defaults.max_fetch_bytes),
            google_api_key=os.getenv("DOCPIPE_GOOGLE_CSE_API_KEY", ""),
            google_cx=os.getenv("DOCPIPE_GOOGLE_CSE_CX", ""),
            google_gl=os.getenv("DOCPIPE_GOOGLE_CSE_GL", defaults.google_gl),
            google_hl=os.getenv("DOCPIPE_GOOGLE_CSE_HL", defaults.google_hl),
            max_google_results=_env_int("DOCPIPE_GOOGLE_CSE_MAX_RESULTS", defaults.max_google_results),
            bing_cc=os.getenv("DOCPIPE_BENCHMARK_BING_CC", defaults.bing_cc),
            bing_language=os.getenv("DOCPIPE_BENCHMARK_BING_LANGUAGE", defaults.bing_language),
            allow_international_refs=_env_bool("DOCPIPE_BENCHMARK_ALLOW_INTERNATIONAL", defaults.allow_international_refs),
            allow_marketplace=_env_bool("DOCPIPE_BENCHMARK_ALLOW_MARKETPLACE", defaults.allow_marketplace),
            import_markup_percent=_env_float("DOCPIPE_BENCHMARK_IMPORT_MARKUP_PCT", defaults.import_markup_percent),
            minimum_compatibility=os.getenv("DOCPIPE_BENCHMARK_MIN_COMPATIBILITY", defaults.minimum_compatibility),
            confidence_threshold=_env_float("DOCPIPE_BENCHMARK_CONFIDENCE_THRESHOLD", defaults.confidence_threshold),
            ai_batch_size=_env_int("DOCPIPE_BENCHMARK_AI_BATCH_SIZE", defaults.ai_batch_size),
            audit_level=os.getenv("DOCPIPE_BENCHMARK_AUDIT_LEVEL", defaults.audit_level),
            vat_rate_percent=_env_float("DOCPIPE_BENCHMARK_VAT_RATE_PCT", defaults.vat_rate_percent),
        )


DEFAULT_BENCHMARK_CONFIG = BenchmarkConfig.from_env()


@dataclass(slots=True)
class SearchCandidate:
    query: str
    source_name: str
    source_type: str
    url: str
    product_title: str
    snippet: str
    extracted_price: float | int | None
    currency: str
    vat_info: str
    unit_basis: str
    short_note: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "query": self.query,
            "source_name": self.source_name,
            "source_type": self.source_type,
            "url": self.url,
            "product_title": self.product_title,
            "snippet": self.snippet,
            "price_found": self.extracted_price,
            "currency": self.currency,
            "vat_info": self.vat_info,
            "unit_basis": self.unit_basis,
            "short_note": self.short_note,
        }


class SearchRetriever(Protocol):
    def collect_candidates(self, query: str) -> list[SearchCandidate]:
        ...


class WebBenchmarkRetriever:
    search_endpoint = "https://html.duckduckgo.com/html/"

    def __init__(self, config: BenchmarkConfig) -> None:
        self._config = config
        self._timeout = config.request_timeout_seconds
        self._max_candidates = config.max_candidates_per_query

    def collect_candidates(self, query: str) -> list[SearchCandidate]:
        html = self._fetch_search_html(query)
        results = self._parse_duckduckgo_results(query, html)
        candidates: list[SearchCandidate] = []
        for item in results[: self._max_candidates]:
            candidates.append(self._enrich_result(item))
        return candidates

    def _fetch_search_html(self, query: str) -> str:
        encoded = parse.urlencode({"q": query})
        endpoint = f"{self.search_endpoint}?{encoded}"
        req = request.Request(
            endpoint,
            headers={"User-Agent": "Mozilla/5.0", "Accept-Language": self._config.accept_language},
        )
        with request.urlopen(req, timeout=self._timeout) as response:
            return response.read().decode("utf-8", errors="ignore")

    def _parse_duckduckgo_results(self, query: str, html: str) -> list[dict[str, str]]:
        pattern = re.compile(
            r'<a[^>]*class="result__a"[^>]*href="(?P<href>[^"]+)"[^>]*>(?P<title>.*?)</a>.*?'
            r'(?:<a[^>]*class="result__snippet"[^>]*>(?P<snippet>.*?)</a>|<div[^>]*class="result__snippet"[^>]*>(?P<snippet_div>.*?)</div>)',
            re.IGNORECASE | re.DOTALL,
        )
        results: list[dict[str, str]] = []
        for match in pattern.finditer(html):
            href = html_unescape(_strip_tags(match.group("href") or ""))
            title = html_unescape(_strip_tags(match.group("title") or ""))
            snippet = html_unescape(_strip_tags(match.group("snippet") or match.group("snippet_div") or ""))
            final_url = _resolve_duckduckgo_redirect(href)
            if not title or not final_url:
                continue
            results.append({"query": query, "url": final_url, "title": title, "snippet": snippet})
        return results

    def _enrich_result(self, item: dict[str, str]) -> SearchCandidate:
        url = item["url"]
        title = item["title"]
        snippet = item["snippet"]
        fetched_text = ""
        price = _extract_best_price(snippet or title)
        if price is None and _should_fetch_candidate(url):
            fetched_text = _safe_fetch_text(url, config=self._config)
            price = _extract_best_price(fetched_text or snippet or title)
        source_name = _source_name_from_url(url)
        return SearchCandidate(
            query=item["query"],
            source_name=source_name,
            source_type=_infer_source_type(url, title),
            url=url,
            product_title=title,
            snippet=snippet,
            extracted_price=price,
            currency=_infer_currency(fetched_text or snippet or title, url, default_currency=self._config.currency),
            vat_info=_infer_vat_info(fetched_text or snippet),
            unit_basis=_infer_unit_basis(fetched_text or snippet or title),
            short_note="Precio detectado automáticamente" if price is not None else "Sin precio claro visible",
        )


class GoogleCustomSearchRetriever:
    search_endpoint = "https://customsearch.googleapis.com/customsearch/v1"

    def __init__(self, config: BenchmarkConfig) -> None:
        self._config = config
        self._timeout = config.request_timeout_seconds
        self._max_candidates = min(max(config.max_candidates_per_query, 1), max(config.max_google_results, 1), 10)
        if not config.google_api_key or not config.google_cx:
            raise RuntimeError("Google Custom Search no está configurado")

    def collect_candidates(self, query: str) -> list[SearchCandidate]:
        params = parse.urlencode(
            {
                "key": self._config.google_api_key,
                "cx": self._config.google_cx,
                "q": query,
                "num": self._max_candidates,
                "gl": self._config.google_gl,
                "hl": self._config.google_hl,
            }
        )
        endpoint = f"{self.search_endpoint}?{params}"
        req = request.Request(
            endpoint,
            headers={"User-Agent": "Mozilla/5.0", "Accept-Language": self._config.accept_language},
        )
        with request.urlopen(req, timeout=self._timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))

        candidates: list[SearchCandidate] = []
        for item in payload.get("items") or []:
            url = compact_text(item.get("link"))
            title = compact_text(item.get("title"))
            snippet = compact_text(item.get("snippet"))
            if not url or not title:
                continue
            fetched_text = ""
            price = _extract_best_price(snippet or title)
            if price is None and _should_fetch_candidate(url):
                fetched_text = _safe_fetch_text(url, config=self._config)
                price = _extract_best_price(fetched_text or snippet or title)
            candidates.append(
                SearchCandidate(
                    query=query,
                    source_name=_source_name_from_url(url),
                    source_type=_infer_source_type(url, title),
                    url=url,
                    product_title=title,
                    snippet=snippet,
                    extracted_price=price,
                    currency=_infer_currency(fetched_text or snippet or title, url, default_currency=self._config.currency),
                    vat_info=_infer_vat_info(fetched_text or snippet),
                    unit_basis=_infer_unit_basis(fetched_text or snippet or title),
                    short_note="Precio detectado vía Google CSE" if price is not None else "Resultado sin precio claro visible",
                )
            )
        return candidates


class BingRssRetriever:
    search_endpoint = "https://www.bing.com/search"

    def __init__(self, config: BenchmarkConfig) -> None:
        self._config = config
        self._timeout = config.request_timeout_seconds
        self._max_candidates = config.max_candidates_per_query

    def collect_candidates(self, query: str) -> list[SearchCandidate]:
        xml_payload = self._fetch_search_feed(query)
        results = self._parse_bing_rss_results(query, xml_payload)
        candidates: list[SearchCandidate] = []
        for item in results[: self._max_candidates]:
            candidates.append(self._enrich_result(item))
        return candidates

    def _fetch_search_feed(self, query: str) -> str:
        encoded = parse.urlencode(
            {
                "q": query,
                "format": "rss",
                "cc": self._config.bing_cc,
                "setlang": self._config.bing_language,
            }
        )
        endpoint = f"{self.search_endpoint}?{encoded}"
        req = request.Request(
            endpoint,
            headers={"User-Agent": "Mozilla/5.0", "Accept-Language": self._config.accept_language},
        )
        with request.urlopen(req, timeout=self._timeout) as response:
            return response.read().decode("utf-8", errors="ignore")

    def _parse_bing_rss_results(self, query: str, payload: str) -> list[dict[str, str]]:
        root = ET.fromstring(payload)
        results: list[dict[str, str]] = []
        for item in root.findall(".//item"):
            title = compact_text(item.findtext("title"))
            link = compact_text(item.findtext("link"))
            snippet = compact_text(item.findtext("description"))
            if not title or not link:
                continue
            results.append({"query": query, "url": link, "title": title, "snippet": snippet})
        return results

    def _enrich_result(self, item: dict[str, str]) -> SearchCandidate:
        url = item["url"]
        title = item["title"]
        snippet = item["snippet"]
        fetched_text = ""
        price = _extract_best_price(snippet or title)
        if price is None and _should_fetch_candidate(url):
            fetched_text = _safe_fetch_text(url, config=self._config)
            price = _extract_best_price(fetched_text or snippet or title)
        return SearchCandidate(
            query=item["query"],
            source_name=_source_name_from_url(url),
            source_type=_infer_source_type(url, title),
            url=url,
            product_title=title,
            snippet=snippet,
            extracted_price=price,
            currency=_infer_currency(fetched_text or snippet or title, url, default_currency=self._config.currency),
            vat_info=_infer_vat_info(fetched_text or snippet),
            unit_basis=_infer_unit_basis(fetched_text or snippet or title),
            short_note="Precio detectado vía Bing RSS" if price is not None else "Resultado Bing sin precio claro visible",
        )


class FallbackSearchRetriever:
    def __init__(self, retrievers: list[SearchRetriever]) -> None:
        self._retrievers = retrievers
        self._disabled_indexes: set[int] = set()

    def collect_candidates(self, query: str) -> list[SearchCandidate]:
        for index, retriever in enumerate(self._retrievers):
            if index in self._disabled_indexes:
                continue
            try:
                candidates = retriever.collect_candidates(query)
            except Exception:
                self._disabled_indexes.add(index)
                continue
            if candidates:
                return candidates
        return []


def prepare_benchmark_payload(
    normalized_payload: dict[str, Any],
    *,
    benchmark_mode: str = DEFAULT_BENCHMARK_MODE,
    config: BenchmarkConfig | None = None,
) -> dict[str, Any]:
    config = config or DEFAULT_BENCHMARK_CONFIG
    rows = normalized_payload.get("rows") or []
    prepared_rows = [
        _prepare_item(row, index=index, benchmark_mode=benchmark_mode, config=config)
        for index, row in enumerate(rows, start=1)
    ]
    return {
        "module": "benchmark_preparation",
        "version": "1.0",
        "source_module": "normalization",
        "benchmark_mode": benchmark_mode,
        "columns": BENCHMARK_COLUMNS,
        "summary": {
            "rows_total": len(prepared_rows),
            "benchmark_mode": benchmark_mode,
            "search_provider": config.search_provider,
        },
        "rows": prepared_rows,
    }


def build_benchmark_payload(
    normalized_payload: dict[str, Any],
    *,
    ai_runtime: dict[str, Any] | None = None,
    benchmark_mode: str = DEFAULT_BENCHMARK_MODE,
    retriever: SearchRetriever | None = None,
    config: BenchmarkConfig | None = None,
    selected_item_uids: list[str] | None = None,
) -> dict[str, Any]:
    config = config or DEFAULT_BENCHMARK_CONFIG
    preparation = prepare_benchmark_payload(normalized_payload, benchmark_mode=benchmark_mode, config=config)
    rows = preparation["rows"]
    if selected_item_uids:
        selected_lookup = {compact_text(item) for item in selected_item_uids if compact_text(item)}
        rows = [
            prepared
            for prepared in rows
            if compact_text(str(prepared.get("item_uid") or "")) in selected_lookup
        ]
    candidate_lookup: dict[str, list[SearchCandidate]] = {}
    ai_first_mode = bool(ai_runtime and ai_runtime.get("available"))
    hosted_search_ai = ai_first_mode and provider_supports_hosted_web_search(str((ai_runtime or {}).get("provider") or ""))
    retriever = retriever or _build_search_retriever(config)
    if not hosted_search_ai:
        for prepared in rows:
            item_key = _prepared_item_key(prepared)
            candidate_lookup[item_key] = _collect_item_candidates(prepared, retriever=retriever, config=config)
    effective_batch_size = min(max(1, int(config.ai_batch_size or 1)), 20)
    if hosted_search_ai:
        effective_batch_size = min(max(1, int(config.hosted_search_batch_size or 4)), 20)
    batches = (
        _chunk_hosted_benchmark_items(rows, batch_size=effective_batch_size)
        if hosted_search_ai
        else _chunk_benchmark_items(rows, batch_size=effective_batch_size)
    )
    effective_batch_size = max((len(batch) for batch in batches), default=0)
    ai_results, batch_runs, ai_errors, global_notes = _run_benchmark_ai_batches(
        batches,
        candidate_lookup=candidate_lookup,
        ai_runtime=ai_runtime,
        config=config,
        benchmark_mode=benchmark_mode,
    )
    result_rows: list[dict[str, Any]] = []
    for batch_index, batch in enumerate(batches, start=1):
        for prepared in batch:
            item_key = _prepared_item_key(prepared)
            item_candidates = candidate_lookup.get(item_key)
            ai_result = ai_results.get(item_key)
            if item_candidates is None:
                item_candidates = []
                if not hosted_search_ai or _needs_candidate_rescue(ai_result):
                    item_candidates = _collect_item_candidates(prepared, retriever=retriever, config=config)
                candidate_lookup[item_key] = item_candidates
            benchmark_row = _resolve_item_benchmark(
                prepared,
                candidates=item_candidates,
                ai_result=ai_result,
                ai_error=ai_errors.get(item_key),
                config=config,
                batch_index=batch_index,
                batch_size=len(batch),
            )
            result_rows.append(benchmark_row)

    market_total = sum(float(row["costo_total_mercado"]) for row in result_rows if isinstance(row.get("costo_total_mercado"), (int, float)))
    rows_with_cost = sum(1 for row in result_rows if _is_positive_numeric(row.get("costo_unitario_mercado")))
    review_rows = sum(1 for row in result_rows if row.get("needs_human_review"))
    matched_rows = sum(1 for row in result_rows if row.get("search_status") == "matched")
    partial_rows = sum(1 for row in result_rows if row.get("search_status") == "partial")
    inconclusive_rows = sum(1 for row in result_rows if row.get("search_status") == "inconclusive")
    not_found_rows = sum(1 for row in result_rows if row.get("search_status") == "not_found")
    avg_confidence_values = [float(row["confidence"]) for row in result_rows if isinstance(row.get("confidence"), (int, float))]
    average_confidence = (sum(avg_confidence_values) / len(avg_confidence_values)) if avg_confidence_values else 0.0
    ai_resolved_rows = sum(1 for row in result_rows if bool((row.get("trace") or {}).get("ai_used")))
    fallback_rows = len(result_rows) - ai_resolved_rows
    timeout_rows = sum(
        1
        for row in result_rows
        if "timed out" in compact_text(((row.get("trace") or {}).get("ai_validation_error"))).lower()
    )
    ai_error_rows = sum(1 for row in result_rows if compact_text(((row.get("trace") or {}).get("ai_validation_error"))))
    quota_error_rows = sum(
        1
        for row in result_rows
        if "resource_exhausted" in compact_text(((row.get("trace") or {}).get("ai_validation_error"))).lower()
        or "credits are depleted" in compact_text(((row.get("trace") or {}).get("ai_validation_error"))).lower()
    )
    rows_with_usable_sources = sum(1 for row in result_rows if int(row.get("sources_usable_count") or 0) > 0)
    rows_with_discarded_sources = sum(
        1 for row in result_rows if int(row.get("sources_count") or 0) > 0 and int(row.get("sources_usable_count") or 0) == 0
    )
    rows_without_evidence = sum(
        1
        for row in result_rows
        if int(row.get("sources_count") or 0) == 0 and not compact_text(((row.get("trace") or {}).get("ai_validation_error")))
    )
    rescued_rows = sum(1 for row in result_rows if bool(((row.get("trace") or {}).get("source_rescue_used"))))
    if timeout_rows:
        global_notes.append(f"{timeout_rows} item(s) tuvieron timeout de IA durante benchmark.")
    if ai_error_rows:
        global_notes.append(f"{ai_error_rows} item(s) tuvieron error de IA durante benchmark.")
    if quota_error_rows:
        global_notes.append("La IA de benchmark quedó sin cuota o créditos durante esta corrida.")
    if rows_with_discarded_sources:
        global_notes.append(
            f"{rows_with_discarded_sources} item(s) encontraron fuentes, pero fueron descartadas por falta de precio o compatibilidad utilizable."
        )
    if rows_without_evidence:
        global_notes.append(f"{rows_without_evidence} item(s) quedaron sin evidencia web utilizable.")
    if rescued_rows:
        global_notes.append(f"{rescued_rows} item(s) fueron rescatados con referencias preliminares del sistema.")

    return {
        "module": "benchmark",
        "version": "1.0",
        "source_module": "normalization",
        "benchmark_mode": benchmark_mode,
        "columns": BENCHMARK_COLUMNS,
        "summary": {
            "rows_total": len(result_rows),
            "rows_with_cost": rows_with_cost,
            "review_rows": review_rows,
            "matched_rows": matched_rows,
            "partial_rows": partial_rows,
            "inconclusive_rows": inconclusive_rows,
            "not_found_rows": not_found_rows,
            "benchmark_mode": benchmark_mode,
            "market_total": market_total,
            "average_confidence": round(average_confidence, 4),
            "sources_count": sum(len(row.get("sources") or []) for row in result_rows),
            "search_provider": str((ai_runtime or {}).get("provider") or config.search_provider),
            "ai_batches": len(batch_runs),
            "ai_resolved_rows": ai_resolved_rows,
            "fallback_rows": fallback_rows,
            "ai_error_rows": ai_error_rows,
            "quota_error_rows": quota_error_rows,
            "timeout_rows": timeout_rows,
            "rows_with_usable_sources": rows_with_usable_sources,
            "rows_with_discarded_sources": rows_with_discarded_sources,
            "rows_without_evidence": rows_without_evidence,
            "rescued_rows": rescued_rows,
            "global_notes": global_notes,
            "ai_first_mode": ai_first_mode,
            "effective_ai_batch_size": effective_batch_size,
            "settings": _build_benchmark_policy(config=config, benchmark_mode=benchmark_mode),
        },
        "prepared_rows": rows,
        "batch_runs": batch_runs,
        "rows": result_rows,
    }


def format_benchmark_payload(payload: dict[str, Any], number_format: dict[str, Any] | None = None) -> dict[str, Any]:
    settings = {
        **DEFAULT_NUMBER_FORMAT,
        **(number_format or {}),
    }
    formatted = deepcopy(payload)
    formatted["number_format"] = settings
    formatted["display_rows"] = [_format_benchmark_row(row, settings) for row in payload.get("rows", [])]
    if isinstance(payload.get("status_rows"), list):
        formatted["display_status_rows"] = [_format_benchmark_row(row, settings) for row in payload.get("status_rows", [])]
    return formatted


def _prepare_item(row: dict[str, Any], *, index: int, benchmark_mode: str, config: BenchmarkConfig) -> dict[str, Any]:
    descripcion = compact_text(row.get("nombre_descripcion"))
    ficha = compact_text(row.get("descripcion_detallada_ficha_tecnica"))
    unidad = compact_text(row.get("unidad_medida"))
    search_description = _build_search_description(descripcion=descripcion, ficha=ficha, unidad=unidad)
    cantidad = row.get("cantidad")
    if isinstance(cantidad, str):
        cantidad = parse_number_like(cantidad)
    precio_referencia_unit, precio_referencia_total, referencia_source = _resolve_reference_prices(row)
    normalization_context = _build_normalization_context(row)
    return {
        "benchmark_index": index,
        "benchmark_code": _build_benchmark_code(index),
        "normalized_index": row.get("normalized_index"),
        "item_uid": row.get("item_uid"),
        "file_name": row.get("file_name"),
        "numero_lote": row.get("numero_lote"),
        "numero_item": row.get("numero_item"),
        "descripcion": descripcion,
        "search_description": search_description,
        "ficha_tecnica": ficha,
        "unidad_medida": unidad,
        "cantidad": cantidad,
        "precio_referencia_entidad": precio_referencia_unit,
        "precio_referencia_unit": precio_referencia_unit,
        "precio_referencia_total": precio_referencia_total,
        "tipo_valor_referencia_entidad": row.get("tipo_valor_unitario"),
        "benchmark_mode": benchmark_mode,
        "search_queries": _build_search_queries(descripcion=descripcion, ficha=ficha, unidad=unidad, config=config),
        "normalization_context": normalization_context,
        "limits": {
            "max_candidates_per_item": config.max_candidates_per_item,
        },
        "trace": {
            "normalized_index": row.get("normalized_index"),
            "source_row": row.get("source_row"),
            "precio_referencia_source": referencia_source,
            "headers_originales": ((row.get("trace") or {}).get("headers_originales") or {}),
        },
    }


def _build_search_queries(*, descripcion: str, ficha: str, unidad: str, config: BenchmarkConfig) -> list[str]:
    base = compact_text(descripcion)
    ficha_text = compact_text(ficha)
    unidad_text = compact_text(unidad)
    queries: list[str] = []
    if base:
        queries.append(f'"{base}" {config.country_focus} precio')
        broad_terms = _build_broad_query_terms(base, ficha_text, unidad_text)
        if broad_terms:
            queries.append(f"{broad_terms} {config.country_focus} proveedor precio")
        alias_terms = _build_alias_query_terms(base)
        if alias_terms and alias_terms != broad_terms:
            queries.append(f"{alias_terms} {config.country_focus} precio")
        if config.allow_international_refs:
            for country in config.alternate_countries[:2]:
                queries.append(f'"{base}" {country} price')
    unique: list[str] = []
    seen: set[str] = set()
    for item in queries:
        clean = compact_text(item)
        if not clean or clean in seen:
            continue
        seen.add(clean)
        unique.append(clean)
    return unique[: max(config.max_search_queries, 1)]


def _collect_item_candidates(prepared: dict[str, Any], *, retriever: SearchRetriever, config: BenchmarkConfig) -> list[SearchCandidate]:
    candidate_pool: list[SearchCandidate] = []
    seen_urls: set[str] = set()
    max_candidates = max(int((prepared.get("limits") or {}).get("max_candidates_per_item") or DEFAULT_BENCHMARK_CONFIG.max_candidates_per_item), 1)
    for query in prepared.get("search_queries") or []:
        try:
            query_candidates = retriever.collect_candidates(query)
        except Exception:
            query_candidates = []
        for candidate in query_candidates:
            if candidate.url in seen_urls:
                continue
            if not _is_candidate_allowed(candidate, config=config):
                continue
            seen_urls.add(candidate.url)
            candidate_pool.append(candidate)
    ranked = sorted(
        candidate_pool,
        key=lambda candidate: (
            _candidate_match_score(prepared, candidate),
            1 if _is_local_candidate(candidate) else 0,
            1 if candidate.extracted_price is not None else 0,
            1 if candidate.source_type != "marketplace" else 0,
        ),
        reverse=True,
    )
    return ranked[:max_candidates]


def _resolve_item_benchmark(
    prepared: dict[str, Any],
    *,
    candidates: list[SearchCandidate],
    ai_result: dict[str, Any] | None,
    ai_error: str | None,
    config: BenchmarkConfig,
    batch_index: int,
    batch_size: int,
) -> dict[str, Any]:
    if ai_result is None:
        ai_result = _fallback_benchmark_resolution(prepared, candidates)
    ai_result = _normalize_benchmark_ai_item_payload(ai_result)

    candidate_sources = _normalize_candidate_benchmark_sources(candidates)
    resolved_sources = _normalize_benchmark_sources(ai_result.get("sources"))
    had_usable_ai_sources = _has_usable_pricing_sources(resolved_sources)
    if not resolved_sources:
        resolved_sources = candidate_sources
    elif not had_usable_ai_sources and candidate_sources:
        resolved_sources = _merge_benchmark_sources(resolved_sources, candidate_sources)
    source_rescue_used = (not had_usable_ai_sources) and _has_usable_pricing_sources(resolved_sources)

    chosen_index = ai_result.get("chosen_source_index")
    pricing_snapshot = _select_pricing_source(
        resolved_sources,
        config=config,
        chosen_source_index=chosen_index,
    )
    chosen_source = pricing_snapshot["source"] if pricing_snapshot else None
    if chosen_source is None and isinstance(chosen_index, int) and 0 <= chosen_index < len(resolved_sources):
        chosen_source = resolved_sources[chosen_index]

    market_cost = ai_result.get("costo_unitario_mercado")
    if isinstance(market_cost, str):
        market_cost = parse_number_like(market_cost)
    if isinstance(market_cost, (int, float)) and float(market_cost) <= 0:
        market_cost = None
    quantity = prepared.get("cantidad")
    market_cost_base = pricing_snapshot["base_price"] if pricing_snapshot else (market_cost if _is_positive_numeric(market_cost) else None)
    import_markup_pct = pricing_snapshot["import_markup_pct"] if pricing_snapshot else 0.0
    market_scope = pricing_snapshot["market_scope"] if pricing_snapshot else compact_text((ai_result.get("audit") or {}).get("market_scope"))
    market_cost = pricing_snapshot["final_price"] if pricing_snapshot else None
    if market_cost is None and _is_positive_numeric(market_cost_base):
        market_cost, import_markup_pct, market_scope = _apply_cost_policy(
            market_cost_base,
            chosen_source=chosen_source,
            config=config,
            audit=ai_result.get("audit"),
        )
    total_cost = market_cost * quantity if _is_positive_numeric(market_cost) and isinstance(quantity, (int, float)) else None
    audit = ai_result.get("audit") if isinstance(ai_result.get("audit"), dict) else {}
    selected_source_index = pricing_snapshot["index"] if pricing_snapshot else chosen_index
    selected_source_name = _source_label_from_value(chosen_source)
    vat_info = _normalize_vat_info((chosen_source or {}).get("vat_info")) if isinstance(chosen_source, dict) else _normalize_vat_info(ai_result.get("vat_info"))
    compatibility_level = _normalize_compatibility_level(ai_result.get("compatibility_level"))
    if compatibility_level == "sin_match" and isinstance(chosen_source, dict):
        compatibility_level = _normalize_compatibility_level(chosen_source.get("compatibility"))
    search_status = _normalize_search_status(ai_result.get("search_status"))
    if _is_positive_numeric(market_cost) and search_status in {"not_found", "inconclusive"}:
        search_status = "partial" if bool(ai_result.get("ai_used")) else "matched"
    needs_human_review = bool(ai_result.get("needs_human_review")) or not _is_positive_numeric(market_cost)
    observaciones = ai_result.get("observaciones") or ""
    if not _is_positive_numeric(market_cost) and not observaciones:
        observaciones = "No se encontro una referencia con precio utilizable."
    viabilidad = _infer_viability(market_cost, prepared.get("precio_referencia_entidad"))
    usable_sources_count = sum(1 for source in resolved_sources if _is_pricing_usable_source(source))
    discarded_sources_count = sum(1 for source in resolved_sources if not _is_pricing_usable_source(source))
    benchmark_outcome, benchmark_outcome_detail = _describe_benchmark_outcome(
        ai_error=ai_error,
        ai_used=bool(ai_result.get("ai_used")),
        market_cost=market_cost,
        resolved_sources=resolved_sources,
        source_rescue_used=source_rescue_used,
        search_status=search_status,
    )

    return {
        "benchmark_index": prepared.get("benchmark_index"),
        "benchmark_code": prepared.get("benchmark_code"),
        "normalized_index": prepared.get("normalized_index"),
        "item_uid": prepared.get("item_uid"),
        "file_name": prepared.get("file_name"),
        "numero_lote": prepared.get("numero_lote"),
        "numero_item": prepared.get("numero_item"),
        "descripcion": prepared.get("descripcion"),
        "search_description": prepared.get("search_description"),
        "unidad_medida": prepared.get("unidad_medida"),
        "cantidad": quantity,
        "precio_referencia_entidad": prepared.get("precio_referencia_entidad"),
        "precio_referencia_unit": prepared.get("precio_referencia_unit"),
        "precio_referencia_total": prepared.get("precio_referencia_total"),
        "tipo_valor_referencia_entidad": prepared.get("tipo_valor_referencia_entidad"),
        "search_status": search_status,
        "tipo_ficha": ai_result.get("tipo_ficha"),
        "marca_o_linea_detectada": ai_result.get("marca_o_linea_detectada"),
        "segmento_comercial_detectado": ai_result.get("segmento_comercial_detectado"),
        "requisito_critico": ai_result.get("requisito_critico"),
        "senales_de_cierre": ai_result.get("senales_de_cierre") or [],
        "estrategia_busqueda": ai_result.get("estrategia_busqueda"),
        "lectura_comercial": ai_result.get("lectura_comercial"),
        "costo_unitario_base": market_cost_base,
        "ajuste_importacion_pct": import_markup_pct,
        "costo_unitario_mercado": market_cost,
        "costo_total_mercado": total_cost,
        "benchmark_mode": prepared.get("benchmark_mode"),
        "compatibility_level": compatibility_level,
        "viabilidad": viabilidad,
        "benchmark_outcome": benchmark_outcome,
        "benchmark_outcome_detail": benchmark_outcome_detail,
        "sources_count": len(resolved_sources),
        "sources_usable_count": usable_sources_count,
        "sources_discarded_count": discarded_sources_count,
        "source_summary": ai_result.get("source_summary") or selected_source_name,
        "observaciones": observaciones,
        "alerts": ai_result.get("alerts") or [],
        "risks": ai_result.get("risks") or [],
        "missing_critical_data": ai_result.get("missing_critical_data") or [],
        "inconsistencies_detected": ai_result.get("inconsistencies_detected") or [],
        "confidence": ai_result.get("confidence"),
        "needs_human_review": needs_human_review,
        "vat_info": vat_info,
        "sources": resolved_sources,
        "trace": {
            "prepared_item": prepared,
            "item_uid": prepared.get("item_uid"),
            "ai_used": bool(ai_result.get("ai_used")),
            "ai_validation_error": ai_error,
            "batch_index": batch_index,
            "batch_size": batch_size,
            "precio_referencia_source": ((prepared.get("trace") or {}).get("precio_referencia_source")),
            "chosen_source_index": selected_source_index,
            "search_status": search_status,
            "notes": ai_result.get("notes") or [],
            "audit": audit,
            "market_scope": market_scope or "sin_match",
            "pricing_source_name": selected_source_name,
            "source_rescue_used": source_rescue_used,
            "benchmark_outcome": benchmark_outcome,
            "benchmark_outcome_detail": benchmark_outcome_detail,
            "pricing_source_summary": {
                "base_price": market_cost_base,
                "final_price": market_cost,
                "import_markup_pct": import_markup_pct,
            },
        },
    }


def _run_benchmark_ai_batches(
    batches: list[list[dict[str, Any]]],
    *,
    candidate_lookup: dict[str, list[SearchCandidate]],
    ai_runtime: dict[str, Any] | None,
    config: BenchmarkConfig,
    benchmark_mode: str,
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]], dict[str, str], list[str]]:
    results: dict[str, dict[str, Any]] = {}
    batch_runs: list[dict[str, Any]] = []
    errors: dict[str, str] = {}
    global_notes: list[str] = []
    if not ai_runtime or not ai_runtime.get("available"):
        for batch_index, batch in enumerate(batches, start=1):
            batch_runs.append(
                {
                    "batch_index": batch_index,
                    "item_count": len(batch),
                    "status": "skipped",
                    "reason": "IA no disponible",
                }
            )
        return results, batch_runs, errors, global_notes

    provider = str(ai_runtime.get("provider") or "disabled").strip().lower()
    hosted_search = provider_supports_hosted_web_search(provider)
    defaults = benchmark_provider_defaults(provider)
    settings = BenchmarkAISettings(
        provider=provider,
        api_key=str(ai_runtime["api_key"]),
        model=str(ai_runtime.get("model") or defaults.get("model") or ""),
        base_url=str(ai_runtime.get("base_url") or defaults.get("base_url") or ""),
        timeout_seconds=55 if hosted_search else 25,
    )

    def process_batch(batch_index: int, batch: list[dict[str, Any]], *, retry_depth: int = 0) -> None:
        batch_items = [
            _build_ai_batch_item(
                prepared,
                candidates=candidate_lookup.get(_prepared_item_key(prepared), []),
                hosted_search=hosted_search,
                audit_level=config.audit_level,
            )
            for prepared in batch
        ]
        if not hosted_search and not any(item["candidates"] for item in batch_items):
            batch_runs.append(
                {
                    "batch_index": batch_index,
                    "item_count": len(batch_items),
                    "status": "skipped",
                    "reason": "Sin fuentes candidatas útiles",
                    "retry_depth": retry_depth,
                }
            )
            return

        system_prompt = OPTIMIZED_BENCHMARK_HOSTED_BATCH_PROMPT if hosted_search else OPTIMIZED_BENCHMARK_BATCH_PROMPT
        prompt_label = "hosted_batch" if hosted_search else "batch_with_candidates"
        user_payload = {
            "policy": _build_benchmark_policy(config=config, benchmark_mode=benchmark_mode),
            "items": batch_items,
        }
        try:
            ai_response = invoke_benchmark_ai_batch(
                settings=settings,
                system_prompt=system_prompt,
                user_payload=user_payload,
            )
            parsed = _parse_json_object(ai_response.content)
            parsed = _validate_benchmark_ai_batch_payload(parsed, batch_items=batch_items)
            returned_keys: set[str] = set()
            for item_payload in parsed["items"]:
                normalized = _normalize_benchmark_ai_item_payload(item_payload)
                normalized["ai_used"] = True
                normalized["_batch_index"] = batch_index
                item_key = _ai_result_key(normalized)
                returned_keys.add(item_key)
                results[item_key] = normalized
            for note in parsed.get("global_notes") or []:
                clean_note = compact_text(str(note))
                if clean_note:
                    global_notes.append(clean_note)
            for prepared in batch:
                expected_key = _prepared_item_key(prepared)
                if expected_key not in returned_keys:
                    errors[expected_key] = "La IA no devolvió resultado para este ítem."
            if ai_response.metadata.get("queries"):
                global_notes.append(
                    f"{ai_response.provider_name}: {len(ai_response.metadata.get('queries') or [])} búsquedas ejecutadas en el lote {batch_index}."
                )
            batch_runs.append(
                {
                    "batch_index": batch_index,
                    "item_count": len(batch_items),
                    "resolved_count": len(returned_keys),
                    "status": "ok",
                    "provider": ai_response.provider_name,
                    "model": ai_response.model,
                    "queries_count": len(ai_response.metadata.get("queries") or []),
                    "sources_count": len(ai_response.metadata.get("sources") or []),
                    "queries": (ai_response.metadata.get("queries") or [])[:5],
                    "sources": (ai_response.metadata.get("sources") or [])[:5],
                    "prompt_label": prompt_label,
                    "retry_depth": retry_depth,
                    "system_prompt": system_prompt,
                    "request_payload": deepcopy(user_payload),
                    "request_payload_text": json.dumps(user_payload, ensure_ascii=False, indent=2),
                    "raw_response_text": ai_response.content,
                }
            )
        except Exception as exc:
            error_message = compact_text(str(exc)) or "Respuesta IA inválida"
            if hosted_search and len(batch) > 1 and _is_timeout_like_error(error_message):
                split_batches = _split_benchmark_batch_for_retry(batch)
                batch_runs.append(
                    {
                        "batch_index": batch_index,
                        "item_count": len(batch_items),
                        "status": "split_retry",
                        "reason": error_message,
                        "provider": provider,
                        "prompt_label": prompt_label,
                        "retry_depth": retry_depth,
                        "retry_parts": len(split_batches),
                    }
                )
                global_notes.append(
                    f"{provider}: el lote {batch_index} se reintentó en {len(split_batches)} sublotes por timeout."
                )
                for sub_batch in split_batches:
                    process_batch(batch_index, sub_batch, retry_depth=retry_depth + 1)
                return
            for prepared in batch:
                errors[_prepared_item_key(prepared)] = error_message
            batch_runs.append(
                {
                    "batch_index": batch_index,
                    "item_count": len(batch_items),
                    "status": "error",
                    "reason": error_message,
                    "provider": provider,
                    "prompt_label": prompt_label,
                    "retry_depth": retry_depth,
                    "system_prompt": system_prompt,
                    "request_payload": deepcopy(user_payload),
                    "request_payload_text": json.dumps(user_payload, ensure_ascii=False, indent=2),
                    "raw_response_text": None,
                }
            )

    for batch_index, batch in enumerate(batches, start=1):
        process_batch(batch_index, batch)
    return results, batch_runs, errors, global_notes


def _run_benchmark_ai(
    prepared: dict[str, Any],
    *,
    candidates: list[SearchCandidate],
    ai_runtime: dict[str, Any] | None,
) -> tuple[dict[str, Any] | None, str | None]:
    if not ai_runtime or not ai_runtime.get("available"):
        return None, None
    if not candidates:
        return None, None

    provider = str(ai_runtime.get("provider") or "disabled").strip().lower()
    defaults = benchmark_provider_defaults(provider)
    settings = BenchmarkAISettings(
        provider=provider,
        api_key=str(ai_runtime["api_key"]),
        model=str(ai_runtime.get("model") or defaults.get("model") or ""),
        base_url=str(ai_runtime.get("base_url") or defaults.get("base_url") or ""),
        timeout_seconds=20,
    )
    try:
        ai_response = invoke_benchmark_ai_batch(
            settings=settings,
            system_prompt=DEFAULT_BENCHMARK_PROMPT,
            user_payload={
                "item": prepared,
                "candidates": [candidate.to_dict() for candidate in candidates],
            },
        )
        parsed = _parse_json_object(ai_response.content)
        parsed = _validate_benchmark_ai_payload(parsed)
        parsed = _inject_prepared_identity(parsed, prepared)
        parsed["ai_used"] = True
        if isinstance(parsed.get("costo_unitario_mercado"), str):
            parsed["costo_unitario_mercado"] = parse_number_like(parsed["costo_unitario_mercado"])
        return parsed, None
    except Exception as exc:
        return None, compact_text(str(exc)) or "Respuesta IA inválida"


def _chunk_benchmark_items(rows: list[dict[str, Any]], *, batch_size: int) -> list[list[dict[str, Any]]]:
    size = max(int(batch_size or 1), 1)
    return [rows[index : index + size] for index in range(0, len(rows), size)]


def _estimate_hosted_batch_item_size(prepared: dict[str, Any]) -> int:
    context = prepared.get("normalization_context") or {}
    raw = " ".join(
        str(value or "")
        for value in (
            prepared.get("descripcion"),
            prepared.get("ficha_tecnica"),
            prepared.get("unidad_medida"),
            prepared.get("numero_item"),
            prepared.get("precio_referencia_entidad"),
            json.dumps(context, ensure_ascii=False, separators=(",", ":")),
        )
    )
    return len(compact_text(raw))


def _chunk_hosted_benchmark_items(
    rows: list[dict[str, Any]],
    *,
    batch_size: int,
    max_chars: int = 2400,
) -> list[list[dict[str, Any]]]:
    max_items = max(int(batch_size or 1), 1)
    chunks: list[list[dict[str, Any]]] = []
    current: list[dict[str, Any]] = []
    current_chars = 0
    for row in rows:
        row_chars = _estimate_hosted_batch_item_size(row)
        row_max_items = 1 if row_chars >= 950 else max_items
        would_overflow_items = len(current) >= row_max_items
        would_overflow_chars = current and (current_chars + row_chars > max_chars)
        if current and (would_overflow_items or would_overflow_chars):
            chunks.append(current)
            current = []
            current_chars = 0
        current.append(row)
        current_chars += row_chars
    if current:
        chunks.append(current)
    return chunks


def _split_benchmark_batch_for_retry(batch: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    if len(batch) <= 2:
        return [[item] for item in batch]
    midpoint = max(1, len(batch) // 2)
    return [batch[:midpoint], batch[midpoint:]]


def _is_timeout_like_error(message: str) -> bool:
    normalized = compact_text(message).lower()
    return any(
        marker in normalized
        for marker in (
            "timed out",
            "timeout",
            "deadline",
            "read operation timed out",
            "504",
        )
    )


def _prepared_item_key(prepared: dict[str, Any]) -> str:
    for value in (prepared.get("item_uid"), prepared.get("benchmark_code"), prepared.get("normalized_index")):
        clean = compact_text(value)
        if clean:
            return clean
    return ""


def _ai_result_key(payload: dict[str, Any]) -> str:
    for field in ("item_uid", "benchmark_code", "normalized_index"):
        clean = compact_text(payload.get(field))
        if clean:
            return clean
    return ""


def _inject_prepared_identity(payload: dict[str, Any], prepared: dict[str, Any]) -> dict[str, Any]:
    merged = dict(payload)
    for field in ("item_uid", "benchmark_code", "normalized_index", "numero_item"):
        if compact_text(merged.get(field)):
            continue
        if prepared.get(field) is not None:
            merged[field] = prepared.get(field)
    return merged


def _needs_candidate_rescue(ai_result: dict[str, Any] | None) -> bool:
    if ai_result is None:
        return True
    normalized = _normalize_benchmark_ai_item_payload(ai_result)
    return not _has_usable_pricing_sources(normalized.get("sources") or [])


def _build_benchmark_policy(*, config: BenchmarkConfig, benchmark_mode: str) -> dict[str, Any]:
    return {
        "benchmark_mode": benchmark_mode,
        "country_focus": config.country_focus,
        "alternate_countries": list(config.alternate_countries),
        "currency": config.currency,
        "allow_international_refs": config.allow_international_refs,
        "allow_marketplace": config.allow_marketplace,
        "import_markup_percent": config.import_markup_percent,
        "minimum_compatibility": config.minimum_compatibility,
        "target_sources_per_item": config.target_sources_per_item,
        "confidence_threshold": config.confidence_threshold,
        "vat_rate_percent": config.vat_rate_percent,
        "audit_level": config.audit_level,
    }


def _build_ai_batch_item(
    prepared: dict[str, Any],
    *,
    candidates: list[SearchCandidate],
    hosted_search: bool,
    audit_level: str = "normal",
) -> dict[str, Any]:
    normalization_context = _compact_benchmark_normalization_context(
        prepared.get("normalization_context") or {},
        allowed_keys=(
            "estado",
            "numero_lote",
            "valor_unitario",
            "tipo_valor_unitario",
            "valor_unitario_con_iva",
            "valor_total",
        ),
    )
    if hosted_search:
        payload = _compact_payload_fields(
            {
                "item_uid": prepared.get("item_uid"),
                "benchmark_code": prepared.get("benchmark_code"),
                "numero_item": prepared.get("numero_item"),
                "descripcion": prepared.get("descripcion"),
                "ficha_tecnica": prepared.get("ficha_tecnica"),
                "unidad_medida": prepared.get("unidad_medida"),
                "cantidad": prepared.get("cantidad"),
                "precio_referencia_entidad": prepared.get("precio_referencia_entidad"),
                "precio_referencia_unit": prepared.get("precio_referencia_unit"),
                "precio_referencia_total": prepared.get("precio_referencia_total"),
                "tipo_valor_referencia_entidad": prepared.get("tipo_valor_referencia_entidad"),
                "benchmark_mode": prepared.get("benchmark_mode"),
                "normalization_context": normalization_context,
            },
            required={"item_uid", "benchmark_code"},
        )
        if str(audit_level or "normal").lower() == "deep":
            payload["search_description"] = prepared.get("search_description")
        return payload
    return _compact_payload_fields(
        {
            "item_uid": prepared.get("item_uid"),
            "benchmark_code": prepared.get("benchmark_code"),
            "numero_item": prepared.get("numero_item"),
            "descripcion": prepared.get("descripcion"),
            "search_description": prepared.get("search_description"),
            "ficha_tecnica": prepared.get("ficha_tecnica"),
            "unidad_medida": prepared.get("unidad_medida"),
            "cantidad": prepared.get("cantidad"),
            "precio_referencia_entidad": prepared.get("precio_referencia_entidad"),
            "precio_referencia_unit": prepared.get("precio_referencia_unit"),
            "precio_referencia_total": prepared.get("precio_referencia_total"),
            "tipo_valor_referencia_entidad": prepared.get("tipo_valor_referencia_entidad"),
            "benchmark_mode": prepared.get("benchmark_mode"),
            "normalization_context": normalization_context,
            "search_queries": prepared.get("search_queries") or [],
            "candidates": [candidate.to_dict() for candidate in candidates],
        },
        required={"item_uid", "benchmark_code"},
    )


def _validate_benchmark_ai_batch_payload(payload: dict[str, Any], *, batch_items: list[dict[str, Any]]) -> dict[str, Any]:
    items = payload.get("items")
    if not isinstance(items, list):
        raise RuntimeError("Benchmark AI batch response must include an items list")
    if "global_notes" in payload and not isinstance(payload["global_notes"], list):
        raise RuntimeError("Benchmark AI batch response global_notes must be a list")
    expected_keys = {
        compact_text(item.get("item_uid") or item.get("benchmark_code")): item
        for item in batch_items
        if compact_text(item.get("item_uid") or item.get("benchmark_code"))
    }
    expected_by_numero_item = {
        compact_text(item.get("numero_item")): item
        for item in batch_items
        if compact_text(item.get("numero_item"))
    }
    validated_items: list[dict[str, Any]] = []
    seen: set[str] = set()
    allow_positional_fallback = len(items) == len(batch_items)
    for index, item_payload in enumerate(items):
        if not isinstance(item_payload, dict):
            raise RuntimeError("Benchmark AI batch items must be JSON objects")
        normalized = _validate_benchmark_ai_payload(item_payload)
        item_key = _ai_result_key(normalized)
        prepared = expected_keys.get(item_key) if item_key else None
        if prepared is None:
            numero_item_key = compact_text(normalized.get("numero_item"))
            prepared = expected_by_numero_item.get(numero_item_key) if numero_item_key else None
        if prepared is None and allow_positional_fallback and index < len(batch_items):
            prepared = batch_items[index]
        if prepared is None:
            raise RuntimeError("Benchmark AI batch response returned an unknown item identifier")
        normalized = _inject_prepared_identity(normalized, prepared)
        item_key = _prepared_item_key(prepared)
        if item_key in seen:
            continue
        seen.add(item_key)
        validated_items.append(normalized)
    payload["items"] = validated_items
    payload["global_notes"] = [compact_text(str(note)) for note in (payload.get("global_notes") or []) if compact_text(str(note))]
    return payload


def _coerce_legacy_benchmark_source_payload(source: dict[str, Any]) -> dict[str, Any]:
    url = compact_text(source.get("url") or source.get("link") or source.get("uri"))
    title = compact_text(
        source.get("product_title")
        or source.get("title")
        or source.get("name")
        or source.get("product_name")
        or source.get("description")
    )
    brand_detected = compact_text(
        source.get("brand_detected")
        or source.get("brand")
        or source.get("manufacturer")
    ) or None
    model_detected = compact_text(
        source.get("model_detected")
        or source.get("model")
        or source.get("reference")
        or source.get("sku")
    ) or None
    price_found = source.get("price_found", source.get("price"))
    if isinstance(price_found, str):
        price_found = parse_number_like(price_found)
    compatibility = source.get("compatibility") or source.get("technical_match")
    availability = source.get("availability")
    is_available = _normalize_boolish(availability, default=True) if availability is not None else True
    source_name = compact_text(
        source.get("source_name")
        or source.get("seller")
        or source.get("store")
        or source.get("marketplace_name")
        or _source_name_from_url(url)
        or title
    )
    source_type = compact_text(source.get("source_type")) or _infer_source_type(url, title)
    vat_info = source.get("vat_info")
    if vat_info is None and source.get("vat_included") is not None:
        vat_info = "con_iva" if _normalize_boolish(source.get("vat_included"), default=False) else "sin_iva"
    rejection_reason = compact_text(source.get("rejection_reason"))
    if not rejection_reason and not is_available:
        rejection_reason = "La referencia no figura disponible para compra."
    elif not rejection_reason and not _is_positive_numeric(price_found):
        rejection_reason = "La referencia no muestra un precio usable."
    compatibility_level = _normalize_compatibility_level(compatibility)
    condition_note = _normalize_condition_note(source.get("condition_note") or source.get("condition") or source.get("estado"))
    usable_default = (
        _is_positive_numeric(price_found)
        and compatibility_level in {"exacto", "equivalente", "aproximado"}
        and is_available
        and condition_note not in {"usado", "reacondicionado"}
    )
    usable_for_pricing = _normalize_boolish(source.get("usable_for_pricing"), default=usable_default)
    pricing_recommendation = source.get("pricing_recommendation")
    if not pricing_recommendation:
        pricing_recommendation = "usar" if usable_for_pricing else "no_usar"
    short_note = compact_text(
        source.get("short_note")
        or source.get("observation")
        or source.get("observacion")
        or source.get("note")
    )
    return {
        "source_name": source_name,
        "source_type": source_type,
        "url": url,
        "product_title": title,
        "brand_detected": brand_detected,
        "model_detected": model_detected,
        "price_found": price_found,
        "currency": source.get("currency"),
        "vat_info": vat_info,
        "unit_basis": source.get("unit_basis") or source.get("unit") or source.get("pricing_unit"),
        "package_basis": source.get("package_basis") or source.get("package") or source.get("presentation"),
        "compatibility": compatibility_level,
        "usable_for_pricing": usable_for_pricing,
        "pricing_recommendation": pricing_recommendation,
        "rejection_reason": rejection_reason or None,
        "is_marketplace": source.get("is_marketplace"),
        "is_international": source.get("is_international"),
        "condition_note": condition_note,
        "presentation_note": source.get("presentation_note") or source.get("presentation") or "",
        "short_note": short_note,
        "confidence_score": source.get("confidence_score"),
    }


def _derive_benchmark_result_from_sources(sources: list[dict[str, Any]]) -> tuple[str, str, float]:
    if not sources:
        return "inconclusive", "sin_match", 0.0
    best_compatible = "sin_match"
    best_confidence = 0.0
    usable_found = False
    partial_signal = False
    for source in sources:
        compatibility = _normalize_compatibility_level(source.get("compatibility"))
        if COMPATIBILITY_RANKS[compatibility] > COMPATIBILITY_RANKS[best_compatible]:
            best_compatible = compatibility
        confidence_score = source.get("confidence_score")
        if isinstance(confidence_score, str):
            confidence_score = parse_number_like(confidence_score)
        if isinstance(confidence_score, (int, float)):
            best_confidence = max(best_confidence, max(0.0, min(float(confidence_score), 1.0)))
        if _is_pricing_usable_source(source):
            usable_found = True
        elif compatibility in {"exacto", "equivalente", "aproximado"}:
            partial_signal = True
    if usable_found:
        search_status = "matched" if best_compatible in {"exacto", "equivalente"} else "partial"
    elif partial_signal:
        search_status = "partial"
    else:
        search_status = "not_found"
    return search_status, best_compatible, best_confidence


def _coerce_legacy_benchmark_ai_payload(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        return {}
    normalized = dict(payload)
    if not isinstance(normalized.get("sources"), list) and isinstance(normalized.get("market_references"), list):
        normalized["sources"] = [
            _coerce_legacy_benchmark_source_payload(source)
            for source in normalized.get("market_references") or []
            if isinstance(source, dict)
        ]
    elif isinstance(normalized.get("sources"), list):
        normalized["sources"] = [
            _coerce_legacy_benchmark_source_payload(source) if isinstance(source, dict) else source
            for source in normalized.get("sources") or []
        ]

    technical_evaluation = compact_text(
        normalized.get("technical_evaluation")
        or normalized.get("analysis")
        or normalized.get("benchmark_analysis")
    )
    if technical_evaluation and not compact_text(normalized.get("observaciones")):
        normalized["observaciones"] = technical_evaluation
    if technical_evaluation and not compact_text(normalized.get("lectura_comercial")):
        normalized["lectura_comercial"] = technical_evaluation

    sources = normalized.get("sources") if isinstance(normalized.get("sources"), list) else []
    derived_search_status, derived_compatibility, derived_confidence = _derive_benchmark_result_from_sources(sources)
    if not compact_text(normalized.get("search_status")):
        normalized["search_status"] = derived_search_status
    if not compact_text(normalized.get("compatibility_level")) or _normalize_compatibility_level(normalized.get("compatibility_level")) == "sin_match":
        normalized["compatibility_level"] = derived_compatibility
    if normalized.get("confidence") is None and derived_confidence > 0:
        normalized["confidence"] = derived_confidence

    if normalized.get("needs_human_review") is None:
        normalized["needs_human_review"] = not (
            normalized.get("search_status") == "matched"
            and _normalize_compatibility_level(normalized.get("compatibility_level")) in {"exacto", "equivalente"}
            and isinstance(normalized.get("confidence"), (int, float))
            and float(normalized.get("confidence")) >= 0.65
            and any(_is_pricing_usable_source(source) for source in sources)
        )

    audit = normalized.get("audit") if isinstance(normalized.get("audit"), dict) else {}
    if technical_evaluation and not compact_text(audit.get("decision_summary")):
        audit["decision_summary"] = technical_evaluation
    normalized["audit"] = audit

    if not compact_text(normalized.get("source_summary")) and sources:
        usable_source = next((source for source in sources if _is_pricing_usable_source(source)), None)
        normalized["source_summary"] = _source_label_from_value(usable_source or sources[0])
    return normalized


def _normalize_benchmark_ai_item_payload(payload: dict[str, Any]) -> dict[str, Any]:
    normalized = _coerce_legacy_benchmark_ai_payload(payload)
    legacy_market_cost = normalized.get("costo_unitario_mercado")
    if isinstance(legacy_market_cost, str):
        legacy_market_cost = parse_number_like(legacy_market_cost)
    normalized["costo_unitario_mercado"] = legacy_market_cost
    normalized["numero_item"] = compact_text(normalized.get("numero_item"))
    normalized["search_status"] = _normalize_search_status(normalized.get("search_status"))
    normalized["tipo_ficha"] = compact_text(normalized.get("tipo_ficha")) or "insuficiente"
    normalized["marca_o_linea_detectada"] = compact_text(normalized.get("marca_o_linea_detectada")) or None
    normalized["segmento_comercial_detectado"] = compact_text(normalized.get("segmento_comercial_detectado")) or "insuficiente"
    normalized["requisito_critico"] = compact_text(normalized.get("requisito_critico"))
    normalized["senales_de_cierre"] = _normalize_text_list(normalized.get("senales_de_cierre"), max_items=4)
    normalized["estrategia_busqueda"] = compact_text(normalized.get("estrategia_busqueda")) or "informacion_insuficiente"
    normalized["lectura_comercial"] = compact_text(normalized.get("lectura_comercial"))
    normalized["compatibility_level"] = _normalize_compatibility_level(normalized.get("compatibility_level"))
    normalized["source_summary"] = compact_text(normalized.get("source_summary"))
    normalized["observaciones"] = compact_text(normalized.get("observaciones"))
    normalized["alerts"] = _normalize_text_list(normalized.get("alerts"), max_items=3)
    normalized["risks"] = _normalize_text_list(normalized.get("risks"), max_items=3)
    normalized["missing_critical_data"] = _normalize_text_list(normalized.get("missing_critical_data"), max_items=3)
    normalized["inconsistencies_detected"] = _normalize_text_list(normalized.get("inconsistencies_detected"), max_items=3)
    normalized["sources"] = _normalize_benchmark_sources(normalized.get("sources"))
    confidence = normalized.get("confidence")
    if isinstance(confidence, str):
        confidence = parse_number_like(confidence)
    normalized["confidence"] = max(0.0, min(float(confidence), 1.0)) if isinstance(confidence, (int, float)) else 0.0
    normalized["needs_human_review"] = _normalize_boolish(normalized.get("needs_human_review"), default=False)

    audit = normalized.get("audit") if isinstance(normalized.get("audit"), dict) else {}
    audit["decision_summary"] = compact_text(audit.get("decision_summary"))
    audit["selection_reason"] = compact_text(audit.get("selection_reason"))
    audit["equivalence_note"] = compact_text(audit.get("equivalence_note"))
    audit["market_scope"] = compact_text(audit.get("market_scope")) or "incierto"
    audit["decisive_signals"] = _normalize_text_list(audit.get("decisive_signals"), max_items=4)
    audit["rejected_interpretations"] = _normalize_text_list(audit.get("rejected_interpretations"), max_items=3)
    audit["unresolved_doubts"] = _normalize_text_list(audit.get("unresolved_doubts"), max_items=3)
    audit["search_terms_used"] = _normalize_text_list(audit.get("search_terms_used"), max_items=5)
    normalized["audit"] = audit

    if not normalized["source_summary"]:
        preferred_source = next((source for source in normalized["sources"] if source.get("usable_for_pricing")), None)
        normalized["source_summary"] = _source_label_from_value(preferred_source or (normalized["sources"][0] if normalized["sources"] else None))
    return normalized


def _normalize_text_list(value: Any, *, max_items: int = 3) -> list[str]:
    if not isinstance(value, list):
        return []
    output: list[str] = []
    seen: set[str] = set()
    for item in value:
        text = compact_text(item)
        if not text or text in seen:
            continue
        seen.add(text)
        output.append(text)
        if len(output) >= max_items:
            break
    return output


def _normalize_boolish(value: Any, *, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        normalized = compact_text(value).lower()
        if normalized in {"1", "true", "yes", "si", "on", "usar", "usado"}:
            return True
        if normalized in {"0", "false", "no", "off"}:
            return False
    return default


def _normalize_currency_code(value: Any, *, default: str = "COP") -> str:
    normalized = compact_text(value).upper().replace("$", "")
    mapping = {
        "": default,
        "COP": "COP",
        "PESO COLOMBIANO": "COP",
        "PESOS COLOMBIANOS": "COP",
        "USD": "USD",
        "US": "USD",
        "DOLAR": "USD",
        "DOLARES": "USD",
        "US DOLLAR": "USD",
        "EUR": "EUR",
        "EURO": "EUR",
        "EUROS": "EUR",
    }
    return mapping.get(normalized, normalized or default)


def _normalize_vat_info(value: Any) -> str:
    normalized = compact_text(value).lower()
    if normalized in {"con_iva", "sin_iva", "no_visible", "desconocido"}:
        return normalized
    return "no_visible"


def _normalize_search_status(value: Any) -> str:
    normalized = compact_text(value).lower()
    if normalized in {"matched", "partial", "not_found", "inconclusive"}:
        return normalized
    return "inconclusive"


def _normalize_compatibility_level(value: Any) -> str:
    normalized = compact_text(value).lower()
    if normalized in COMPATIBILITY_RANKS:
        return normalized
    return "sin_match"


def _normalize_pricing_recommendation(value: Any, *, default: str = "usar_con_reserva") -> str:
    normalized = compact_text(value).lower()
    if normalized in PRICING_RECOMMENDATION_RANKS:
        return normalized
    return default


def _normalize_condition_note(value: Any) -> str:
    normalized = compact_text(value).lower()
    if normalized in SOURCE_CONDITION_RANKS:
        return normalized
    return "no_claro"


@lru_cache(maxsize=4)
def _cached_fx_summary(target_currency: str) -> dict[str, Any]:
    try:
        return fetch_fx_summary(target_currency).to_dict()
    except Exception:
        return {}


def _convert_price_to_target_currency(amount: Any, *, currency: Any, target_currency: str) -> float | None:
    if not isinstance(amount, (int, float)):
        return None
    source_currency = _normalize_currency_code(currency)
    target = _normalize_currency_code(target_currency)
    if source_currency == target:
        return float(amount)
    if target != "COP":
        return None
    summary = _cached_fx_summary(target)
    if source_currency == "USD":
        rate = parse_number_like(summary.get("usd_to_target"))
    elif source_currency == "EUR":
        rate = parse_number_like(summary.get("eur_to_target"))
    else:
        return None
    if not isinstance(rate, (int, float)) or rate <= 0:
        return None
    return float(amount) * float(rate)


def _build_pricing_source_snapshot(
    source: dict[str, Any],
    *,
    index: int,
    config: BenchmarkConfig,
) -> dict[str, Any] | None:
    raw_price = source.get("price_found")
    if isinstance(raw_price, str):
        raw_price = parse_number_like(raw_price)
    if not _is_positive_numeric(raw_price):
        return None
    compatibility = _normalize_compatibility_level(source.get("compatibility"))
    if COMPATIBILITY_RANKS[compatibility] <= 0:
        return None
    usable_for_pricing = _normalize_boolish(source.get("usable_for_pricing"), default=True)
    pricing_recommendation = _normalize_pricing_recommendation(
        source.get("pricing_recommendation"),
        default="usar" if usable_for_pricing else "no_usar",
    )
    if not usable_for_pricing or PRICING_RECOMMENDATION_RANKS[pricing_recommendation] <= 0:
        return None
    condition_note = _normalize_condition_note(source.get("condition_note"))
    if SOURCE_CONDITION_RANKS[condition_note] <= 0 and condition_note in {"usado", "reacondicionado"}:
        return None

    converted_price = _convert_price_to_target_currency(
        raw_price,
        currency=source.get("currency"),
        target_currency=config.currency,
    )
    if converted_price is None:
        if _normalize_currency_code(source.get("currency")) == _normalize_currency_code(config.currency):
            converted_price = float(raw_price)
        else:
            return None
    is_international = _normalize_boolish(source.get("is_international"), default=not _is_local_source(source))
    if is_international and not config.allow_international_refs:
        return None
    import_markup_pct = max(float(config.import_markup_percent or 0.0), 0.0) if is_international else 0.0
    final_price = float(converted_price) * (1.0 + (import_markup_pct / 100.0))
    snapshot = {
        "index": index,
        "source": source,
        "base_price": float(converted_price),
        "final_price": final_price,
        "import_markup_pct": import_markup_pct,
        "market_scope": "internacional_ajustado" if is_international and import_markup_pct > 0 else ("internacional" if is_international else "local"),
        "score": (
            PRICING_RECOMMENDATION_RANKS[pricing_recommendation],
            COMPATIBILITY_RANKS[compatibility],
            SOURCE_CONDITION_RANKS[condition_note],
            1 if _normalize_vat_info(source.get("vat_info")) in {"con_iva", "sin_iva"} else 0,
            1 if compact_text(source.get("product_title")) else 0,
            1 if compact_text(source.get("url")) else 0,
            -round(final_price, 6),
            1 if _is_local_source(source) else 0,
        ),
    }
    source["computed_price_base"] = round(snapshot["base_price"], 6)
    source["computed_price_final"] = round(snapshot["final_price"], 6)
    source["computed_currency_target"] = _normalize_currency_code(config.currency)
    source["computed_import_markup_pct"] = import_markup_pct
    return snapshot


def _select_pricing_source(
    sources: list[dict[str, Any]],
    *,
    config: BenchmarkConfig,
    chosen_source_index: Any = None,
) -> dict[str, Any] | None:
    snapshots = [
        snapshot
        for index, source in enumerate(sources)
        if (snapshot := _build_pricing_source_snapshot(source, index=index, config=config)) is not None
    ]
    if not snapshots:
        return None
    preferred = None
    if isinstance(chosen_source_index, int):
        preferred = next((snapshot for snapshot in snapshots if snapshot["index"] == chosen_source_index), None)
    best = max(snapshots, key=lambda snapshot: snapshot["score"])
    if preferred and preferred["score"] == best["score"]:
        return preferred
    return best


def _apply_cost_policy(
    cost: Any,
    *,
    chosen_source: SearchCandidate | dict[str, Any] | None,
    config: BenchmarkConfig,
    audit: Any,
) -> tuple[float | int | None, float, str]:
    market_scope = compact_text((audit or {}).get("market_scope")) if isinstance(audit, dict) else ""
    if not isinstance(cost, (int, float)):
        return None, 0.0, market_scope or "sin_match"
    if not chosen_source or _is_local_source(chosen_source):
        return float(cost), 0.0, market_scope or "local"
    if not config.allow_international_refs:
        return float(cost), 0.0, market_scope or "mixto"
    markup = max(float(config.import_markup_percent or 0.0), 0.0)
    if markup <= 0:
        return float(cost), 0.0, market_scope or "mixto"
    adjusted = float(cost) * (1.0 + (markup / 100.0))
    return adjusted, markup, market_scope or "internacional_ajustado"


def _apply_cost_policy(
    cost: Any,
    *,
    chosen_source: SearchCandidate | dict[str, Any] | None,
    config: BenchmarkConfig,
    audit: Any,
) -> tuple[float | int | None, float, str]:
    market_scope = compact_text((audit or {}).get("market_scope")) if isinstance(audit, dict) else ""
    if not isinstance(cost, (int, float)):
        return None, 0.0, market_scope or "sin_match"
    if not chosen_source or _is_local_source(chosen_source):
        return cost, 0.0, market_scope or "local"
    if not config.allow_international_refs:
        return cost, 0.0, market_scope or "mixto"
    markup = max(float(config.import_markup_percent or 0.0), 0.0)
    if markup <= 0:
        return cost, 0.0, market_scope or "mixto"
    adjusted = float(cost) * (1.0 + (markup / 100.0))
    return adjusted, markup, market_scope or "internacional_ajustado"


def _is_candidate_allowed(candidate: SearchCandidate, *, config: BenchmarkConfig) -> bool:
    host = _source_name_from_url(candidate.url)
    if any(blocked in host for blocked in config.blocked_domains):
        return False
    if not config.allow_marketplace and candidate.source_type == "marketplace":
        return False
    if not config.allow_international_refs and not _is_local_candidate(candidate):
        return False
    return True


def _fallback_benchmark_resolution(prepared: dict[str, Any], candidates: list[SearchCandidate]) -> dict[str, Any]:
    priced = [candidate for candidate in candidates if _is_positive_numeric(candidate.extracted_price)]
    if not priced:
        return {
            "search_status": "not_found",
            "compatibility_level": "sin_match",
            "chosen_source_index": None,
            "costo_unitario_mercado": None,
            "currency": "COP",
            "vat_info": "no_visible",
            "viabilidad": "sin techo para comparar" if prepared.get("precio_referencia_entidad") in (None, "") else "riesgoso",
            "source_summary": "Sin benchmark confiable",
            "observaciones": "No se encontró una referencia con precio utilizable.",
            "confidence": 0.15,
            "needs_human_review": True,
            "notes": ["Fallback sin precio visible."],
            "ai_used": False,
        }

    best = _pick_fallback_candidate(prepared, priced)
    chosen_index = candidates.index(best)
    viability = _infer_viability(best.extracted_price, prepared.get("precio_referencia_entidad"))
    local_source = _is_local_candidate(best)
    return {
        "search_status": "matched",
        "compatibility_level": "aproximado" if local_source else "sin_match",
        "chosen_source_index": chosen_index,
        "costo_unitario_mercado": best.extracted_price,
        "currency": best.currency or "COP",
        "vat_info": best.vat_info,
        "viabilidad": viability,
        "source_summary": f"{best.source_name} · búsqueda preliminar",
        "observaciones": "Resultado preliminar sin validación IA; conviene revisar compatibilidad."
        if local_source
        else "Referencia externa o ambigua; conviene revisar compatibilidad.",
        "confidence": 0.48 if local_source else 0.28,
        "needs_human_review": True,
        "notes": ["Se tomó el precio visible más bajo con fallback determinístico."],
        "ai_used": False,
    }


def _infer_viability(cost: Any, reference: Any) -> str:
    if not isinstance(cost, (int, float)) or not isinstance(reference, (int, float)) or reference <= 0:
        return "sin techo para comparar"
    ratio = float(cost) / float(reference)
    if ratio <= 0.8:
        return "viable"
    if ratio <= 0.95:
        return "apretado"
    if ratio <= 1.05:
        return "riesgoso"
    return "inviable"


def _format_benchmark_row(row: dict[str, Any], settings: dict[str, Any]) -> dict[str, Any]:
    display = dict(row)
    for column in (
        "cantidad",
        "precio_referencia_entidad",
        "costo_unitario_base",
        "ajuste_importacion_pct",
        "costo_unitario_mercado",
        "costo_total_mercado",
        "confidence",
    ):
        display[column] = format_numeric_value(row.get(column), settings, null_label="")
    for column in (
        "senales_de_cierre",
        "alerts",
        "risks",
        "missing_critical_data",
        "inconsistencies_detected",
    ):
        display[column] = " | ".join(str(item) for item in (row.get(column) or []))
    for column in (
        "benchmark_code",
        "item_uid",
        "file_name",
        "numero_lote",
        "numero_item",
        "descripcion",
        "search_description",
        "unidad_medida",
        "tipo_valor_referencia_entidad",
        "search_status",
        "tipo_ficha",
        "marca_o_linea_detectada",
        "segmento_comercial_detectado",
        "requisito_critico",
        "estrategia_busqueda",
        "lectura_comercial",
        "source_summary",
        "observaciones",
        "compatibility_level",
        "viabilidad",
        "vat_info",
    ):
        if display.get(column) is None:
            display[column] = ""
    return display


def _parse_json_object(content: str) -> dict[str, Any]:
    cleaned = content.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        payload = json.loads(cleaned)
    except json.JSONDecodeError:
        payload = json.loads(_extract_json_object_text(cleaned))
    if not isinstance(payload, dict):
        raise RuntimeError("Benchmark AI response is not a JSON object")
    return payload


def _extract_json_object_text(content: str) -> str:
    start = content.find("{")
    if start < 0:
        raise RuntimeError("Benchmark AI response does not contain a JSON object")
    depth = 0
    in_string = False
    escape = False
    for index in range(start, len(content)):
        char = content[index]
        if in_string:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return content[start : index + 1]
    raise RuntimeError("Benchmark AI response does not contain a complete JSON object")


def _validate_benchmark_ai_payload(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise RuntimeError("Benchmark AI response must be a JSON object")
    payload = _coerce_legacy_benchmark_ai_payload(payload)
    if isinstance(payload.get("confidence"), (int, float)):
        payload["confidence"] = max(0.0, min(float(payload["confidence"]), 1.0))
    chosen_source_index = payload.get("chosen_source_index")
    if isinstance(chosen_source_index, str):
        chosen_source_index = parse_number_like(chosen_source_index)
        if isinstance(chosen_source_index, (int, float)):
            chosen_source_index = int(chosen_source_index)
            payload["chosen_source_index"] = chosen_source_index
    if chosen_source_index is not None and not isinstance(chosen_source_index, int):
        raise RuntimeError("Benchmark AI response must include integer chosen_source_index or null")
    if "sources" in payload and not isinstance(payload["sources"], list):
        raise RuntimeError("Benchmark AI response sources must be a list when present")
    audit = payload.get("audit")
    if audit is not None and not isinstance(audit, dict):
        raise RuntimeError("Benchmark AI response audit must be an object when present")
    search_terms_used = audit.get("search_terms_used") if isinstance(audit, dict) else None
    if search_terms_used is not None and not isinstance(search_terms_used, list):
        raise RuntimeError("Benchmark AI response audit.search_terms_used must be a list when present")
    if "notes" in payload and not isinstance(payload["notes"], list):
        raise RuntimeError("Benchmark AI response notes must be a list when present")
    return payload


def _normalize_benchmark_sources(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    output: list[dict[str, Any]] = []
    for source in value:
        if not isinstance(source, dict):
            continue
        source = _coerce_legacy_benchmark_source_payload(source)
        url = compact_text(source.get("url"))
        title = compact_text(source.get("product_title") or source.get("title"))
        source_name = compact_text(source.get("source_name") or source.get("title") or _source_name_from_url(url))
        price_found = source.get("price_found")
        if isinstance(price_found, str):
            price_found = parse_number_like(price_found)
        source_type = compact_text(source.get("source_type")) or _infer_source_type(url, title)
        is_marketplace = _normalize_boolish(source.get("is_marketplace"), default=source_type == "marketplace")
        compatibility = _normalize_compatibility_level(source.get("compatibility"))
        condition_note = _normalize_condition_note(source.get("condition_note"))
        usable_default = _is_positive_numeric(price_found) and compatibility in {"exacto", "equivalente", "aproximado"} and condition_note not in {"usado", "reacondicionado"}
        usable_for_pricing = _normalize_boolish(source.get("usable_for_pricing"), default=usable_default)
        pricing_recommendation = _normalize_pricing_recommendation(
            source.get("pricing_recommendation"),
            default="usar" if usable_for_pricing else "no_usar",
        )
        output.append(
            {
                "source_name": source_name,
                "source_type": source_type,
                "url": url,
                "product_title": title,
                "brand_detected": compact_text(source.get("brand_detected")) or None,
                "model_detected": compact_text(source.get("model_detected")) or None,
                "price_found": price_found,
                "currency": _normalize_currency_code(source.get("currency")),
                "vat_info": _normalize_vat_info(source.get("vat_info")),
                "unit_basis": compact_text(source.get("unit_basis")),
                "package_basis": compact_text(source.get("package_basis")),
                "compatibility": compatibility,
                "usable_for_pricing": usable_for_pricing,
                "pricing_recommendation": pricing_recommendation,
                "rejection_reason": compact_text(source.get("rejection_reason")) or None,
                "is_marketplace": is_marketplace,
                "is_international": _normalize_boolish(source.get("is_international"), default=not _is_local_source({"url": url})),
                "condition_note": condition_note,
                "presentation_note": compact_text(source.get("presentation_note")),
                "short_note": compact_text(source.get("short_note")),
            }
        )
    return output


def _normalize_candidate_benchmark_sources(candidates: list[SearchCandidate]) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    for candidate in candidates:
        if not isinstance(candidate, SearchCandidate):
            continue
        has_price = _is_positive_numeric(candidate.extracted_price)
        normalized.append(
            {
                "source_name": compact_text(candidate.source_name),
                "source_type": compact_text(candidate.source_type),
                "url": compact_text(candidate.url),
                "product_title": compact_text(candidate.product_title),
                "brand_detected": None,
                "model_detected": None,
                "price_found": candidate.extracted_price,
                "currency": _normalize_currency_code(candidate.currency),
                "vat_info": _normalize_vat_info(candidate.vat_info),
                "unit_basis": compact_text(candidate.unit_basis),
                "package_basis": "",
                "compatibility": "aproximado" if has_price else "sin_match",
                "usable_for_pricing": has_price,
                "pricing_recommendation": "usar_con_reserva" if has_price else "no_usar",
                "rejection_reason": None if has_price else "Sin precio visible en la referencia recuperada.",
                "is_marketplace": candidate.source_type == "marketplace",
                "is_international": not _is_local_candidate(candidate),
                "condition_note": "no_claro",
                "presentation_note": "",
                "short_note": compact_text(candidate.short_note or candidate.snippet),
            }
        )
    return normalized


def _merge_benchmark_sources(primary: list[dict[str, Any]], fallback: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged: list[dict[str, Any]] = []
    seen_keys: set[str] = set()

    def register(source: dict[str, Any]) -> None:
        url = compact_text(source.get("url"))
        title = compact_text(source.get("product_title"))
        key = url or f"{compact_text(source.get('source_name')).lower()}|{title.lower()}"
        if not key:
            key = f"source:{len(merged)}"
        if key in seen_keys:
            return
        seen_keys.add(key)
        merged.append(source)

    for source in primary:
        register(source)
    for source in fallback:
        register(source)
    return merged


def _is_pricing_usable_source(source: dict[str, Any]) -> bool:
    raw_price = source.get("price_found")
    if isinstance(raw_price, str):
        raw_price = parse_number_like(raw_price)
    if not _is_positive_numeric(raw_price):
        return False
    compatibility = _normalize_compatibility_level(source.get("compatibility"))
    if COMPATIBILITY_RANKS[compatibility] <= 0:
        return False
    usable_for_pricing = _normalize_boolish(source.get("usable_for_pricing"), default=True)
    pricing_recommendation = _normalize_pricing_recommendation(
        source.get("pricing_recommendation"),
        default="usar" if usable_for_pricing else "no_usar",
    )
    if not usable_for_pricing or PRICING_RECOMMENDATION_RANKS[pricing_recommendation] <= 0:
        return False
    condition_note = _normalize_condition_note(source.get("condition_note"))
    if condition_note in {"usado", "reacondicionado"}:
        return False
    return True


def _has_usable_pricing_sources(sources: list[dict[str, Any]]) -> bool:
    return any(_is_pricing_usable_source(source) for source in sources)


def _describe_benchmark_outcome(
    *,
    ai_error: str | None,
    ai_used: bool,
    market_cost: Any,
    resolved_sources: list[dict[str, Any]],
    source_rescue_used: bool,
    search_status: str,
) -> tuple[str, str]:
    usable_sources = sum(1 for source in resolved_sources if _is_pricing_usable_source(source))
    if isinstance(market_cost, (int, float)):
        if source_rescue_used:
            return (
                "resuelto_con_rescate",
                "La IA no entrego una fuente utilizable; el sistema rescato una referencia preliminar con su busqueda propia.",
            )
        return (
            "resuelto",
            "Se encontro una referencia con precio utilizable para este item.",
        )
    if compact_text(ai_error):
        return ("error_ia", compact_text(ai_error))
    if resolved_sources and usable_sources == 0:
        return (
            "fuentes_descartadas",
            "Se encontraron referencias, pero ninguna tuvo precio o compatibilidad suficiente para costeo.",
        )
    if search_status == "inconclusive":
        return (
            "inconcluso",
            "La evidencia encontrada no fue suficiente para sostener un benchmark confiable.",
        )
    if ai_used:
        return (
            "sin_evidencia_util",
            "La IA analizo el item, pero no encontro evidencia utilizable para costeo.",
        )
    return (
        "sin_evidencia_util",
        "No se encontro evidencia web utilizable para este item.",
    )


def _source_label_from_value(source: SearchCandidate | dict[str, Any] | None) -> str:
    if isinstance(source, SearchCandidate):
        return source.source_name
    if isinstance(source, dict):
        return compact_text(source.get("source_name") or source.get("product_title") or source.get("title"))
    return ""


def _source_url_from_value(source: SearchCandidate | dict[str, Any] | None) -> str:
    if isinstance(source, SearchCandidate):
        return source.url
    if isinstance(source, dict):
        return compact_text(source.get("url"))
    return ""


def _is_local_source(source: SearchCandidate | dict[str, Any]) -> bool:
    if isinstance(source, SearchCandidate):
        return _is_local_candidate(source)
    url = _source_url_from_value(source)
    if not url:
        return True
    return any(marker in _source_name_from_url(url) for marker in (".co", "colombia", "bogota", "medellin"))


def _resolve_duckduckgo_redirect(url: str) -> str:
    if "duckduckgo.com/l/?" in url:
        parsed = parse.urlparse(url)
        query = parse.parse_qs(parsed.query)
        uddg = query.get("uddg", [])
        if uddg:
            return parse.unquote(uddg[0])
    return url


def _source_name_from_url(url: str) -> str:
    parsed = parse.urlparse(url)
    host = parsed.netloc.lower().replace("www.", "")
    return host or "fuente"


def _infer_source_type(url: str, title: str) -> str:
    host = _source_name_from_url(url)
    title_text = compact_text(title).lower()
    if "mercadolibre" in host or "linio" in host or "amazon" in host:
        return "marketplace"
    if any(word in host for word in ("shop", "store", "tienda")):
        return "ecommerce"
    if any(word in title_text for word in ("fabricante", "manufacturer", "official")):
        return "fabricante"
    if host.endswith(".co"):
        return "proveedor local"
    return "fuente trazable"


def _infer_vat_info(text: str) -> str:
    lowered = compact_text(text).lower()
    if "sin iva" in lowered:
        return "sin_iva"
    if "con iva" in lowered or "iva incluido" in lowered or "incluye iva" in lowered:
        return "con_iva"
    return "no_visible"


def _infer_unit_basis(text: str) -> str:
    lowered = compact_text(text).lower()
    for token in ("unidad", "kit", "caja", "paquete", "rollo", "metro", "litro", "ml"):
        if token in lowered:
            return token
    return ""


def _extract_best_price(text: str) -> float | int | None:
    if not text:
        return None
    candidates = []
    contextual_patterns = [
        r'"price"\s*:\s*"?(?P<value>\d+(?:[.,]\d+)?)"?',
        r'"lowprice"\s*:\s*"?(?P<value>\d+(?:[.,]\d+)?)"?',
        r'"highprice"\s*:\s*"?(?P<value>\d+(?:[.,]\d+)?)"?',
        r'product:price:amount[^>]*content="(?P<value>\d+(?:[.,]\d+)?)"',
        r'itemprop="price"[^>]*content="(?P<value>\d+(?:[.,]\d+)?)"',
    ]
    for pattern in contextual_patterns:
        for match in re.finditer(pattern, text, flags=re.IGNORECASE):
            parsed_value = parse_number_like(match.group("value"))
            if isinstance(parsed_value, (int, float)) and parsed_value > 0:
                candidates.append(parsed_value)
    patterns = [
        r"\$\s?\d{1,3}(?:[.\s]\d{3})+(?:,\d{1,2})?",
        r"COP\s?\d{1,3}(?:[.\s]\d{3})+(?:,\d{1,2})?",
        r"\d{1,3}(?:[.\s]\d{3})+(?:,\d{1,2})?\s?COP",
    ]
    for pattern in patterns:
        for match in re.finditer(pattern, text, flags=re.IGNORECASE):
            if not _is_likely_price_match(text, match.start(), match.end()):
                continue
            parsed_value = parse_number_like(match.group(0))
            if isinstance(parsed_value, (int, float)) and parsed_value > 0:
                candidates.append(parsed_value)
    if not candidates:
        return None
    return min(candidates)


def _is_likely_price_match(text: str, start: int, end: int) -> bool:
    context = compact_text(text[max(0, start - 20) : start]).lower()
    blocked_hints = ("envío", "envio", "descuento", "cuotas", "cuota", "ahorro", "off", "%")
    return not any(hint in context for hint in blocked_hints)


def _safe_fetch_text(url: str, *, config: BenchmarkConfig) -> str:
    if not _is_fetchable_url(url, config=config):
        return ""
    req = request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0", "Accept-Language": config.accept_language},
    )
    try:
        with request.urlopen(req, timeout=config.request_timeout_seconds) as response:
            content_type = (response.headers.get_content_type() or "").lower()
            if content_type and content_type not in config.allowed_content_types:
                return ""
            content_length = response.headers.get("Content-Length")
            if content_length:
                try:
                    if int(content_length) > config.max_fetch_bytes:
                        return ""
                except ValueError:
                    pass
            raw = response.read(config.max_fetch_bytes + 1)
            if len(raw) > config.max_fetch_bytes:
                raw = raw[: config.max_fetch_bytes]
            return raw.decode("utf-8", errors="ignore")
    except Exception:
        return ""


def _is_fetchable_url(url: str, *, config: BenchmarkConfig) -> bool:
    path = (parse.urlparse(url).path or "").lower()
    return not any(path.endswith(ext) for ext in config.blocked_extensions)


def _build_search_retriever(config: BenchmarkConfig) -> SearchRetriever:
    provider = (config.search_provider or DEFAULT_BENCHMARK_PROVIDER).strip().lower()
    if provider == "google_custom_search":
        try:
            return GoogleCustomSearchRetriever(config)
        except Exception:
            return FallbackSearchRetriever([WebBenchmarkRetriever(config), BingRssRetriever(config)])
    if provider == "bing_rss":
        return BingRssRetriever(config)
    if provider == "duckduckgo":
        return FallbackSearchRetriever([WebBenchmarkRetriever(config), BingRssRetriever(config)])
    return FallbackSearchRetriever([WebBenchmarkRetriever(config), BingRssRetriever(config)])


def _build_broad_query_terms(base: str, ficha: str, unidad: str) -> str:
    tokens: list[str] = []
    tokens.extend(_extract_significant_tokens(base)[:6])
    for token in _extract_significant_tokens(ficha)[:3]:
        if token not in tokens:
            tokens.append(token)
    normalized_unit = _normalize_search_text(unidad)
    if normalized_unit and normalized_unit not in {"unidad", "und"} and normalized_unit not in tokens:
        tokens.append(normalized_unit)
    if _looks_like_lab_item(" ".join(part for part in (base, ficha) if part)) and "laboratorio" not in tokens:
        tokens.append("laboratorio")
    return " ".join(tokens)


def _build_alias_query_terms(base: str) -> str:
    alias = compact_text(base).lower()
    replacements = {
        "porta objetos": "portaobjetos",
        "cubre objetos": "cubreobjetos",
        "de separación": "separacion",
        "de filtración": "filtracion",
        ",": " ",
    }
    for source, target in replacements.items():
        alias = alias.replace(source, target)
    alias_tokens = _extract_significant_tokens(alias)
    return " ".join(alias_tokens)


def _pick_fallback_candidate(prepared: dict[str, Any], priced: list[SearchCandidate]) -> SearchCandidate:
    return max(
        priced,
        key=lambda item: (
            _candidate_match_score(prepared, item),
            1 if _is_local_candidate(item) else 0,
            -float(item.extracted_price or 0),
        ),
    )


def _candidate_match_score(prepared: dict[str, Any], candidate: SearchCandidate) -> float:
    haystack = _normalize_search_text(
        " ".join(
            part
            for part in (
                candidate.product_title,
                candidate.snippet,
                candidate.source_name,
                candidate.unit_basis,
            )
            if part
        )
    )
    source_tokens = _extract_significant_tokens(str(prepared.get("descripcion") or ""))
    if not source_tokens:
        return 0.0
    overlap = sum(1 for token in source_tokens if token in haystack)
    score = float(overlap)
    if _is_local_candidate(candidate):
        score += 2.0
    if candidate.extracted_price is not None:
        score += 0.5
    return score


def _extract_significant_tokens(text: str) -> list[str]:
    normalized = _normalize_search_text(text)
    tokens = []
    keep_short_tokens = {"xl", "xxl", "xs", "ml", "kg", "gr", "cm", "mm", "lt"}
    for token in normalized.split():
        if token in DEFAULT_BENCHMARK_QUERY_STOPWORDS and token not in keep_short_tokens:
            continue
        if len(token) < 4 and token not in keep_short_tokens and not token.isdigit():
            continue
        tokens.append(token)
    return tokens[:10]


def _normalize_search_text(text: str) -> str:
    lowered = compact_text(text).lower()
    without_accents = unicodedata.normalize("NFKD", lowered).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", " ", without_accents).strip()


def _is_local_candidate(candidate: SearchCandidate) -> bool:
    host = _source_name_from_url(candidate.url)
    combined = " ".join(part for part in (candidate.product_title, candidate.snippet, candidate.url) if part).lower()
    return host.endswith(".co") or "colombia" in combined or ".co/" in candidate.url.lower()


def _infer_currency(text: str, url: str, *, default_currency: str) -> str:
    lowered = compact_text(text).lower()
    host = _source_name_from_url(url)
    if " usd" in lowered or "usd " in lowered:
        return "USD"
    if " eur" in lowered or "euro" in lowered:
        return "EUR"
    if " q" in lowered or host.endswith(".gt"):
        return "GTQ"
    if "cop" in lowered or host.endswith(".co"):
        return "COP"
    return default_currency


def _should_fetch_candidate(url: str) -> bool:
    host = _source_name_from_url(url)
    return host.endswith(".co") or any(domain in host for domain in ("mercadolibre", "falabella", "homecenter", "alkosto", "jumbo", "exito", "panamericana"))


def _looks_like_lab_item(text: str) -> bool:
    normalized = _normalize_search_text(text)
    hints = (
        "embudo",
        "mortero",
        "pistilo",
        "portaobjetos",
        "porta objetos",
        "cubreobjetos",
        "cubre objetos",
        "pipeta",
        "pipetiador",
        "pipeteador",
        "microscopio",
        "laboratorio",
    )
    return any(hint in normalized for hint in hints)


def _strip_tags(text: str) -> str:
    return re.sub(r"<[^>]+>", " ", text or "")


def html_unescape(text: str) -> str:
    return (
        text.replace("&amp;", "&")
        .replace("&quot;", '"')
        .replace("&#39;", "'")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
    )
