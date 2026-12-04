# REV-2026-12-03-precargar-servicios-desde-hallazgos-13: El plan no recoge cambios posteriores a v3

**Status:** Resolved
**Severity:** Low
**Category:** PLAN
**Related plan:** docs/plans/PLAN-2026-12-01-precargar-servicios-desde-hallazgos.md (v3)
**Spec reference:** INV-15, API-02, UI-02, UI-08, UI-05
**Plan mode:** COMPLETO
**Suggested owner:** delivery-start

## Description
Tras v3 se cortó la especialidad a 150 (INV-15 editado sin changelog), API-02 sumó `basis`, UI-08 muestra botones y el detalle del plan se rediseñó, sin versión nueva del PLAN.

## Expected behavior
PLAN v3.1/v4 con esos puntos y su aprobación en el changelog.

## Actual behavior
El changelog termina en v3 y API-02 no menciona `basis`.

## Evidence
`git diff 0ead02c7..HEAD -- docs/plans` solo toca INV-15 y Out of scope.

## Resolution
Corregido: PLAN v4 recoge INV-15 (corte a 150), UI-08 (botones), UI-05 (detalle rediseñado) y UI-10, con su aprobación en el changelog; `basis` se retira junto con el respaldo por condición.
