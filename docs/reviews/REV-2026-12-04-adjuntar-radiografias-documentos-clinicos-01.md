# REV-2026-12-04-adjuntar-radiografias-documentos-clinicos-01: Vista previa de PDF sin sandbox (UI-07)

**Status:** Resolved — aprobado por el usuario el 2026-12-04 (UI-07 cambiado en plan v2; DDR y ADR §7 actualizados).
**Severity:** Medium
**Category:** SPECIFICATION
**Related plan:** docs/plans/PLAN-2026-12-04-adjuntar-radiografias-documentos-clinicos.md (v1)
**Spec reference:** UI-07; DDR pantalla 4; ADR §7
**Plan mode:** COMPLETO
**Suggested owner:** delivery-start

## Description
La vista previa de PDF usa `<iframe>` sin `sandbox` sobre un Blob del mismo origen, contra UI-07, el DDR y el ADR. Desviación explicada en el TASK (Chrome no muestra su visor de PDF en un iframe con sandbox) pero sin aprobación ni actualización de la Specification.

## Expected behavior
Specification y código coinciden: alternativa aprobada y documentada, o un mecanismo que conserve el aislamiento.

## Actual behavior
`clinical-document-detail.component.html` bloque `@else if (pdfUrl)` con `<iframe class="w-100 border-0 pdf-preview" [src]="pdfUrl">`.

## Evidence
frontend/panel_admin/src/app/features/dentistry/pages/clinical-document-detail.component.html (bloque `@else if (pdfUrl)`); clinical-document-detail.component.ts `show()`; TASK §Implementación desviación 2.
Quality Gate (qa-gate, 2026-12-04): backend 2766 tests OK; frontend 2075/2075 SUCCESS; ruff/flake8/eslint/i18n/build/bandit/npm audit OK; revisión visual NO REALIZADA.
