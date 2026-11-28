# REV-2026-11-28-empacar-bolsas-de-6-venta-detalle-07: AC-14 «la lista no agrega consultas por fila» no se prueba con Costeo activo

**Status:** Resolved (pendiente de verificación en un nuevo Quality Gate)
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-11-27-empacar-bolsas-de-6-venta-detalle.md (v5)
**Spec reference:** AC-14 (lista sin N+1) y su fila en «Acceptance criteria mapping»
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
El PLAN v5 mapea AC-14 a «lista sin N+1», pero la única prueba de consultas (`test_list_query_count_does_not_grow_with_rows`, de REV-05) corre sin Costeo habilitado ni valorización: `CostingGateway.average_costs` devuelve `{}` antes de leer `get_average_costs`. La ruta con costo (adopción + `latest_averages`) no está cubierta por una prueba de conteo de consultas.

## Expected behavior
Una prueba equivalente con `adopt(...)` aplicado comprueba que el número de consultas de `GET /api/recipes/` no crece con las filas.

## Actual behavior
Por lectura de código `get_average_costs` hace una lectura de adopción y una consulta agrupada (`latest_averages`) por petición (no por fila), así que no se detecta N+1 real; falta la prueba que lo garantice.

## Evidence
`backend/modules/production/tests/test_api.py` líneas 174-182 (sin `adopt`); `backend/modules/production/infrastructure/adapters.py` `CostingGateway.average_costs`; `backend/modules/costing/infrastructure/django/cost_repository.py` `latest_averages` (una consulta `product_id__in`).
