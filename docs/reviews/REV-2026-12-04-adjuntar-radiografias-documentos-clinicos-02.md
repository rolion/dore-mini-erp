# REV-2026-12-04-adjuntar-radiografias-documentos-clinicos-02: API-07 lista planes y evaluaciones no vigentes

**Status:** Resolved — `_link_rows` filtra atenciones no canceladas, planes borrador/confirmados y evaluaciones borrador/confirmadas; prueba `test_only_current_records_are_linkable_api07`.
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-04-adjuntar-radiografias-documentos-clinicos.md (v1)
**Spec reference:** API-07; INV-05
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
`link_options` no filtra planes ni evaluaciones por estado (solo excluye atenciones canceladas); `link_exists` tampoco.

## Expected behavior
Solo planes vigentes y evaluaciones confirmadas o en borrador.

## Actual behavior
Se listan y aceptan planes `superseded`/`cancelled` y cualquier evaluación.

## Evidence
backend/modules/dentistry/infrastructure/clinical_document_repository.py `link_options`, `_link_rows`; sin test del filtro por estado.
Quality Gate (qa-gate, 2026-12-04): backend 2766 tests OK; frontend 2075/2075 SUCCESS; ruff/flake8/eslint/i18n/build/bandit/npm audit OK; revisión visual NO REALIZADA.
