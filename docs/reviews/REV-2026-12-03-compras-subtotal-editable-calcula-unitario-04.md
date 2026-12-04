# REV-2026-12-03-compras-subtotal-editable-calcula-unitario-04: El campo calculado no cambia cuando la cantidad pasa a inválida

**Status:** Closed (corregido y verificado en el Quality Gate ciclo 4, 2026-12-03)
**Severity:** Low
**Category:** SPECIFICATION
**Related plan:** docs/plans/PLAN-2026-11-28-compras-subtotal-editable-calcula-unitario.md (v1)
**Spec reference:** AC-05 («cantidad vacía/0 → no se calcula»); Edge cases («Cantidad 0 o inválida con subtotal escrito…»); UI-02
**Plan mode:** COMPLETO
**Suggested owner:** delivery-start (un cambio de Specification requiere aprobación del usuario)

## Description
Caso espejo de REV-02. Si el último campo editado fue el precio y la cantidad pasa a vacía, 0 o inválida, `lineSubtotal` devuelve `null`, `setDerived` no hace nada y el subtotal conserva el importe de la cantidad anterior. `total()` sí excluye la línea, así que la fila muestra un subtotal que el total no cuenta. Con unidades que no admiten fracciones pasa algo parecido: el cálculo usa `isValidQuantity` con fracciones permitidas, así que 1.5 cajas calcula un importe aunque la cantidad se marque inválida.

## Expected behavior
Por decidir: (a) vaciar el campo calculado cuando la cantidad no es válida, como en REV-02; o (b) mantener el comportamiento actual y dejar escrito en la Specification que el campo calculado no cambia. Hoy la Specification solo dice «no se calcula», y la prueba de AC-05 conserva a propósito el precio `16.0000` con cantidad 0 y ancla en el subtotal.

## Actual behavior
Cantidad 5, precio 16, subtotal `80.00`; la cantidad pasa a `0` y el subtotal sigue en `80.00` mientras el total muestra Bs 0.00. La línea no se puede guardar (cantidad inválida): solo afecta a lo que se ve.

## Evidence
`purchase-form.component.ts`, `watchLine`: la suscripción a `quantity.valueChanges` llama `this.setDerived(subtotal, lineSubtotal(value, unitPrice.value))` y `setDerived` hace `if (value === null) return;`. Sin prueba de componente de este caso. Inferido del código (Quality Gate ciclo 3); no reproducido en el navegador.

## Resolución
Decisión del usuario en el chat (2026-12-03): «Sí, vaciarlo». PLAN v2 cambia AC-05 y los edge cases ([Specification]). `watchLine` en `purchase-form.component.ts` pasa a `deriveSubtotal`/`deriveUnitPrice`: el campo calculado queda vacío si la cantidad no es válida según su control (incluye fracciones en unidades enteras) o si el campo escrito está vacío o es inválido; el campo escrito se conserva. Pruebas de componente añadidas (cantidad inválida con ancla en el precio, fracción en unidad entera, subtotal inválido) y ajustadas las de AC-05 y REV-06.
