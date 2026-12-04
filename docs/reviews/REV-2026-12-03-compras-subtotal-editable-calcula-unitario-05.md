# REV-2026-12-03-compras-subtotal-editable-calcula-unitario-05: Subtotal calculado desde el precio que supera el máximo no se marca inválido

**Status:** Closed (corregido y verificado en el Quality Gate ciclo 5, 2026-12-03)
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-11-28-compras-subtotal-editable-calcula-unitario.md (v2)
**Spec reference:** Edge cases («Resultado fuera de rango (> límite): el campo calculado se marca inválido.»); AC-02
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
`deriveSubtotal` usa `lineSubtotal`, que no tiene tope, y ni `subtotalRule` ni `priceRule` validan el máximo (9 999 999 999.99). REV-01 resolvió el caso subtotal → precio, pero no el inverso, precio → subtotal.

## Expected behavior
Si cantidad × precio supera el máximo, el subtotal calculado queda inválido con un aviso y la línea no se puede guardar, igual que el precio en REV-01.

## Actual behavior
Inferido del código, no reproducido en el navegador: con cantidad 2 y precio 9999999999.99 el subtotal muestra `19999999999.98`, el formulario queda válido y se puede enviar. El servidor responde 400 («El importe de la compra supera el máximo permitido.», `purchase.py:272`), así que no se guardan datos incorrectos: falta solo la validación local. En `main` ya pasaba lo mismo con el subtotal de solo lectura.

## Evidence
`purchase-amounts.ts` (`subtotalCents`/`lineSubtotal` sin comparar con `MONEY_MAX_CENTS`); `purchase-form.component.ts` (`deriveSubtotal`); `backend/modules/purchases/domain/purchase.py:270-273`. Quality Gate ciclo 4.

## Resolución
Decisión del usuario en el chat (2026-12-03): validar solo por línea (no el total de la compra). El máximo 9 999 999 999.99 está permitido; se rechaza cualquier importe mayor, como `subtotal > MONEY_MAX` en el servidor. `purchase-amounts.ts`: `subtotalCents`/`lineSubtotal` devuelven `null` por encima del máximo (la línea no suma al total), `subtotalExceedsMax`, `exceedsMoneyMax` e `isValidSubtotal` con tope. `purchase-form.component.ts`: `deriveSubtotal` deja el subtotal vacío y con error `overflow` (aviso propio) si cantidad × precio supera el máximo; `subtotalRule` rechaza un subtotal escrito mayor al máximo (`subtotalMax`, aviso con el máximo) y no se deriva precio de él. Claves i18n es/en/pt. Pruebas unitarias y de componente añadidas. Sin cambios de backend ni de Specification (el edge case «fuera de rango» ya lo pedía).
