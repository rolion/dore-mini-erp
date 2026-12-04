# REV-2026-12-03-tooltip-recalcular-costo-deshabilitado-02: Código muerto tras el refactor

**Status:** Closed
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-11-28-tooltip-recalcular-costo-deshabilitado.md (v1)
**Spec reference:** INV-01
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
`ProductionOrders.can_recost` (`orders.py:270-271`) y `CostGateway.is_active` (protocolo en `orders.py:69` y adaptador en `adapters.py:227`) ya no tenían llamadas: la vista usa `recost_availability`.

## Expected behavior
Quitarlos, o justificar por qué se conservan.

## Actual behavior
Seguían definidos sin uso.

## Evidence
`grep` de `.is_active` y `can_recost(` en `modules/production`: solo aparecían las definiciones y las claves `'can_recost'` del JSON.

## Resolution
Se eliminaron `can_recost()` y `is_active()`, del protocolo y del adaptador. El campo `can_recost` de la API sigue saliendo de `recost_availability(...).can`.
