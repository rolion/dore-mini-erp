# REV-2026-11-28-empacar-bolsas-de-6-venta-detalle-02: `recost` registra la entrada del lote contra un saldo que ya pudo bajar por empaques (promedio ponderado distorsionado)

**Status:** Resolved (pendiente de verificación en Quality Gate ciclo 6)
**Severity:** Medium
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-11-27-empacar-bolsas-de-6-venta-detalle.md (v3)
**Spec reference:** INV-07 (costo); comportamiento nuevo de `recost` (fuera del PLAN, ver REV-01)
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
`ProductionOrders.recost` llama `costs.cost_entry(order, order.actual_output, total, now)` cuando `order.cost_total is None`. `cost_receipt` (`costing/application/cost_use_cases.py`, `CostReceipt.execute`) asume que `stock.totals` «ya incluye la entrada de esta recepción» y calcula `previous = balance - quantity` y `weighted_average(previous, promedio, quantity, unit_cost)`. En el flujo normal (`refrigerate`) la entrada y el costo se registran juntos; en `recost` el costo se registra después, cuando el saldo del cuñapé ya bajó por empaques (y por otros documentos).

## Expected behavior
El promedio del producto a granel debe ponderarse con el saldo previo real al momento de la recepción del lote, o el recálculo debe documentar/limitar su efecto (p. ej. no actualizar el promedio, o hacerlo solo si el lote sigue intacto).

## Actual behavior
Con saldo previo del cuñapé de otros lotes = 100 a 2.00 y un lote de 118 recalculado después de empacar 36 (saldo actual 182), `previous = 182 - 118 = 64` en lugar de 100: el promedio nuevo pesa mal (y con `previous <= 0` queda igual al costo del lote, ignorando el stock previo). Los eventos además se fechan con `now`, no con la entrada original. No reproducido con una prueba (análisis por lectura de código); las pruebas existentes (`OrderRecostApiTests`) solo cubren un lote único sin otro stock del producto a granel.

## Evidence
- `backend/modules/production/application/orders.py:224-253` (`recost`, línea `self.costs.cost_entry(order, order.actual_output, total, now)`).
- `backend/modules/costing/application/cost_use_cases.py` (`CostReceipt.execute`: `balances = self.stock.totals(product_ids)  # ya incluyen la entrada de esta recepción`; `previous = balances.get(product_id, ZERO) - quantity`).
- `backend/modules/costing/domain/cost.py:25-34` (`weighted_average`).
- `backend/modules/production/tests/test_packing_api.py::OrderRecostApiTests`: un solo lote, sin otro saldo previo.
