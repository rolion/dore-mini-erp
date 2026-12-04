# REV-2026-12-04-adjuntar-radiografias-documentos-clinicos-08: El TASK no refleja el plan v2 ni el destino del enlace de atención

**Status:** Resolved — TASK cita v2; desviación 7 en `## Implementación`.
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-04-adjuntar-radiografias-documentos-clinicos.md (v2)
**Spec reference:** DDR pantalla 4
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
La sección `## Plan` del TASK citaba v1 y el enlace de atención a la galería filtrada no estaba documentado como desviación.

## Expected behavior
TASK con v2 y desviación explicada.

## Actual behavior
TASK citaba v1; desviación sin explicar.

## Evidence
Quality Gate 2 (HEAD `a799972e`): verificaciones automáticas OK (backend 2767 tests, frontend 2076/2076, lint, i18n, build, bandit, `npm audit --omit=dev` 0). Hallazgo por revisión del diff; ningún spec cubría el caso.
