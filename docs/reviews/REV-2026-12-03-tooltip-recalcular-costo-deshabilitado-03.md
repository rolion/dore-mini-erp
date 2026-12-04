# REV-2026-12-03-tooltip-recalcular-costo-deshabilitado-03: Patrón «botón deshabilitado con tooltip» sin documentar

**Status:** Closed
**Severity:** Low
**Category:** DESIGN
**Related plan:** docs/plans/PLAN-2026-11-28-tooltip-recalcular-costo-deshabilitado.md (v1)
**Spec reference:** UI-01
**Plan mode:** COMPLETO
**Suggested owner:** delivery-start

## Description
`design-system.md:184` pide que la acción **primaria** deshabilitada muestre el motivo en texto visible, y `:224` pide además un enlace para resolver el bloqueo. Aquí la acción es secundaria (`btn-light`) y el usuario pidió explícitamente un tooltip, así que no es una desviación injustificada. Pero el design system no cubría este patrón.

## Expected behavior
Documentar el patrón en el design system.

## Actual behavior
No había sección de tooltips.

## Evidence
`docs/design/design-system.md:184`, `:224`; el TASK lo reconocía como deuda.

## Resolution
Se documentó «Acción secundaria bloqueada con tooltip» en la plantilla «Detalle con etapas y cifras clave» de `design-system.md`: cuándo usarlo, el marcado accesible y que la acción primaria sigue con el motivo en texto visible. No hace falta cambiar la Specification. El enlace para resolver el bloqueo quedó fuera de alcance («asistente para habilitar Costeo», en *Out of scope*).
