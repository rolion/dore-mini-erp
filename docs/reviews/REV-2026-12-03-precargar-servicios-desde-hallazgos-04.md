# REV-2026-12-03-precargar-servicios-desde-hallazgos-04: Lecturas de servicios una a una y conteo optimista en la importación

**Status:** Open
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-01-precargar-servicios-desde-hallazgos.md (v2)
**Spec reference:** NFR del plan («una lectura de servicios por lote»)
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
`DiagnosisService._refs` consulta cada servicio por separado (hasta 100 por página); `bulk_create(ignore_conflicts=True)` puede contar como creada una fila insertada en paralelo por otra petición.

## Expected behavior
Lectura de servicios en lote y conteo igual a lo creado.

## Actual behavior
N consultas por página; conteo posiblemente alto con concurrencia.

## Evidence
`backend/modules/dentistry/application/diagnoses.py` (`_refs`, `import_rows`).
