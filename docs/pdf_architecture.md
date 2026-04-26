# Submodulo PDF nativo

## Objetivo

Extraer items de contratacion estatal colombiana desde PDFs nativos sin romper el modulo Excel ya estable.

El objetivo funcional es el mismo del extractor Excel:

- mismo contrato RAW final
- mismas clasificaciones `usable_full`, `usable_partial`, `not_usable`
- misma trazabilidad
- misma politica: no inventar datos

## Arquitectura

La implementacion vive en `src/docpipe/pdf/` y se divide asi:

- `readers/native_reader.py`
  - carga metadata, texto, bloques y palabras por pagina con `PyMuPDF` y `pypdf`
- `layout/page_layout.py`
  - detecta tablas candidatas con `pdfplumber`
- `detection/section_detector.py`
  - detecta secciones semanticas frecuentes en contratacion colombiana
- `detection/table_ranker.py`
  - puntua tablas candidatas
- `reconstruction/table_reconstructor.py`
  - reconstruye tablas sinteticas y une continuaciones multipagina
- `extraction/linker.py`
  - enriquece trazabilidad PDF y une entidades complementarias cuando aplica
- `pdf_pipeline.py`
  - orquesta el flujo completo y reutiliza la logica estable de deteccion y extraccion del modulo Excel
- `result_serializer.py`
  - homologa la salida al contrato comun del sistema

## Flujo

1. leer PDF nativo
2. extraer bloques, palabras y metadata por pagina
3. detectar secciones candidatas
4. detectar tablas candidatas
5. unir tablas multipagina si repiten encabezado y contexto
6. convertir cada tabla candidata a una hoja sintetica temporal
7. reutilizar la deteccion de regiones y la extraccion estable del modulo Excel
8. serializar el RAW homologado

## Salida

El payload mantiene las claves comunes del sistema:

- `document_type`
- `file_name`
- `file_metadata`
- `processing_summary`
- `acceptance_summary`
- `extracted_entities`
- `structured_rows`
- `global_warnings`
- `processing_log`
- `ai_trace`

Adiciones especificas del modulo PDF:

- `pages`
- `sections`
- `sheets: []` como compatibilidad hacia consumidores existentes

## Limitaciones actuales

- no soporta OCR ni PDFs escaneados
- el detector de tablas depende principalmente de tablas con geometria clara
- la union tecnica/economica hoy esta limitada a anclas confiables como item o descripcion fuerte
- la vista de usuario aun no expone PDF; por ahora vive solo en `/admin`

## Comandos utiles

CLI:

```powershell
cd C:\Users\Cande\gestion-proyectos\prueba\document-pipeline-core
$env:PYTHONPATH='src'
..\procurement-analytics\.venv\Scripts\python.exe -m docpipe.cli --file .\ruta\documento.pdf
```

Batch:

```powershell
cd C:\Users\Cande\gestion-proyectos\prueba\document-pipeline-core
$env:PYTHONPATH='src'
..\procurement-analytics\.venv\Scripts\python.exe .\scripts\eval_pdf_batch.py .\carpeta_con_pdfs --json
```
