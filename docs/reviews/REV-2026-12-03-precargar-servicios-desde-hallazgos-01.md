# REV-2026-12-03-precargar-servicios-desde-hallazgos-01: Suite del backend en rojo por tests de `sales` con fecha fija

**Status:** Resolved
**Severity:** High
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-01-precargar-servicios-desde-hallazgos.md (v2)
**Spec reference:** N/A (fuera del alcance; regresión de la suite completa)
**Plan mode:** COMPLETO
**Suggested owner:** Arreglo aparte o autorización del usuario

## Description
`sales.tests.test_api.EditTests.test_patch_changes_details` y `test_customer_and_delivery_date_can_be_cleared` usan `expected_delivery_date='2026-12-01'`; desde 2026-12-03 es anterior a la fecha del pedido y la validación responde 400. El diff de este task no toca `backend/modules/sales`.

## Expected behavior
La suite completa pasa (fechas relativas a hoy).

## Actual behavior
`FAILED (failures=2)` en 2731 tests.

## Evidence
```
FAIL: test_customer_and_delivery_date_can_be_cleared (modules.sales.tests.test_api.EditTests...)
AssertionError: 400 != 201 : b'{"expected_delivery_date":["La entrega prevista no puede ser anterior a la fecha del pedido."]}'
FAIL: test_patch_changes_details (modules.sales.tests.test_api.EditTests...)
AssertionError: 400 != 200 : b'{"expected_delivery_date":["La entrega prevista no puede ser anterior a la fecha del pedido."]}'
Ran 2731 tests in 540.248s
FAILED (failures=2)
```
`git diff --stat origin/main...HEAD -- backend/modules/sales` → vacío.

## Resolution
Resuelto: tras mergear `origin/main` con #153 (fechas relativas) la suite completa pasa (2731 OK).
