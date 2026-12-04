# REV-2026-12-04-registrar-ejecucion-evolucion-tratamientos-08: `confirm()` deja la recarga en vuelo si el componente se destruye

**Status:** Open
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-04-registrar-ejecucion-evolucion-tratamientos.md (v1)
**Spec reference:** UI-03; CLAUDE.md «sin suscripciones colgadas»
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
En `encounter-clinical-session.component.ts:296-299`, `takeUntilDestroyed` va antes de `switchMap`; la recarga interna (`forkJoin`) no se cancela al destruir el componente.

## Expected behavior
`takeUntilDestroyed` al final del `pipe`, como en el resto de métodos.

## Actual behavior
La recarga posterior a confirmar puede terminar sobre un componente destruido; efecto inocuo.

## Evidence
```ts
this.api.confirm(this.encounterId).pipe(
  takeUntilDestroyed(this.destroyRef),
  switchMap(() => forkJoin({ ... })),
  finalize(() => this.busy = false),
)
```
