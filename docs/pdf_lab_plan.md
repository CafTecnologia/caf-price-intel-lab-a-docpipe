# Laboratorio comparativo PDF

## Objetivo

Comparar politicas de extraccion sobre el mismo PDF para decidir si vale la pena aumentar el uso de IA o si la diferencia frente a logica deterministica es marginal.

## Politicas

### 0. auto_quality

- corre primero `deterministic_focused`
- evalua el resultado con reglas de calidad
- si el resultado es suficientemente bueno, entrega ese mismo
- si hay fallas moderadas, escala a `ai_measured`
- si la calidad es pobre, escala a `ai_aggressive`
- desde laboratorio el usuario puede volver a reevaluar manualmente

### 1. deterministic_baseline

- escanea todas las paginas
- sin foco semantico
- sirve como linea base de costo/tiempo y ruido

### 2. deterministic_focused

- usa deteccion de secciones para concentrarse en paginas candidatas
- es la politica recomendada actual
- busca reducir tiempo y falsos positivos

### 3. ai_measured

- reservada para una futura activacion con proveedor real
- la IA deberia intervenir solo en:
  - priorizacion de secciones/paginas
  - desempate de tablas candidatas
  - casos ambiguos
- no debe leer el PDF completo ni extraer libremente

### 4. ai_aggressive

- reservada para una futura activacion intensiva
- la IA deberia intervenir en:
  - seleccion de secciones
  - ranking de tablas
  - clasificacion de filas
  - union de bloques
- aun asi, todo dato aceptado debe tener evidencia trazable en el PDF

## Metricas

Cada corrida debe comparar al menos:

- `processing_seconds`
- `pages_scanned`
- `raw_table_candidates`
- `merged_table_candidates`
- `entities_extracted`
- `usable_full_entities`
- `usable_partial_entities`
- `warnings_count`
- `overall_status`

## Regla de decision

Si dos politicas producen resultados muy cercanos en:

- recall de items
- precision de columnas economicas
- warnings
- tiempo aceptable

entonces conviene privilegiar la politica mas simple y mas deterministica.

Solo vale subir el uso de IA si:

- mejora claramente la calidad
- reduce ambiguedad estructural real
- mantiene trazabilidad
- no introduce riesgo de invencion

## Comando

```powershell
cd C:\Users\Cande\gestion-proyectos\prueba\document-pipeline-core
$env:PYTHONPATH='src'
..\procurement-analytics\.venv\Scripts\python.exe .\scripts\eval_pdf_lab.py .\test-sandbox\E-SECTOR-real.pdf --json
```
