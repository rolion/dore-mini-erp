# REV-2026-12-03-precargar-servicios-desde-hallazgos-11: Faltan espacios en la cabecera del detalle del plan

**Status:** Resolved
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-01-precargar-servicios-desde-hallazgos.md (v3)
**Spec reference:** UI-05 / AC-10
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
El commit `dbadabd4` separó etiquetas y enlaces en elementos distintos (`<span>…:</span>` + `<a>`, `</strong>` + `<a>`); Angular elimina el espacio en blanco entre elementos y el texto queda pegado.

## Expected behavior
«Paciente: Paciente QA», «Evaluación de referencia: Odontograma 1», «PT-000001 · v1».

## Actual behavior
`.card-header h2` → `"PT-000001· v1Borrador"`; `.card-header p` → `"Paciente:Paciente QA · Profesional responsable: Dra QA  · Fecha: 03/12/2026"`; `p.small` → `"Evaluación de referencia:Odontograma 1"` (1440 y 390 px).

## Evidence
Quality Gate v4 (navegador, plan PT-000001 en la base del worktree); `treatment-plan-detail.component.html`. El spec solo comprueba `toContain('Paciente:')`.

## Resolution
Corregido en v4: separadores con `&ngsp;`; el spec exige «Paciente: Rosa Pérez», «Evaluación de referencia: Odontograma 1» y «PT-000001 · vN …»; verificado en el navegador.
