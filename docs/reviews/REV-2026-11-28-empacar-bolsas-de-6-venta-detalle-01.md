# REV-2026-11-28-empacar-bolsas-de-6-venta-detalle-01: El PLAN v3 y el TASK no recogen «Recalcular costo», los precios por insumo ni el arreglo del selector de recetas

**Status:** Resolved (pendiente de verificación en Quality Gate ciclo 6)
**Severity:** Medium
**Category:** PLAN
**Related plan:** docs/plans/PLAN-2026-11-27-empacar-bolsas-de-6-venta-detalle.md (v3)
**Spec reference:** API-02 (contrato del detalle), Out of scope, Acceptance criteria mapping; TASK ## Implementación / Desviaciones
**Plan mode:** COMPLETO
**Suggested owner:** delivery-start

## Description
Los commits c4c6f5c2, 087bc2f8, 27517525 y 3a200708 (pedidos por la persona usuaria dentro del PR #143) agregan: (1) endpoint `POST /api/production-orders/<id>/recost/`, caso de uso `ProductionOrders.recost`, `ProductionOrder.record_cost`, excepción `OrderCostUnavailable` (409 `cost_unavailable`), `can_recost` en el detalle y botón «Recalcular costo»; (2) fachada nueva `costing.services.get_output_costs`, `unit_cost`/`total_cost` por insumo en el detalle y columnas «Precio unitario»/«Precio parcial» con fila «Costo»; (3) corrección de `recipe-form.component.ts` (term null). Ninguno aparece en el PLAN (INV/AC/API/UI/Files affected/Test mapping/Changelog), ni en el TASK (## Implementación, ## Desviaciones, historial de transiciones).

## Expected behavior
Un cambio de contrato (nuevo endpoint, campos nuevos en API-02, nueva función de fachada entre módulos) debe pasar por la Specification: INV/AC propios (p. ej. «recost idempotente», «todo o nada del lote», «aislamiento por empresa», «can_recost solo con Costeo activo»), entrada en el Changelog del PLAN (v4) y fila en el TASK. Además "Out of scope" del PLAN no excluye estas funciones, pero la sección «Cambios posteriores» del TASK debería registrarlas.

## Actual behavior
`grep -n -i -E "recost|recalcular|precio parcial|term null|unit_cost"` sobre el TASK y el PLAN no devuelve ninguna coincidencia. Las pruebas existen (`OrderRecostApiTests` x4, Karma 'recalculating cost' x3, 'ingredient prices' x2, `orders-api.service.spec` x2) pero no están mapeadas a ningún AC. Además el TASK conserva referencias desactualizadas: «## Plan ... (v1, COMPLETO, READY)» (el vigente es v3) y la fila del historial «2026-11-28 REVIEW → PUBLISH» está antes de una fila fechada 2026-11-27.

## Evidence
- `git diff 8806c84e..HEAD --stat`: 18 archivos, 361 inserciones (costing/services.py, production/api/order_views.py, order_urls.py, application/orders.py, domain/production_order.py, infrastructure/adapters.py, packing_repository.py, test_packing_api.py, order-detail.*, orders-api.service.*, recipe-form.component.ts, i18n es/en/pt).
- Búsqueda en docs: sin resultados para recost/recalcular/precio parcial/unit_cost en TASK y PLAN.
- CLAUDE.md: «antes de tocar varios archivos, dejar un plan»; ddd.md: el contrato entre módulos (nueva fachada `get_output_costs`) debe estar justificado.
