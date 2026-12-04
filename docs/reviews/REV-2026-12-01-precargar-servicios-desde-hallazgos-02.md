# REV-2026-12-01-precargar-servicios-desde-hallazgos-02: Avisos E501 heredados en test_guards.py

**Status:** Open
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-01-precargar-servicios-desde-hallazgos.md (v1)
**Spec reference:** N/A
**Plan mode:** COMPLETO
**Suggested owner:** ninguno (deuda previa, no bloquea)

## Description
`ruff` y `flake8` reportan E501 en `backend/modules/accounts/test_guards.py` líneas 41 (126 caracteres) y 74 (123). La línea 74 no está en el diff; la 41 ya era larga y el diff solo añade dos líneas cortas al diccionario.

## Expected behavior
Cero avisos en lo cambiado.

## Actual behavior
Dos E501 previos en un archivo tocado.

## Evidence
`ruff check` y `flake8`: `test_guards.py:41:121` y `:74:121` E501.
