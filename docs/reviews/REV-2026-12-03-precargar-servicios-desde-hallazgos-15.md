# REV-2026-12-03-precargar-servicios-desde-hallazgos-15: Restos de la configuración retirada en el frontend

**Status:** Resolved
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-01-precargar-servicios-desde-hallazgos.md (v4)
**Spec reference:** UI-01/UI-09 retiradas, AC-10, AC-11
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
`treatment-plans-api.service.ts:16-18` mantiene `condition`, `default_service_id`, `alternative_service_ids` en `FIELD_ERRORS`; siguen `E_CONDITION` («…servicio predeterminado»), `E_DEFAULT_SERVICE_ID`, `E_ALTERNATIVE_SERVICE_IDS` en es/en/pt; `DiagnosesApiService` reutiliza `planFailure`, así que un 400 `condition` del catálogo mostraría el texto obsoleto. Fixture `PREVIEW` con `alternatives: []`.

## Expected behavior
Quitar campos y claves sin uso; `E_CONDITION` con texto válido para el catálogo de diagnósticos; fixture limpio.

## Actual behavior
Claves y campos presentes; el TASK dice «18 claves i18n» quitadas.

## Evidence
`grep -n "E_ALTERNATIVE_SERVICE_IDS\|E_DEFAULT_SERVICE" src/assets/i18n/*.json` coincide en los tres idiomas; `diagnoses-api.service.ts:7` importa `planFailure`.

## Resolution
Corregido: `FIELD_ERRORS` sin `default_service_id`/`alternative_service_ids`; claves `E_DEFAULT_SERVICE_ID` y `E_ALTERNATIVE_SERVICE_IDS` eliminadas en es/en/pt; `E_CONDITION` con texto válido para el catálogo; fixture `PREVIEW` sin `alternatives`; campo interno del formulario renombrado a `suggested_service_id`.
