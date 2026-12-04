# REV-2026-12-04-registrar-ejecucion-evolucion-tratamientos-06: Detalles menores de consistencia visual y accesibilidad

**Status:** Resolved
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-04-registrar-ejecucion-evolucion-tratamientos.md (v1)
**Spec reference:** design-system §5, §7; UI-08
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
Pequeñas diferencias con el resto de la ficha y el DDR.

## Expected behavior
Título de tarjeta igual a las vecinas, pestañas con flechas, badge «Borrador».

## Actual behavior
La tarjeta «Evolución clínica» usa `card-header` con borde y `h6`; pestañas sin navegación con flechas (Tab/Enter sí); falta el badge «Borrador».

## Evidence
Recorrido en navegador 1440/390 px.

## Resolution
La tarjeta de evolución usa `card shadow-sm border-0 mb-4` + `h5.card-title` como las vecinas; las pestañas tienen tabindex itinerante y flechas/Inicio/Fin; el título muestra el badge «Borrador» con sesión en borrador. Specs de teclado y badge.
