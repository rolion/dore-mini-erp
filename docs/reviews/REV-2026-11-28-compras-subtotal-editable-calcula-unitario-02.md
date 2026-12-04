# REV-2026-11-28-compras-subtotal-editable-calcula-unitario-02: Subtotal desactualizado cuando el precio escrito es inválido o incompleto

**Status:** Closed (corregido y verificado en el Quality Gate ciclo 3, 2026-12-03)
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-11-28-compras-subtotal-editable-calcula-unitario.md (v1)
**Spec reference:** AC-02, AC-05, UI-02
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
Cuando el precio unitario escrito es inválido o incompleto (p. ej. "1." o "1.55555"), `lineSubtotal` devuelve `null` y el subtotal conserva el valor calculado con el precio anterior. Antes del cambio, el subtotal informativo mostraba vacío (`—`) en ese caso.

## Expected behavior
El AC-05 solo define el caso simétrico (subtotal inválido -> unitario sin cambio), pero la regresión de comportamiento es visible: el campo derivado muestra un importe que ya no corresponde al precio escrito.

## Actual behavior
El subtotal queda obsoleto mientras el precio está inválido (el error en línea del precio sí aparece y la línea no se puede guardar, por lo que no hay corrupción de datos; el total sí usa solo líneas válidas).

## Evidence
- `purchase-form.component.ts` `watchLine`: `this.setDerived(subtotal, lineSubtotal(quantity.value, price));` con `setDerived` ignorando `null`.
- Sugerencia: aclarar en la Specification si es el comportamiento deseado o vaciar/invalidar el campo derivado.

## Resolución
Al escribir un precio vacío o inválido (p. ej. `1.` o `1.55555`), el subtotal se vacía en vez de conservar el valor previo (`watchLine`, `purchase-form.component.ts`). Prueba de componente añadida.
