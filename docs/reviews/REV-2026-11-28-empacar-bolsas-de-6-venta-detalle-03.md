# REV-2026-11-28-empacar-bolsas-de-6-venta-detalle-03: La regla «¿se puede recalcular?» vive en la vista y duplica la del caso de uso, con una consulta de empaques repetida

**Status:** Resolved (pendiente de verificación en Quality Gate ciclo 6)
**Severity:** Low
**Category:** ARCHITECTURE
**Related plan:** docs/plans/PLAN-2026-11-27-empacar-bolsas-de-6-venta-detalle.md (v3)
**Spec reference:** CLAUDE.md «Los serializers validan forma y tipos» / ddd.md (lógica de negocio fuera de vistas)
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
`_can_recost` (order_views.py) decide con reglas de negocio (estados `REFRIGERATING/READY_TO_PACK`, `cost_total is None`, algún empaque sin costo, Costeo activo) y consulta `DjangoPackingRepository` directamente; la misma regla (estados válidos) está en `ProductionOrders.recost` y en `ProductionOrder.record_cost`. `_packing(...)` ya lista los empaques de la orden, por lo que el detalle los consulta dos veces (más `is_active()`: módulo + valoración).

## Expected behavior
La disponibilidad de la acción debería calcularse en el caso de uso/dominio (una sola fuente de la regla) y reutilizar la lista de empaques ya leída.

## Actual behavior
Regla duplicada en vista y caso de uso; patrón análogo al ya señalado como Low en el TASK (`_packing` arma datos en la vista). Sin N+1 entre órdenes: `can_recost`, `ingredient_costs` y `packing` solo se calculan con `detail=True` (una orden), la lista no los calcula.

## Evidence
- `backend/modules/production/api/order_views.py`: `_can_recost` (líneas ~122-129), uso en `_serialize` (`can_recost = _can_recost(company_id, orders) if detail else {}`, `line_costs = {...} if detail else {}`).
- `backend/modules/production/application/orders.py:231-233` (misma comprobación de estado).
