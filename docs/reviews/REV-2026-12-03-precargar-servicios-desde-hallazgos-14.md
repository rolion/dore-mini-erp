# REV-2026-12-03-precargar-servicios-desde-hallazgos-14: Tablas «ServiceDefault*» nacen sin uso en el mismo PR

**Status:** Resolved
**Severity:** Medium
**Category:** ARCHITECTURE
**Related plan:** docs/plans/PLAN-2026-12-01-precargar-servicios-desde-hallazgos.md (v4)
**Spec reference:** INV-01 (retirada), ADR diagnostico-unica-fuente decisión 4
**Plan mode:** COMPLETO
**Suggested owner:** delivery-start

## Description
La migración `0009_service_defaults_and_suggestions` es nueva en este PR y crea `dentistry_service_default*`; en v4 quedan sin uso. El ADR justifica conservarlas por datos que en producción nunca existieron; el merge desplegaría dos tablas muertas.

## Expected behavior
Una migración `0011` en el PR que elimine tablas y modelos, o un ADR que lo reconozca como deuda.

## Actual behavior
Modelos, registro en `models.py:14` y `accounts/test_guards.py:11,47` sin uso; ADR con motivo que no se sostiene.

## Evidence
`git diff --stat origin/main...HEAD` → `0009_service_defaults_and_suggestions.py | 83 +++` (nuevo); `grep ServiceDefault` fuera de docs/migraciones solo halla modelo, `models.py` y `test_guards.py`.

## Resolution
Corregido: migración `0011_remove_service_defaults` elimina modelos y tablas; `models.py` y `accounts/test_guards.py` sin referencias (test_guards igual a `main`); ADR y PLAN v4 actualizados con el motivo.
