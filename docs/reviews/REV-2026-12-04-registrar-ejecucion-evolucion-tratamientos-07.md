# REV-2026-12-04-registrar-ejecucion-evolucion-tratamientos-07: Pruebas de fachada, backfill y finalizar fuera de los archivos del plan

**Status:** Open
**Severity:** Low
**Category:** PLAN
**Related plan:** docs/plans/PLAN-2026-12-04-registrar-ejecucion-evolucion-tratamientos.md (v1)
**Spec reference:** AC-03, AC-09, AC-11
**Plan mode:** COMPLETO
**Suggested owner:** delivery-start

## Description
El plan ubicaba esas pruebas en `personnel/tests`, `test_clinical_session_migration.py` y `test_encounter_api.py`; viven en `test_clinical_session_api.py`.

## Expected behavior
Pruebas donde dice el plan, o plan actualizado.

## Actual behavior
La cobertura existe y pasa; la desviación está en `## Implementación` del TASK, pero el PLAN v1 no se actualizó.

## Evidence
`backend/modules/dentistry/tests/test_clinical_session_api.py:177`, `:275`, `:394`.
