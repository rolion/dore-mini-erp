# REV-2026-12-03-precargar-servicios-desde-hallazgos-07: Especialidad de más de 150 caracteres en el CSV responde 500

**Status:** Resolved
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

## Resolution
Corregido a pedido del usuario: el nombre de la especialidad se corta a 150 caracteres (dominio `MAX_SPECIALTY` y fachada `ensure_specialties`); la fachada además omite un nombre que no pase la validación en vez de lanzar. Tests `test_long_specialty_is_cut_to_150_characters` y `test_dx_import_cuts_long_specialty_names_to_150_characters`.
