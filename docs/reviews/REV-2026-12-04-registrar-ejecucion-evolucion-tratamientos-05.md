# REV-2026-12-04-registrar-ejecucion-evolucion-tratamientos-05: Resumen de confirmación sin paciente ni cita

**Status:** Resolved
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-04-registrar-ejecucion-evolucion-tratamientos.md (v1)
**Spec reference:** DDR paso 5
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
El diálogo de confirmación omite paciente y cita.

## Expected behavior
Paciente, cita, ejecutor, fecha y hora.

## Actual behavior
Muestra ejecutor, fecha/hora, intervenciones y aviso de inmutabilidad; la TASK justifica solo la omisión de la cita.

## Evidence
`encounter-clinical-session.component.html:164-191`; captura del diálogo.

## Resolution
El diálogo de confirmación muestra paciente y cita (`patientName`, `appointmentCode` desde `encounter-detail`). Spec: «shows the summary with the immutable warning…».
