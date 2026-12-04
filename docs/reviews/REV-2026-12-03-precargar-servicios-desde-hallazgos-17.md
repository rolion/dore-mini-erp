# REV-2026-12-03-precargar-servicios-desde-hallazgos-17: El texto de `E_CONDITION` promete un caso que ese campo nunca reporta

**Status:** Resolved
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-01-precargar-servicios-desde-hallazgos.md (v4)
**Spec reference:** INV-10
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
c693fd1b cambió `DENTISTRY.PLANS.E_CONDITION` a «La condición no existe en el odontograma o no admite estas superficies», pero `domain/diagnoses.py:59-70` solo reporta `condition` cuando la condición no existe; los problemas de superficies van en `surfaces`.

## Expected behavior
El texto de `condition` describe solo lo que ese campo reporta.

## Actual behavior
Suma «o no admite estas superficies», un motivo que nunca llega en ese campo (casi inalcanzable: la UI elige la condición de un select).

## Evidence
`frontend/panel_admin/src/assets/i18n/{es,en,pt}.json:1149`; `backend/modules/dentistry/domain/diagnoses.py:60-62`.

## Resolution
Texto corregido en es/en/pt: «La condición no existe en el odontograma.» (cambio solo de texto i18n; `i18n:check` y spec de paridad de claves OK).
