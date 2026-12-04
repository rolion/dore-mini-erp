# REV-2026-12-04-registrar-ejecucion-evolucion-tratamientos-01: Aviso de borrador al finalizar sin enlace ni tono del DDR

**Status:** Resolved
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-04-registrar-ejecucion-evolucion-tratamientos.md (v1)
**Spec reference:** UI-07; DDR §Flujo
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
El 409 `session_draft_pending` al finalizar la atención se muestra por la vía genérica de errores.

## Expected behavior
`alert alert-warning` con «Confirma o descarta…» y enlace a la pestaña «Sesión de hoy».

## Actual behavior
`alert alert-danger` con el texto correcto, sin enlace.

## Evidence
Navegador: «Finalizar atención» → 409 → alerta roja arriba, sin enlace. `grep session_draft` en features/dentistry solo aparece en el spec; `encounter-detail.component.spec.ts:177` no verifica el enlace.

## Resolution
`encounter-detail` muestra el 409 `session_draft_pending` como `alert alert-warning` con el botón «Ir a «Sesión de hoy»», que abre la pestaña y le da el foco (`EncounterClinicalSessionComponent.showToday()`); el aviso se limpia al confirmar o descartar (`changed`). Spec: «explains a draft clinical session blocking the finish».
