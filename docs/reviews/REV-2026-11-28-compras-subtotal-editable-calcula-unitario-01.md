# REV-2026-11-28-compras-subtotal-editable-calcula-unitario-01: Subtotal fuera de rango no marca inválido el precio calculado

**Status:** Closed (corregido y verificado en el Quality Gate ciclo 2, 2026-12-01)
**Severity:** Medium
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-11-28-compras-subtotal-editable-calcula-unitario.md (v1)
**Spec reference:** Edge cases: "Resultado fuera de rango (> límite): el campo calculado se marca inválido."; AC-05
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
`unitPriceFromSubtotal` devuelve `null` cuando el precio resultante supera el máximo (9 999 999 999.99), y `setDerived` ignora `null` sin tocar el control. El precio unitario queda con el valor anterior, que sigue siendo válido.

## Expected behavior
Según la Specification, el campo calculado (precio unitario) debe quedar marcado inválido cuando el resultado excede el límite, de modo que la línea no pueda guardarse con un precio que no corresponde al subtotal escrito.

## Actual behavior
Ejemplo: cantidad 0.001 y subtotal 9999999999.99 (válido, 2 decimales) -> el precio no se recalcula, conserva el valor previo (p. ej. 16.0000) sin error visible. El formulario es válido y se puede guardar con un precio incoherente con el subtotal mostrado. La prueba unitaria solo cubre que la función devuelve `null`; no hay prueba de componente de este caso.

## Evidence
- `purchase-form.component.ts` `watchLine`/`setDerived`: `if (value === null) return;`
- `purchase-amounts.ts` `unitPriceFromSubtotal`: `if (price > MONEY_MAX_CENTS * 100n) return null;` (indistinguible de los demás `null`).
- `purchase-amounts.spec.ts`: `expect(unitPriceFromSubtotal('0.001', '9999999999.99')).toBeNull();` sin prueba de componente.


## Resolución
`deriveUnitPrice` en `purchase-form.component.ts`: con cantidad y subtotal válidos y resultado fuera de rango, el precio unitario queda vacío con error `overflow` (mensaje propio es/en/pt) y el formulario no se puede guardar; al corregir la cantidad o el subtotal se recalcula. Prueba de componente añadida.
