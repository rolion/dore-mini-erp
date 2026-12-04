# REV-2026-12-04-adjuntar-radiografias-documentos-clinicos-05: settings de test crean un directorio temporal en cada import

**Status:** Resolved — `config/settings/test.py` usa una ruta fija bajo el temporal del sistema.
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-04-adjuntar-radiografias-documentos-clinicos.md (v1)
**Spec reference:** N/A
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
`CLINICAL_FILES_ROOT = tempfile.mkdtemp(...)` deja un directorio vacío por arranque.

## Expected behavior
Sin residuos en el temporal del sistema.

## Actual behavior
Un directorio vacío por ejecución.

## Evidence
Diff de backend/config/settings/test.py.
Quality Gate (qa-gate, 2026-12-04): backend 2766 tests OK; frontend 2075/2075 SUCCESS; ruff/flake8/eslint/i18n/build/bandit/npm audit OK; revisión visual NO REALIZADA.
