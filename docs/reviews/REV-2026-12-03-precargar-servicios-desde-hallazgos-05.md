# REV-2026-12-03-precargar-servicios-desde-hallazgos-05: Lista de «Diagnóstico» no se apila en móvil y sus íconos no se ven en tema oscuro

**Status:** Resolved
**Severity:** Medium
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-01-precargar-servicios-desde-hallazgos.md (v2)
**Spec reference:** UI-06, AC-10; design-system §5 (tabla apilada en móvil, `inventory/components/_inventory-table.scss`) y §8
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
`diagnosis-list.component.ts` no tiene `styleUrl`: usa la clase `inventory-table` sin cargar `@use` de `inventory-table` (la referencia `treatment-plan-list.component.scss` sí lo hace).

## Expected behavior
Como la lista de referencia: filas apiladas con `data-label` bajo 768 px; botones editar/eliminar visibles en ambos temas.

## Actual behavior
A 375 px la página se ensancha a 609 px (tabla 554 px, recortada). En tema oscuro `.btn-tbl-edit` tiene fondo e ícono `rgb(150,162,180)`: los íconos desaparecen. Badges `bg-danger` con texto de bajo contraste.

## Evidence
Móvil: `{w:609, sw:609}` en `/dentistry/diagnoses` vs `{w:375, sw:375}` en `/treatment-plans` y `/patients`; elemento más ancho `TABLE.inventory-table sw=554`. Oscuro: estilos computados `btnBg = iconColor = rgb(150,162,180)`.

## Resolution
Corregido: `diagnosis-list.component.scss` carga `inventory-table` (tabla apilada en móvil) y `table-actions`; los botones usan `btn-tbl-edit btn-tbl-update` / `btn-tbl-toggle` como las listas de referencia. Specs 199 OK y lint limpio; no re-verificado en navegador.
