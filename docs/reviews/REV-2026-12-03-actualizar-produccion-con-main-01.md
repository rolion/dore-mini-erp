# REV-2026-12-03-actualizar-produccion-con-main-01: suite backend no está en verde (2 pruebas de ventas con fecha fija)

**Status:** Fixed (pendiente de verificar en ciclo 2)
**Severity:** High
**Category:** PLAN
**Related plan:** docs/plans/PLAN-2026-12-01-actualizar-produccion-con-main.md (v1)
**Spec reference:** AC-04
**Plan mode:** COMPACTO
**Suggested owner:** delivery-start

## Description
`EditTests.test_patch_changes_details` y `EditTests.test_customer_and_delivery_date_can_be_cleared` (`backend/modules/sales/tests/test_api.py:507-519`) fijan `expected_delivery_date='2026-12-01'`; desde el 2026-12-02 el dominio la rechaza por ser anterior a la fecha del pedido. El archivo es idéntico en `produccion`, `main` y el PR (bomba de tiempo desde cad6164a); el merge no lo causó, pero el plan no dice si corregir pruebas está en alcance.

## Expected behavior
`manage.py test` con 0 fallas, o autorización registrada para publicar con esas 2 fallas.

## Actual behavior
`Ran 2885 tests in 585.202s — FAILED (failures=2)`

## Evidence
```
AssertionError: 400 != 201 : b'{"expected_delivery_date":["La entrega prevista no puede ser anterior a la fecha del pedido."]}'
AssertionError: 400 != 200 : b'{"expected_delivery_date":["La entrega prevista no puede ser anterior a la fecha del pedido."]}'
```
