# REV-2026-11-28-empacar-bolsas-de-6-venta-detalle-04: «Recalcular costo» omite en silencio los empaques sin costo y su error 409 no se traduce a en/pt; el botón sigue visible sin posibilidad de éxito

**Status:** Resolved (pendiente de verificación en Quality Gate ciclo 6)
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-11-27-empacar-bolsas-de-6-venta-detalle.md (v3)
**Spec reference:** comportamiento de `recost` (fuera del PLAN, ver REV-01); CLAUDE.md «Sin texto visible hardcodeado»
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
(1) En `recost`, si el lote ya tiene costo pero un empaque no puede valorizarse (`cost_packing_outputs` devuelve `None`), se salta sin error: responde 200 con «Costo recalculado…» aunque ese empaque siga sin costo y `can_recost` siga en `true`. No hay prueba de este caso (lote costeado, empaque sin costo posible). La escritura sí es todo-o-nada por empaque (`CostOutputs` valida antes de escribir). (2) El 409 `cost_unavailable` trae el mensaje solo en español desde el servidor (`OrderCostUnavailable`), que el componente muestra tal cual en `actionError`; en en/pt se ve en español, y no existe clave `VAL_*` para el código. (3) `can_recost` es verdadero siempre que haya costo vacío con Costeo activo, aun si el insumo no tiene promedio: el botón aparece y falla con 409 en cada clic. (4) Mientras `recosting` el botón solo se deshabilita, sin texto de progreso (el DDR/sistema de diseño usa «Registrando…»).

## Expected behavior
Informar qué quedó sin costo tras recalcular (o no mostrar éxito completo), mostrar el motivo traducido y un estado de carga visible.

## Actual behavior
Ver arriba.

## Evidence
- `backend/modules/production/application/orders.py:246-252` (`if total is not None:` sin else).
- `backend/modules/production/api/order_views.py` (`CostUnavailableConflict`: `{'detail': str(exc), 'code': 'cost_unavailable'}`); `frontend/.../order-detail.component.ts` (`error: (error: OrderApiError) => this.actionError = error.message`).
- `frontend/panel_admin/src/app/features/production/pages/order-detail/order-detail.component.html`: botón `data-testid="recost"` con `[disabled]="recosting"` y texto fijo.
