# Document Pipeline Core

Libreria Python desacoplada del framework para extraccion, normalizacion y validacion documental.

Estado actual:

- foco en Excel/CSV y primer MVP de PDF nativo
- pipeline determinista y configurable
- salida RAW JSON con trazabilidad
- capa preparada para IA futura
- estructura portable hacia Odoo Community 17/18

## Quickstart

```powershell
cd C:\Users\Cande\gestion-proyectos\prueba\document-pipeline-core
..\procurement-analytics\.venv\Scripts\python.exe -m pip install -e .[dev]
..\procurement-analytics\.venv\Scripts\python.exe -m docpipe.cli `
  --file .\examples\sample_procurement.csv
```

Para PDF nativo:

```powershell
cd C:\Users\Cande\gestion-proyectos\prueba\document-pipeline-core
$env:PYTHONPATH='src'
..\procurement-analytics\.venv\Scripts\python.exe -m docpipe.cli `
  --file .\ruta\documento.pdf `
  --engine pdf
```

## Objetivo del MVP

Resolver bien el contrato comun de extraccion documental:

1. lectura fisica del archivo
2. deteccion de regiones tabulares
3. extraccion y normalizacion configurable
4. salida estructurada con trazabilidad y validaciones

Documentacion tecnica:

- `docs/architecture.md`
- `docs/pdf_architecture.md`
- `docs/pdf_lab_plan.md`

Laboratorio:

- usuario: `http://127.0.0.1:8010/`
- admin / laboratorio: `http://127.0.0.1:8010/admin`
