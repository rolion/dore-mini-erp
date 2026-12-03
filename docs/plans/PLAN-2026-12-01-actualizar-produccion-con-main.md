# PLAN-2026-12-01-actualizar-produccion-con-main (v2)

**Task:** TASK-actualizar-produccion-con-main · **Modo:** COMPACTO · **Specification readiness:** READY
**DDRs / ADRs:** Ninguno

## Objective
Integrar `main` en `produccion` con un merge que conserve el trabajo de ambas ramas, entregado como PR hacia `produccion`.

# Specification
- **Expected behavior:** tras mergear el PR, `produccion` contiene todos los commits de `main` y conserva los suyos; el comportamiento de ambas ramas se mantiene.
- **Acceptance criteria:**
  - AC-01: `origin/main` es ancestro del head del PR (merge, sin reescribir historia de `produccion`).
  - AC-02: no quedan marcadores de conflicto; JSON de rutas e i18n válidos.
  - AC-03: se conservan el módulo de producción (menú, rutas, guardas) de `produccion` y los reportes de proformas de odontología de `main`.
  - AC-04: suites backend y frontend en verde; sin migraciones pendientes ni conflictos de migraciones.
- **Edge/error cases:** archivos add/add donde una rama es superconjunto de la otra; conteos en specs que dependen del menú combinado.
- **Out of scope:** cambios funcionales nuevos, deuda de lint previa, despliegue. Sí entra (v2): corregir pruebas existentes que fallen por fechas fijas ya vencidas, sin cambiar su intención.

# Test Specification
- AC-01: `git merge-base --is-ancestor origin/main <head>`.
- AC-02: búsqueda de marcadores; `json.load` de `routes.json` e i18n; `npm run i18n:check`.
- AC-03: specs de menú/sidebar, `test_guards`, `test_boundaries`, pruebas del reporte de documentos.
- AC-04: `manage.py test`, `makemigrations --check`, `npm test`, `tsc`.
- **E2E: NO** — no hay flujo nuevo; las suites cubren lo integrado.

# Implementation Plan
- **Files affected:** los 16 archivos en conflicto (ver TASK); `sidebar-menu.spec.ts` al integrar #150; `backend/modules/sales/tests/test_api.py` (fechas relativas, REV-01).
- **Steps:** rama desde `origin/produccion` → `git merge origin/main` → resolver conflictos (AC-02, AC-03) → correr suites (AC-04) → commit de merge, push y PR con base `produccion` (AC-01).
- **Risks:** perder comportamiento al elegir un lado; mitigado revisando cada hunk y con las suites.

## Changelog
- **v2** (2026-12-03): [Implementation Plan] Se integra también #150 de `main` (REV-02) y se corrigen 2 pruebas de ventas con fecha fija vencida usando una fecha relativa (REV-01; el usuario eligió corregirlas en este PR). Solicitado por delivery-publish.
