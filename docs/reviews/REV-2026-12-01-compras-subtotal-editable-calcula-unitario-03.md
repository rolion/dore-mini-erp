# REV-2026-12-01-compras-subtotal-editable-calcula-unitario-03: Mensaje de precio fuera de rango obsoleto

**Status:** Closed (corregido y verificado en el Quality Gate ciclo 3, 2026-12-03)
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-11-28-compras-subtotal-editable-calcula-unitario.md (v1)
**Spec reference:** Edge cases (resultado fuera de rango; cantidad inválida), AC-05
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build (opcional)

## Description
Tras un error `overflow` en el precio unitario, si la persona cambia la cantidad o el subtotal a un valor inválido, `deriveUnitPrice` no entra a la rama de overflow y `setDerived(null)` no toca el campo. El error `overflow` queda en `unitPrice` y `lineError` sigue mostrando «El precio calculado excede el máximo permitido».

## Expected behavior
El mensaje de overflow desaparece, o no engaña, cuando la entrada deja de ser válida.

## Actual behavior
Mensaje desactualizado hasta que se escribe de nuevo un valor válido. El precio sigue vacío e inválido, así que el guardado sigue bloqueado: no hay riesgo de datos, es cosmético.

## Evidence
Lectura de `purchase-form.component.ts` (`deriveUnitPrice`, `lineError`); inferido del código, no reproducido en el navegador.

## Resolución
`deriveUnitPrice`: si el precio no se puede calcular por entrada inválida y el campo tenía el error `overflow`, se revalida el precio vacío y el aviso de «excede el máximo» desaparece (queda el error de precio requerido). Prueba de componente añadida.
