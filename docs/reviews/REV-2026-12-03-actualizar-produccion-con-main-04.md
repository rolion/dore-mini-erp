# REV-2026-12-03-actualizar-produccion-con-main-04: guarda de aislamiento falla por TreatmentPlanItemModel tras integrar #150

**Status:** Fixed (pendiente de verificar en ciclo 3)
**Severity:** High
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-01-actualizar-produccion-con-main.md (v2)
**Spec reference:** AC-03, AC-04
**Plan mode:** COMPACTO
**Suggested owner:** delivery-build

## Description
#150 agrega `dentistry.TreatmentPlanItemModel` (FK `plan` → `TreatmentPlanModel`, sin `company_id`). La versión de `test_guards.py` conservada de `produccion` no lo declaraba como tabla hija.

## Expected behavior
`TreatmentPlanItemModel` en `CHILD_MODELS` y en `parents`; suite backend en verde.

## Actual behavior
`AssertionError: Lists differ: ['dentistry.TreatmentPlanItemModel'] != []` — `Ran 2917 tests — FAILED (failures=1)`.

## Evidence
Informe del Quality Gate ciclo 2. Corrección: `backend/modules/accounts/test_guards.py`; tras ella `Ran 2917 tests in 607.134s — OK`.
