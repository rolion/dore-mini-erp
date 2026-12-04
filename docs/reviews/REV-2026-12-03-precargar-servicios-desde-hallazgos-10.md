# REV-2026-12-03-precargar-servicios-desde-hallazgos-10: Especialidades creadas ocultas si no se crea ningún servicio; el TASK cita el plan v2

**Status:** Resolved
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-01-precargar-servicios-desde-hallazgos.md (v3)
**Spec reference:** UI-07
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
El bloque `specialties_created` está dentro de `@if (result.services_created.length)`; si las creaciones de servicio fallan, la especialidad creada no se informa. `## Plan` del TASK dice v2.

## Expected behavior
Listar especialidades creadas siempre que haya; el TASK cita v3.

## Actual behavior
Depende de que haya servicios creados; el TASK cita v2.

## Evidence
`diagnosis-list.component.html` (bloque `RES_SERVICIOS_CREADOS`), `docs/tasks/TASK-precargar-servicios-desde-hallazgos.md:97`.

## Resolution
Corregido: las especialidades creadas se listan aunque no se haya creado ningún servicio (spec nueva); `## Plan` del TASK cita v3.
