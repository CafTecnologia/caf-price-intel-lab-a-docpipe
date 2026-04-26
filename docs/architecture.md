# Arquitectura del modulo Excel

## 1. Arquitectura propuesta

Se usa una arquitectura por capas y pipeline.

- `core`: contratos, modelos de dominio, configuracion, errores y utilidades puras.
- `excel`: adapters y logica especifica del tipo documental Excel/CSV/XLS.
- `normalization`: motor de reglas declarativas.
- `validation`: validadores de campo y entidad.
- `ai`: interfaz desacoplada para resolucion asistida futura.
- `application`: orquestacion del pipeline y serializacion RAW.
- `odoo`: contratos y helpers de integracion futura, sin dependencias de Odoo.

Principio: el dominio no conoce ni `openpyxl`, ni Odoo, ni proveedores IA concretos.

## 2. Estructura de carpetas

```text
document-pipeline-core/
  config/
    excel_items.rules.json
  docs/
    architecture.md
  examples/
    run_excel_pipeline.py
    sample_procurement.csv
  src/docpipe/
    __init__.py
    __main__.py
    cli.py
    application/
      excel_pipeline.py
      result_serializer.py
    ai/
      contracts.py
      service.py
    core/
      config.py
      exceptions.py
      interfaces.py
      logging.py
      models.py
      utils.py
    excel/
      detection/
        sheet_selector.py
        table_detector.py
      extraction/
        entity_extractor.py
        header_mapper.py
      readers/
        csv_reader.py
        factory.py
        openpyxl_reader.py
        xlrd_reader.py
    normalization/
      rules.py
    odoo/
      bridge.py
      contracts.py
    validation/
      validators.py
  tests/
    integration/
      test_excel_pipeline_end_to_end.py
    unit/
      test_ai_service.py
      test_header_mapping.py
      test_normalization_rules.py
      test_serialization.py
      test_validation.py
```

## 3. Responsabilidad de cada archivo

- `application/excel_pipeline.py`: orquestador principal del proceso.
- `application/result_serializer.py`: transforma el resultado de dominio a RAW JSON.
- `core/config.py`: carga y valida configuracion declarativa JSON y YAML opcional.
- `core/models.py`: DTOs y estructuras del dominio con trazabilidad.
- `core/interfaces.py`: protocolos del sistema para readers y pipeline.
- `core/logging.py`: logger con eventos coleccionables para debug.
- `excel/readers/*`: lectura fisica desacoplada por formato.
- `excel/detection/sheet_selector.py`: decide que hojas procesar o descartar.
- `excel/detection/table_detector.py`: localiza regiones tabulares.
- `excel/extraction/header_mapper.py`: resuelve columnas logicas contra encabezados reales.
- `excel/extraction/entity_extractor.py`: convierte filas a entidades trazables.
- `normalization/rules.py`: motor de transformaciones configurables.
- `validation/validators.py`: validacion por campos, tipos y duplicados.
- `ai/contracts.py`: contrato de proveedor IA.
- `ai/service.py`: capa opcional para solicitar resoluciones asistidas.
- `odoo/contracts.py`: DTOs de frontera pensados para persistencia e integracion.
- `odoo/bridge.py`: builder de payloads hacia modelos Odoo futuros.

## 4. Flujo completo del pipeline

1. Ingesta del archivo.
2. Seleccion del reader por extension.
3. Lectura estructural del workbook.
4. Seleccion de hojas relevantes.
5. Deteccion de regiones tabulares por heuristicas.
6. Mapeo de encabezados a campos logicos.
7. Extraccion fila por fila con trazabilidad.
8. Normalizacion declarativa por campo.
9. Validacion por campo y por entidad.
10. Anotacion de duplicados.
11. Serializacion a RAW JSON.
12. Registro de eventos y advertencias.
13. Punto opcional de resolucion IA si faltan columnas o la confianza es baja.

## 5. Esquema de configuracion de reglas

La configuracion vive fuera del core y es versionable.

```json
{
  "version": "1.0",
  "sheet_selection": {
    "exclude_patterns": ["resumen", "instrucciones"],
    "min_non_empty_rows": 2
  },
  "ai_assist": {
    "enabled": false,
    "enable_header_resolution": false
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
          "aliases": ["descripcion", "detalle", "item", "concepto"],
          "required": true,
          "rules": [
            {"name": "trim"},
            {"name": "collapse_whitespace"},
            {"name": "uppercase"}
          ],
          "validators": [
            {"name": "required"},
            {"name": "non_empty"}
          ]
        }
      }
    }
  ]
}
```

## 6. Diseno de la abstraccion para IA

Contrato:

- `AIProvider`: interfaz base sin acoplamiento al vendor.
- `AIResolutionRequest`: describe el problema, contexto y candidatos.
- `AIResolutionResponse`: devuelve sugerencias, confianza y metadata.
- `InferenceService`: decide si invocar o no al proveedor.

Casos previstos:

- resolver encabezados ambiguos
- clasificar regiones dudosas
- sugerir correspondencias semanticas
- enriquecer warnings cuando la heuristica no alcanza

## 7. Estrategia de desacople respecto a DeepSeek, OpenAI y otros

- el core solo depende de `AIProvider`
- cada proveedor futuro vive como adapter plugin
- las credenciales y parametros quedan fuera del dominio
- el pipeline solo ve request/response canonicos
- la salida deja `resolution_metadata.mode` como `deterministic` o `ai_assisted`

Recomendacion: futuros adapters como `OpenAIProvider`, `DeepSeekProvider`, `ClaudeProvider` deben vivir fuera de `core`, idealmente en `infra` o en paquetes opcionales.

## 8. Estrategia de portabilidad a Odoo Community 17/18

Mantener tres fronteras claras:

- ingreso del archivo: Odoo sube binario y el core recibe una ruta temporal o stream persistido
- procesamiento: Odoo invoca servicios puros de Python sin logica ORM dentro del core
- persistencia: Odoo guarda JSON RAW, logs y trazabilidad en sus modelos

Compatibilidad futura prevista:

- parametros del pipeline mapeables a `ir.config_parameter`
- ejecucion manual desde wizard o boton
- ejecucion batch via cron o cola
- persistencia de RAW en un modelo tipo `document.extraction.run`
- attachment original en `ir.attachment`

## 9. Que parte es core portable, infraestructura e integracion Odoo

- Core portable: `core`, `normalization`, `validation`, `application`, partes de `excel/extraction` y `excel/detection`.
- Infraestructura: `excel/readers`, futuros adapters IA reales, CLI, persistencia externa.
- Integracion Odoo: `odoo/contracts.py`, `odoo/bridge.py` y el futuro modulo ORM que llame al core.

## 10. Esquema de salida RAW JSON

Campos principales:

- `document_type`
- `file_name`
- `file_metadata`
- `processing_summary`
- `sheets`
- `extracted_entities`
- `global_warnings`
- `processing_log`
- `acceptance_summary`

Cada entidad incluye:

- `entity_type`
- `entity_index`
- `source`
- `raw_data`
- `normalized_data`
- `applied_rules`
- `classification`
- `acceptance`
- `validation`
- `resolution_metadata`

Clasificacion operativa:

- `usable_full`: tiene descripcion y al menos un valor economico identificable.
- `usable_partial`: tiene descripcion pero no se encontro valor economico identificable.
- `not_usable`: no tiene descripcion suficiente para trabajar o el bloque es ruido.

## 11. Estrategia de validacion

- validadores declarativos por campo
- chequeos de obligatorios
- chequeos de tipo
- duplicados por `dedupe_key`
- warnings de baja confianza
- warnings de region vacia o hoja irrelevante
- posibilidad de agregar validadores custom sin tocar el pipeline

## 12. Estrategia de logs y debugging

- eventos estructurados por etapa
- contexto minimo siempre presente: archivo, hoja, fila, region, entidad
- diferenciacion entre `info`, `warning` y `error`
- inclusion de razones de descarte
- inclusion de puntos donde podria entrar IA

## 13. Evaluacion de herramientas open source candidatas

### `openpyxl`

- Problema que resuelve: lectura robusta de `.xlsx`, merged cells y estructura de celdas.
- Ventajas: madura, ampliamente usada, Python nativo, buena trazabilidad de celda, integra bien con tests.
- Desventajas: no cubre `.xls`, puede ser pesada en archivos enormes.
- Riesgos: usarla fuera de un adapter.
- Recomendacion: usar.
- Encaje: `excel/readers/openpyxl_reader.py`.
- Capa: infraestructura.

### `csv` del stdlib

- Problema que resuelve: soporte local y simple para `.csv`.
- Ventajas: cero dependencias, control total, debugging trivial.
- Desventajas: sin metadata rica como workbook.
- Riesgos: deteccion de encoding imperfecta.
- Recomendacion: usar.
- Encaje: `excel/readers/csv_reader.py`.
- Capa: infraestructura.

### `xlrd`

- Problema que resuelve: lectura de `.xls` legados.
- Ventajas: cubre un formato que sigue apareciendo en entornos administrativos.
- Desventajas: dependencia extra, soporte historicamente mas limitado que `.xlsx`, menor ergonomia.
- Riesgos: quedar obligados a mantener compatibilidad con archivos muy viejos.
- Recomendacion: usar opcionalmente como plugin/adaptador.
- Encaje: `excel/readers/xlrd_reader.py`.
- Capa: infraestructura opcional.

### `pandas`

- Problema que resolveria: carga tabular rapida.
- Ventajas: alto nivel y ecosistema amplio.
- Desventajas: abstrae demasiado la celda, dificulta trazabilidad fina, mezcla lectura y transformacion.
- Riesgos: perder control del origen exacto por celda y sobredimensionar el core.
- Recomendacion: no usar en el core de este MVP.
- Encaje: ninguno en el nucleo.
- Capa: no recomendada.

### `rapidfuzz`

- Problema que resolveria: matching difuso avanzado de encabezados.
- Ventajas: rapido, flexible, util para encabezados inconsistentes.
- Desventajas: puede introducir matches menos explicables.
- Riesgos: decisiones opacas si se usa como heuristica principal.
- Recomendacion: usar opcionalmente mas adelante como adapter del `header_mapper`, no ahora como dependencia obligatoria.
- Encaje: futura mejora en `excel/extraction/header_mapper.py`.
- Capa: plugin opcional.

### `pydantic`

- Problema que resolveria: validacion tipada de configuracion.
- Ventajas: muy buena ergonomia.
- Desventajas: dependencia adicional innecesaria para este MVP.
- Riesgos: acoplar el esquema a una libreria externa sin ganar funcionalidad critica.
- Recomendacion: no usar por ahora.
- Encaje: opcional en una futura capa de API, no en el core.
- Capa: no recomendada en esta etapa.

### `cerberus` o `jsonschema`

- Problema que resolverian: validar archivos de configuracion.
- Ventajas: validacion declarativa de schemas.
- Desventajas: dependencia adicional y poco valor inicial frente a validacion manual acotada.
- Riesgos: complejidad adicional en errores y mantenimiento.
- Recomendacion: no usar por ahora.
- Encaje: opcional en `core/config.py` si las reglas crecen mucho.
- Capa: plugin opcional futuro.

### `pytest`

- Problema que resuelve: testing.
- Ventajas: maduro, claro, gran DX, facil para fixtures y parametrizacion.
- Desventajas: ninguna relevante.
- Riesgos: bajos.
- Recomendacion: usar.
- Encaje: `tests/`.
- Capa: desarrollo.

## 14. Recomendacion concreta para esta etapa

Usar ahora:

- `openpyxl`
- `csv` stdlib
- `pytest`

Usar opcionalmente luego:

- `xlrd`
- `rapidfuzz`
- `PyYAML`

No usar ahora:

- `pandas`
- plataformas completas ETL
- librerias de IA como dependencia del core

## 15. Plan de pruebas

- unit tests de reglas
- unit tests de mapeo de encabezados
- unit tests de validacion
- unit tests de serializacion RAW
- unit tests de abstraccion IA con provider fake
- integracion end-to-end con workbook generado en memoria
- integracion con CSV real simple
- integracion con tabla parcial sin valor economico
- integracion con ruido documental no usable
- pruebas de filas total/subtotal
- pruebas de duplicados

## 16. Implementacion inicial funcional

Incluida en `src/docpipe/` con CLI y pruebas.

## 17. Ejemplos de uso

- `python -m docpipe.cli --file examples/sample_procurement.csv --config config/excel_items.rules.json`
- `python examples/run_excel_pipeline.py`

## 18. Proximos pasos recomendados dentro del modulo Excel

1. Agregar soporte real de `.xls` instalando el extra `.[xls]`.
2. Incorporar matching difuso opcional controlado por feature flag.
3. Afinar deteccion de multiples tablas por hoja con archivos reales.
4. Versionar reglas por cliente, entidad o plantilla.
5. Agregar perfilado de performance y streaming para archivos grandes.
