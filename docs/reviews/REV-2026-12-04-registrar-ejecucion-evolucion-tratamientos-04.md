# REV-2026-12-04-registrar-ejecucion-evolucion-tratamientos-04: Casos borde de la Specification sin prueba dedicada

**Status:** Open
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-04-registrar-ejecucion-evolucion-tratamientos.md (v1)
**Spec reference:** Edge cases (ítem cerrado o plan revisado entre guardar y confirmar; paciente archivado); AC-09 por API
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
El código los maneja (`_eligible`, `_run`), pero ninguna prueba los ejercita.

## Expected behavior
Pruebas de integración de esos casos y el 409 de finalizar por `POST …/finish/`.

## Actual behavior
AC-09 se prueba vía `EncounterCommands`; sin pruebas de descarte en frontend; ramas de `patient-evolution` 53.8 %. Los archivos de prueba planeados (`test_clinical_session_migration.py`, `personnel/tests`, `test_encounter_api.py`) se consolidaron en `test_clinical_session_api.py` sin anotarlo como desviación.

## Evidence
Revisión del diff y cobertura Karma (`fe_tests2.log`).
