# REV-2026-12-04-adjuntar-radiografias-documentos-clinicos-06: «Adjuntar» desde un plan sustituido o cancelado lleva a un vínculo que el servidor rechaza

**Status:** Resolved — plan: `[canAttach]` solo con `draft`/`confirmed`; atención: `item.patient.active && enc.status !== 'cancelled'`; pruebas nuevas en `treatment-plan-detail` y `encounter-detail` specs.
**Severity:** Medium
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-04-adjuntar-radiografias-documentos-clinicos.md (v2)
**Spec reference:** UI-05, AC-11, AC-12, API-07, INV-05
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
Tras REV-02 el backend solo acepta planes borrador/confirmados como vínculo, pero `treatment-plan-detail` ofrecía «Adjuntar» en cualquier estado, y atención/plan no consideraban al paciente archivado.

## Expected behavior
«Adjuntar» solo si el vínculo es aceptable (plan borrador/confirmado) y el paciente está activo.

## Actual behavior
Visible en planes sustituidos/cancelados (envío termina en 400 `link`) y en atención de paciente archivado (clic sin efecto).

## Evidence
Quality Gate 2 (HEAD `a799972e`): verificaciones automáticas OK (backend 2767 tests, frontend 2076/2076, lint, i18n, build, bandit, `npm audit --omit=dev` 0). Hallazgo por revisión del diff; ningún spec cubría el caso.
