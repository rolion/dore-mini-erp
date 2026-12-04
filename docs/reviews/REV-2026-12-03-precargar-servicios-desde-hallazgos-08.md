# REV-2026-12-03-precargar-servicios-desde-hallazgos-08: Alertas del resumen de importación sin contraste AA

**Status:** Resolved
**Severity:** Medium
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-01-precargar-servicios-desde-hallazgos.md (v3)
**Spec reference:** UI-07, AC-10; design-system §5 «Alerta tenue» y §8
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
El resumen usa `alert alert-info` (servicios creados) y `alert alert-success` (v2); el sistema de diseño pide `bg-*-subtle text-*-emphasis border-*-subtle`.

## Expected behavior
Alertas tenues del sistema de diseño.

## Actual behavior
Texto `rgb(255,255,255)` sobre `rgb(58,186,244)` y sobre `rgb(84,202,104)`: < 4,5:1.

## Evidence
Estilos computados en navegador tras una importación real (1440 px, claro).

## Resolution
Corregido: todas las alertas de la pantalla «Diagnóstico» usan el estilo tenue `bg-*-subtle text-*-emphasis border-*-subtle`.
