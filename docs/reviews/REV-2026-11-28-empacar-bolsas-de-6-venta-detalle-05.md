# REV-2026-11-28-empacar-bolsas-de-6-venta-detalle-05: Botón «Recalcular costo» con `btn-outline-primary` (no está en la tabla de botones) y etiqueta «Costo» ambigua en la tabla de ingredientes

**Status:** Resolved (pendiente de verificación en Quality Gate ciclo 6)
**Severity:** Low
**Category:** DESIGN
**Related plan:** docs/plans/PLAN-2026-11-27-empacar-bolsas-de-6-venta-detalle.md (v3)
**Spec reference:** docs/design/design-system.md sección 3 «Botones», sección 5 «Detalle con etapas y cifras clave» («Sin datos repetidos entre bloques»), sección 8
**Plan mode:** COMPLETO
**Suggested owner:** delivery-start

## Description
(1) La tabla de botones define principal (`btn-primary`), secundaria/cancelar (`btn-light`) y de estado (`btn-warning`); `btn-outline-primary` para una acción secundaria no está documentada (sí se usa en agenda). Ya hay otra acción principal (`btn-primary`) en el mismo grupo. (2) La nueva fila de pie y la tarjeta móvil se rotulan «Costo» (`PRODUCTION.ORDERS.INGREDIENTS_COST`), mientras que el KPI del lote se llama «Costo del lote» y repite la misma cifra (`order.costTotal`) en la misma pantalla; el DDR/ sistema de diseño pide evitar cifras repetidas. (3) Sin DDR ni nota de diseño para esta pieza (ver REV-01).

## Expected behavior
Usar la clase documentada (o documentar la variante) y un rótulo distinto («Costo de insumos») sin repetir el KPI, o dejarlo registrado en el DDR.

## Actual behavior
Ver arriba. Revisión visual en navegador: **no verificada** por este revisor (no se levantaron servidores); tampoco el tema oscuro.

## Evidence
- `order-detail.component.html`: `class="btn btn-outline-primary" ... data-testid="recost"`; `<tfoot>` con `colspan="5"`+`colspan="2"` y `data-testid="ingredients-cost"`.
- es.json: `"INGREDIENTS_COST": "Costo"`; `docs/design/design-system.md` líneas 91-100.
