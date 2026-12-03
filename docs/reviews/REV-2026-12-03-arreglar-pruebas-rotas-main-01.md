# REV-2026-12-03-arreglar-pruebas-rotas-main-01: otras pruebas con fechas fijas pueden caducar

**Status:** Open
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** N/A (TRIVIAL_FIX, plan en el TASK)
**Spec reference:** Requerimiento (suite en verde en `main`)
**Plan mode:** N/A (TRIVIAL_FIX)
**Suggested owner:** task futuro (deuda fuera de alcance; no bloquea)

## Description
`backend/modules/sales/tests/test_api.py` aún usa fechas literales (p. ej. `order_date='2026-10-01'` en las líneas 107, 460, 527, 714-721). Hoy pasan, pero podrían caducar si alguna regla compara con la fecha actual.

## Expected behavior
Pruebas independientes de la fecha en que se ejecutan.

## Actual behavior
Pasan hoy (2026-12-03).

## Evidence
`grep -n "order_date" backend/modules/sales/tests/test_api.py`
