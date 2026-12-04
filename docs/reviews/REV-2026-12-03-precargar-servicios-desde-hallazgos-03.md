# REV-2026-12-03-precargar-servicios-desde-hallazgos-03: Estado vacío de «Diagnóstico» sin botones propios

**Status:** Open
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-01-precargar-servicios-desde-hallazgos.md (v2)
**Spec reference:** UI-06; DDR catálogo
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
El DDR pide un vacío con «Nuevo diagnóstico» e «Importar CSV»; la pantalla muestra solo texto (los botones siguen en la cabecera de la card).

## Expected behavior
Vacío con acciones según DDR o desviación anotada.

## Actual behavior
Solo texto.

## Evidence
`diagnosis-list.component.html`, bloque `@if (!loading && !error && !rows.length)`.
