# CAF Price Intelligence Lab

Este repositorio es un laboratorio del producto unico **CAF Price Intelligence**.

## Identidad

- Nombre actual: `caf-price-intel-lab-docpipe`
- Proyecto original: `document-pipeline-core`
- Rol: Prototipo con mejores resultados practicos hasta ahora; candidato fuerte para motor base.
- Madurez: Media

## Regla de trabajo

Este laboratorio NO se envia directo a produccion.

Se usa para comparar resultados, rescatar lo mejor y construir despues un producto unico:

```text
caf-price-intelligence
```

## Relacion con Odoo

La logica principal debe poder vivir fuera de Odoo.
Odoo debe conectarse mediante un modulo/conector, no absorber todo el laboratorio.

## Notas

Prioridad alta para evaluar extraccion documental, tablas, items y normalizacion.

## Flujo Git

- `main`: foto inicial/importada estable.
- `dev/lab-evaluation`: rama de trabajo y evaluacion.
- Nuevas mejoras: usar ramas `feature/...` o `fix/...`.
