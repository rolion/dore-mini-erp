# REV-2026-12-03-actualizar-produccion-con-main-02: AC-01 no se cumple, main avanzó con #150

**Status:** Fixed (pendiente de verificar en ciclo 2)
**Severity:** High
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-01-actualizar-produccion-con-main.md (v1)
**Spec reference:** AC-01
**Plan mode:** COMPACTO
**Suggested owner:** delivery-build

## Description
El merge usó `origin/main` = 237a3675, pero `main` ya estaba en d6585a00 (#150, planes de tratamiento por pieza dental).

## Expected behavior
`git merge-base --is-ancestor origin/main HEAD` verdadero.

## Actual behavior
Falso. Integrar d6585a00 produce conflicto en `sidebar-menu.spec.ts` (conteo 61 vs 57).

## Evidence
```
origin/main NOT ancestor
git log HEAD..origin/main -> d6585a00 TASK-crear-planes-tratamiento-por-pieza-dental (#150)
```
