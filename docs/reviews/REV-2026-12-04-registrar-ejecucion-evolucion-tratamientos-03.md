# REV-2026-12-04-registrar-ejecucion-evolucion-tratamientos-03: Error del servidor en `attended_at` no se muestra bajo el campo

**Status:** Resolved
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-04-registrar-ejecucion-evolucion-tratamientos.md (v1)
**Spec reference:** design-system §4; INV-07
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
Si el backend rechaza la fecha/hora de la sesión, el usuario solo ve el mensaje genérico.

## Expected behavior
Mensaje del servidor bajo el `datetime-local` (p. ej. fecha futura); idealmente `max` en el input.

## Actual behavior
`onSaveError` guarda `failure.interventions` y descarta `failure.fields`.

## Evidence
`encounter-clinical-session.component.ts:216-221`.

## Resolution
`onSaveError` guarda `failure.fields['attended_at']` y lo muestra bajo el campo (`#attended-at-error`, `aria-invalid`, `aria-describedby`); el input tiene `max` = ahora en La Paz. Spec: «shows the server error for the date under the field».
