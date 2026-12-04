# REV-2026-12-03-compras-subtotal-editable-calcula-unitario-06: Subtotal escrito cerca del máximo puede dar un precio cuyo subtotal recalculado lo supera

**Status:** Closed (corregido y verificado en el Quality Gate ciclo 6, 2026-12-03)
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-11-28-compras-subtotal-editable-calcula-unitario.md (v2)
**Spec reference:** Edge case «Resultado fuera de rango (> límite): el campo calculado se marca inválido»; AC-01; H-03; criterio de REV-05 (tope por línea igual a `subtotal > MONEY_MAX` del servidor)
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
Con el ancla en el subtotal, `deriveUnitPrice` solo controla que el precio derivado no supere el máximo; no comprueba si cantidad × precio derivado, redondeado a centavos, supera `MONEY_MAX`. Con un subtotal escrito igual o muy cercano a 9999999999.99 y cantidades de 100 o más, el redondeo del precio a 4 decimales puede hacer que el subtotal que recalcula el servidor sea 10000000000.00.

## Expected behavior
Coherente con REV-05: si el subtotal que recalcularía el servidor con la cantidad y el precio derivado supera el máximo, la línea queda inválida con un aviso. Alternativa: documentar la excepción en la Specification (H-03).

## Actual behavior
Cantidad 100.384 y subtotal escrito 9999999999.99: precio derivado 99617468.9193 (válido), subtotal válido, guardado habilitado; `total()` excluye la línea pero la celda muestra 9999999999.99; el servidor calcula 10000000000.00 y responde 400 («El importe de la compra supera el máximo permitido.», `purchase.py:272-273`). No se guardan datos incorrectos; caso extremo en el límite.

## Evidence
Probe con node sobre `purchase-amounts.ts`: casos con cantidades 100.384, 100.800, 101.043, 101.114 y 101.247. Python `Decimal`: `100.384 × 99617468.9193 → 10000000000.00 > MONEY_MAX`. Código: `purchase-form.component.ts`, `deriveUnitPrice`. Quality Gate ciclo 5.

## Nota relacionada (sin REV)
El precio unitario escrito no tiene tope en el frontend (`isValidPrice`); el servidor rechaza un precio mayor que 9999999999.99. Ya pasaba en `main`; con 4 decimales aparece la franja 9999999999.9901–9999999999.9949 (cantidad 1) en la que el formulario es válido y el servidor responde 400.

## Resolución
Pedido por el usuario en el chat (2026-12-03). `deriveUnitPrice` en `purchase-form.component.ts`: si el precio derivado, ya redondeado a 4 decimales, hace que cantidad × precio supere el máximo (`subtotalExceedsMax`, misma regla que el servidor), el precio queda vacío con el error `overflow` y el aviso «El precio calculado excede el máximo permitido», como en REV-01; el subtotal escrito se conserva y el guardado se bloquea. Al corregir la cantidad o el subtotal se recalcula. Pruebas unitaria y de componente añadidas (100.384 × 9999999999.99). La nota sobre el precio escrito sin tope no se toca (fuera del alcance pedido).
