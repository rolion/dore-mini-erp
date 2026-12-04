# REV-2026-12-03-precargar-servicios-desde-hallazgos-07: Especialidad de más de 150 caracteres en el CSV responde 500

**Status:** Open
**Severity:** Medium
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-01-precargar-servicios-desde-hallazgos.md (v3)
**Spec reference:** INV-15, AC-17; caso «CSV inválido → 400 `file`»
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
`personnel.services.ensure_specialties` llama a `SaveProfile.execute` sin capturar `ProfileValidationError` (nombre > 150); `_run` solo traduce `DiagnosisValidationError`; `parse_rows` no limita la columna.

## Expected behavior
400 o crear el servicio sin especialidad e informarlo, sin nada a medias.

## Actual behavior
500 (la transacción evita datos a medias).

## Evidence
`Specialty().edit({'name':'x'*151})` → `ProfileValidationError {'name': ['No puede superar 150 caracteres.']}`; `parse_rows` conserva `len(specialty) == 151`; sin test.
