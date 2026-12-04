# REV-2026-12-03-tooltip-recalcular-costo-deshabilitado-01: El motivo accesible está en un span sin rol

**Status:** Closed
**Severity:** Medium
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-11-28-tooltip-recalcular-costo-deshabilitado.md (v1)
**Spec reference:** AC-07, UI-01
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
El `aria-label` con el motivo estaba en un `<span tabindex="0">` sin `role` (`order-detail.component.html:35`). En ARIA 1.2 un `span` tiene rol genérico, y ese rol no admite nombre accesible: varios lectores de pantalla lo ignoran. El `<button disabled>` no tenía `aria-describedby` ni `aria-label`.

## Expected behavior
El control expone el motivo de forma accesible (AC-07).

## Actual behavior
El motivo solo estaba en un `aria-label` de un elemento genérico; la prueba Karma solo verificaba que el atributo existiera.

## Evidence
`<span class="d-inline-block" tabindex="0" [ngbTooltip]="recostTooltip" ... [attr.aria-label]="...">` (Quality Gate del 2026-12-03).

## Resolution
El `span` es ahora el control accesible: `role="button"` y `aria-disabled="true"`, y conserva `tabindex="0"` y `aria-label` («acción. motivo»). El botón interno queda `aria-hidden="true"`. La prueba Karma verifica el rol, el estado y `aria-hidden`.
