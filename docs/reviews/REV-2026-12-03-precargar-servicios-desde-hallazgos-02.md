# REV-2026-12-03-precargar-servicios-desde-hallazgos-02: Estados de `diagnosis-list` con poca cobertura de specs

**Status:** Open
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-01-precargar-servicios-desde-hallazgos.md (v2)
**Spec reference:** AC-10 aplicado a UI-06/07; DDR catálogo «Estados»
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
La spec cubre lista con filtros, borrado e importación; no cubre error con «Reintentar», vacío con/sin filtros, alta/edición desde la lista, error al borrar ni error de archivo del servidor.

## Expected behavior
Specs para cargando, vacío, error y éxito.

## Actual behavior
74.5% sentencias / 50% ramas en `diagnosis-list.component.ts`.

## Evidence
Reporte de cobertura de Karma (`npm test -- --code-coverage`).
