# TASK-actualizar-produccion-con-main: actualizar la rama produccion con main

**Etapa actual:** PUBLISH
**Veredicto de complejidad:** NEEDS_PLAN
**Diseño requerido:** NO
**Rama:** `task/TASK-actualizar-produccion-con-main`
**Pull Request:** https://github.com/rolion/dore-mini-erp/pull/152 (base `produccion`)

## Historial de transiciones
| Fecha (UTC) | Transición | Motivo | Origen |
|---|---|---|---|
| 2026-12-01 | (nuevo) → INVESTIGATION | Task creado | delivery-start |
| 2026-12-01 | INVESTIGATION → ENGINEERING | Estrategia elegida por el usuario: merge y resolver conflictos | delivery-start |
| 2026-12-03 | ENGINEERING → REVIEW | Merge resuelto, pruebas locales en verde, PR #152 abierto | delivery-build |
| 2026-12-03 | REVIEW → ENGINEERING | Quality Gate ciclo 1 FAIL (REV-01..03) | delivery-publish |
| 2026-12-03 | ENGINEERING → REVIEW | Integrado #150, pruebas de fecha corregidas (plan v2) | delivery-build |
| 2026-12-03 | REVIEW → ENGINEERING | Quality Gate ciclo 2 FAIL (REV-04, REV-05) | delivery-publish |
| 2026-12-03 | ENGINEERING → REVIEW | `TreatmentPlanItemModel` declarado en la guarda; backend completo en verde | delivery-build |
| 2026-12-03 | REVIEW → PUBLISH | Quality Gate ciclo 3 PASS | delivery-publish |

## Investigación

### Requerimiento
«Actualiza la rama produccion con main». Aclaración del usuario: hacerlo con un merge que conserve el trabajo de ambas ramas, resolviendo conflictos, y dejarlo en un PR hacia `produccion` (sin push directo ni reescritura de historia).

### Hechos encontrados
- `origin/produccion` (7318b676) y `origin/main` (237a3675) divergieron desde 0d05db92 (#125): 56 commits solo en `produccion` (producción: recetas, órdenes, refrigeración, liberar lote, bolsas de 6; #131–#143) y 53 solo en `main` (reportes de proformas de odontología #145, atención desde citas #138, worktrees paralelos #149, etc.).
- Un merge de prueba de `main` en `produccion` da 16 archivos en conflicto (7 add/add).
- `.github/workflows/deploy.yml` solo despliega desde `main`; integrar en `produccion` no dispara despliegue.

### Hipótesis / supuestos no confirmados
- En los archivos add/add del reporte de documentos (`document-report*`, `backend/shared/report_export.py`) la versión de `main` es superconjunto de la de `produccion`.

### Riesgos identificados
- Al tomar un lado en un conflicto, perder comportamiento del otro (sobre todo menú/rutas/i18n y guardas de producción).

### Veredicto de complejidad
**NEEDS_PLAN** — integración de ramas con conflictos en varios módulos, sin decisión arquitectónica nueva.

### Diseño requerido
**NO** — no hay pantallas nuevas; solo se integra lo ya aprobado en cada rama.

## Diseño
_No aplica_

## Arquitectura
_No aplica según veredicto_

## Plan
`docs/plans/PLAN-2026-12-01-actualizar-produccion-con-main.md` (v2, COMPACTO).

## Implementación
Commit de merge eb94a42c (rama `task/TASK-actualizar-produccion-con-main`, padre 1 = `origin/produccion`, padre 2 = `origin/main`). Resolución:

| Archivo | Resolución |
|---|---|
| `backend/modules/accounts/test_guards.py` | `produccion` (modelos hijos de producción) |
| `backend/modules/dentistry/api/urls.py`, `infrastructure/adapters.py`, `backend/modules/sales/tests/test_boundaries.py` | `main` (reportes de proformas, dependencia `receivables`) |
| `backend/shared/report_export.py` | `main` (generaliza `build_table_*`; mantiene `build_xlsx`/`build_pdf` con `count_label`) |
| `frontend/.../shared/models/document-report.ts`, `document-report.component.{ts,html,spec.ts}`, `document-report-api.service.spec.ts` | `main` (agrega reportes dentales sobre lo existente) |
| `frontend/.../assets/data/routes.json` | ambos: reportes de odontología (`main`) + menú Producción (`produccion`) |
| `frontend/.../assets/i18n/{es,en,pt}.json` | `main` (claves de reportes de odontología) |
| `frontend/.../layout/sidebar/menu-layout.spec.ts` | ambos: cola de servicios con `production` + submenú de odontología con reportes |
| `frontend/.../layout/sidebar/sidebar-menu.spec.ts` | `main` y conteo de títulos ajustado a 61 (menú combinado) |

Ciclo 3 (2026-12-03): `backend/modules/accounts/test_guards.py` declara `dentistry.TreatmentPlanItemModel` como tabla hija de `TreatmentPlanModel` (REV-04). Backend completo en serie tras el último cambio: `Ran 2917 tests in 607.134s — OK`. Frontend: Karma 2117 SUCCESS (sin cambios de frontend desde el ciclo 2).

Ciclo 2 (2026-12-03): merge 6477a65c integra d6585a00 (#150); conteo de títulos del menú = 62; `sales/tests/test_api.py` usa entrega prevista relativa (hoy + 30 días) en `EditTests` (REV-01). Karma 2117 SUCCESS; `sales.tests.test_api` 88 OK.

Verificación local del ciclo 1 (2026-12-01, ya no vigente para el backend, ver REV-03): backend `manage.py test` 2885 OK (serie); `makemigrations --check` sin cambios; frontend Karma 2086 SUCCESS, `tsc` e `i18n:check` OK; ruff sobre los `.py` en conflicto: 2 E501 preexistentes en `test_guards.py` (presentes en ambas ramas).

## Review
- Ciclo 1 (2026-12-03): **FAIL** — REV-01 (2 pruebas de ventas con fecha vencida, PLAN), REV-02 (faltaba #150 de main, IMPLEMENTATION), REV-03 (resultados registrados no reproducibles, IMPLEMENTATION). Resolución de los 16 conflictos verificada sin pérdidas. Ver `docs/reviews/REV-2026-12-03-actualizar-produccion-con-main-0{1,2,3}.md`.
- Ciclo 2 (2026-12-03): **FAIL** — REV-04 (guarda de aislamiento sin `TreatmentPlanItemModel` tras #150, High) y REV-05 (resultados del backend incompletos, Low). REV-01..03 verificados como corregidos; revisión visual parcial sin regresiones.
- Ciclo 3 (2026-12-03): **PASS** sobre bca33e0f — backend 2917 OK (serie), Karma 2117 SUCCESS, lint/tsc/build/i18n/migraciones OK, sin pérdidas frente a ambas ramas (claves i18n y rutas comparadas), REV-04/05 verificados. Visual parcial sin regresiones. Notas informativas: `main` probablemente falla su propia guarda por `TreatmentPlanItemModel` (fuera de alcance); el tema oscuro de la plantilla se pierde al navegar (preexistente).

## Publicación
PR #152 listo para aprobación humana (base `produccion`); no se mergea desde el flujo. Commit posterior al revisado: solo documentación de este cierre.

Actualización (2026-12-03): merge de `main` hasta dfdbb4b6 (#153, arreglo de pruebas rotas en `main`). Único conflicto en `backend/modules/accounts/test_guards.py`, resuelto conservando los modelos de producción; el código queda idéntico al revisado (solo entran los docs de #153). `accounts.test_guards` + `sales.tests.test_api`: 93 OK.
