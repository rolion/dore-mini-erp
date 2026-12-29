# REV-2026-12-03-tooltip-recalcular-costo-deshabilitado-04: Un clic o toque abre y cierra el tooltip a la vez

**Status:** Closed
**Severity:** Medium
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-11-28-tooltip-recalcular-costo-deshabilitado.md (v1)
**Spec reference:** AC-07 («se abre con hover, foco y clic»)
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
Hallazgo de la revisión visual que el Quality Gate no pudo hacer. Con `triggers="hover focus click"`, un clic o toque sobre el contenedor primero le da foco, y `focusin` abre el tooltip. Después el `click` lo alterna y lo cierra. En pantallas táctiles el tooltip nunca llega a verse.

## Expected behavior
Un clic o toque deja el tooltip abierto (AC-07).

## Actual behavior
Tras el clic, el contenedor queda enfocado y sin tooltip.

## Evidence
Navegador integrado, `localhost:4207`, orden con lote sin costo y Costeo deshabilitado. Se dispararon los eventos en orden y se comprobó si existe `ngb-tooltip-window`:
```
{ "afterBlur": false, "afterFocusin": true, "afterClick": false, "afterMouseenter": true }
```
Un clic real dejó `document.activeElement === contenedor` sin tooltip.

## Resolution
Ahora `triggers="hover focus"`. El clic o toque enfoca el contenedor (`tabindex="0"`) y eso abre el tooltip; perder el foco lo cierra. Nueva prueba Karma: `focusin` y luego `click` dejan el tooltip visible. No cambia la Specification: el clic sigue abriendo el tooltip.
