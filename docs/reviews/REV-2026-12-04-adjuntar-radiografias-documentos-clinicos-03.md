# REV-2026-12-04-adjuntar-radiografias-documentos-clinicos-03: design-system §5 y DDR no describen lo implementado

**Status:** Resolved — design-system §5 y DDR actualizados (badge con texto, select nativo con optgroup, alert-success, iframe sin sandbox).
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-04-adjuntar-radiografias-documentos-clinicos.md (v1)
**Spec reference:** UI-01; design-system.md §5
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
§5 dice tipo en `app-status-badge` y el código usa `badge bg-info-subtle…`; el DDR sigue diciendo `ng-select`, toast e `iframe sandbox`.

## Expected behavior
Design system y DDR describen lo implementado.

## Actual behavior
Documentación difiere en badge, selector de vínculo y aviso de éxito.

## Evidence
Diff de docs/design/design-system.md §5; patient-documents.component.html; document-upload-dialog.component.html.
Quality Gate (qa-gate, 2026-12-04): backend 2766 tests OK; frontend 2075/2075 SUCCESS; ruff/flake8/eslint/i18n/build/bandit/npm audit OK; revisión visual NO REALIZADA.
