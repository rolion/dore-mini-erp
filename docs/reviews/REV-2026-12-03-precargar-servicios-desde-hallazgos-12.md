# REV-2026-12-03-precargar-servicios-desde-hallazgos-12: Alertas del formulario del plan sin estilo tenue

**Status:** Resolved
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-01-precargar-servicios-desde-hallazgos.md (v3)
**Spec reference:** UI-02 / design-system §5 «Alerta tenue»
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
`treatment-plan-form.component.html` (tocado en este delta) mantiene `alert alert-success py-1` («Se precargaron n ítem(s)…») y `alert alert-info` («Hay cambios sin guardar»).

## Expected behavior
Patrón tenue `bg-*-subtle text-*-emphasis border-*-subtle` en las pantallas tocadas.

## Actual behavior
Fondos `rgb(84,202,104)` y `rgb(58,186,244)` con texto `rgb(33,37,41)`.

## Evidence
Quality Gate v4, captura del formulario a 1440 px en tema claro.

## Resolution
Corregido en v4: las alertas del formulario del plan usan el patrón tenue.
