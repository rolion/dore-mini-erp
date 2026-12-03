# REV-2026-12-03-precargar-servicios-desde-hallazgos-06: Insignias de condición distintas entre «Diagnóstico» y «Servicios por condición»

**Status:** Resolved
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-01-precargar-servicios-desde-hallazgos.md (v2)
**Spec reference:** design-system §8 (consistencia)
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
`conditionBadge()` en diagnosis-list quita `-subtle` y usa insignias sólidas; `service-defaults` y el odontograma usan la variante sutil.

## Expected behavior
Mismo estilo de insignia para una condición en todas las pantallas.

## Actual behavior
«CAR · Caries» sólida roja en «Diagnóstico», rosa claro en «Servicios por condición».

## Evidence
Capturas de escritorio de ambas pantallas, tema claro (Quality Gate 2026-12-03, re-ejecución).

## Resolution
Corregido: `conditionBadge()` usa `bg-<color>-subtle text-<color>-emphasis`, igual que «Servicios por condición».
