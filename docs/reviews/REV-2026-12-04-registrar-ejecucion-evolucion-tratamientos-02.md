# REV-2026-12-04-registrar-ejecucion-evolucion-tratamientos-02: Alertas de éxito ilegibles en tema oscuro

**Status:** Open
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-04-registrar-ejecucion-evolucion-tratamientos.md (v1)
**Spec reference:** UI-08; design-system §2, §7, §8
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
`<p class="alert alert-success">` («Sesión confirmada…», «Enmienda registrada…») tiene contraste ~1,1:1 en oscuro.

## Expected behavior
Contraste ≥ 4,5:1 en claro y oscuro.

## Actual behavior
Fondo `rgb(84,202,104)`, texto `rgb(150,162,180)`.

## Evidence
Medido con `getComputedStyle`. El mismo patrón existe en `main` en 8 pantallas (deuda previa); los componentes nuevos lo repiten.
