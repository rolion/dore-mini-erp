# REV-2026-12-04-adjuntar-radiografias-documentos-clinicos-04: Falta prueba del acceso contextual en el odontograma

**Status:** Resolved — prueba en `odontogram.component.spec.ts` (vínculo `evaluation` con la evaluación vigente; sin «Adjuntar» con perfil archivado).
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-04-adjuntar-radiografias-documentos-clinicos.md (v1)
**Spec reference:** AC-11; UI-05
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
`odontogram.component.html` añade `app-context-documents-link` pero `odontogram.component.spec.ts` no cambió ni lo verifica.

## Expected behavior
Una prueba verifica el enlace de la evaluación y que «Adjuntar» se oculta con paciente archivado.

## Actual behavior
Sin cobertura del acceso desde la evaluación.

## Evidence
`git diff --name-only origin/main...HEAD` no incluye odontogram.component.spec.ts.
Quality Gate (qa-gate, 2026-12-04): backend 2766 tests OK; frontend 2075/2075 SUCCESS; ruff/flake8/eslint/i18n/build/bandit/npm audit OK; revisión visual NO REALIZADA.
