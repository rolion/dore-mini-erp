# TASK-arreglar-pruebas-rotas-main: arreglar 3 pruebas del backend rotas en main

**Etapa actual:** PUBLISH
**Veredicto de complejidad:** TRIVIAL_FIX
**Diseño requerido:** NO
**Rama:** task/TASK-arreglar-pruebas-rotas-main
**Pull Request:** https://github.com/rolion/dore-mini-erp/pull/153

## Historial de transiciones
| Fecha (UTC) | Transición | Motivo | Origen |
|---|---|---|---|
| 2026-12-03 | (nuevo) → INVESTIGATION | Task creado | delivery-start |
| 2026-12-03 | INVESTIGATION → ENGINEERING | TRIVIAL_FIX: solo pruebas | delivery-start |
| 2026-12-03 | ENGINEERING → REVIEW | Pruebas ajustadas, PR #153 abierto | delivery-build |
| 2026-12-03 | REVIEW → PUBLISH | Quality Gate PASS (qa-gate) | delivery-publish |

## Investigación

### Requerimiento
Arreglar en `main` las 3 pruebas del backend que fallan hoy (detectadas por el Quality Gate del PR rolion/dore-mini-erp#152 sobre `produccion`, con código idéntico en `main`), en un PR mínimo con base `main`, sin traer la app `production`. Cada merge a `main` despliega, así que el cambio debe tocar solo esas pruebas.

### Hechos encontrados
- Ejecutado en el worktree (`config.settings.test`, en serie): `manage.py test modules.sales.tests.test_api modules.accounts.test_guards` → 93 pruebas, 3 FAIL.
- `backend/modules/sales/tests/test_api.py:512,516,519` — `EditTests.test_patch_changes_details` y `test_customer_and_delivery_date_can_be_cleared` fijan `expected_delivery_date='2026-12-01'`; el pedido se crea con la fecha de hoy (2026-12-03), así que el dominio responde 400 «La entrega prevista no puede ser anterior a la fecha del pedido.». Las pruebas caducaron con el calendario, no hay regresión de producto.
- `backend/modules/sales/tests/test_api.py:1,7` — `timedelta` y `timezone` ya están importados.
- `backend/modules/accounts/test_guards.py:8-10,40-45` — `CHILD_MODELS` y el mapa `parents` no incluyen `dentistry.TreatmentPlanItemModel`; `test_every_root_business_table_has_company_id` falla con `['dentistry.TreatmentPlanItemModel'] != []`.
- `backend/modules/dentistry/infrastructure/treatment_plan_models.py:35-37` — `TreatmentPlanItemModel` (agregado en #150) no tiene `company_id` y cuelga de `plan = ForeignKey(TreatmentPlanModel)`, que sí tiene `company_id` (constraints/índices en las líneas 29-32): es una tabla hija como `DentalProformaLineModel`.

### Hipótesis / supuestos no confirmados
- Ninguna.

### Comportamiento actual
Suite del backend en rojo en `main` por 3 pruebas; el código de producto se comporta como se espera.

### Restricciones
- Solo archivos de prueba; nada de la app `production` (no existe en `main`). Archivos con CRLF.

### Riesgos identificados
- Merge a `main` despliega; al ser solo pruebas no cambia el comportamiento desplegado.

### Veredicto de complejidad
**TRIVIAL_FIX** — Ajustes de datos de prueba y de una lista de declaración en una guarda; sin lógica de negocio, contrato, modelo, migraciones ni permisos.

### Diseño requerido
**NO** — Solo backend, solo pruebas.

## Diseño
_No aplica_

## Arquitectura
_No aplica según veredicto_

## Plan
TRIVIAL_FIX, sin PLAN:
1. `test_api.py`: en ambas pruebas de `EditTests`, `delivery = (timezone.localdate() + timedelta(days=30)).isoformat()` usado en el PATCH, la aserción y el `create`.
2. `test_guards.py`: agregar `dentistry.TreatmentPlanItemModel` a `CHILD_MODELS` y `('plan', 'dentistry.TreatmentPlanModel')` a `parents`.
3. Verificación: suite completa del backend en serie en verde; ruff/flake8 sin avisos nuevos en lo cambiado.

## Implementación
- Paso 1: `backend/modules/sales/tests/test_api.py` — en `EditTests.test_patch_changes_details` y `test_customer_and_delivery_date_can_be_cleared`, `delivery = (timezone.localdate() + timedelta(days=30)).isoformat()` en el PATCH, la aserción y el `create`.
- Paso 2: `backend/modules/accounts/test_guards.py` — `dentistry.TreatmentPlanItemModel` en `CHILD_MODELS` y `('plan', 'dentistry.TreatmentPlanModel')` en `parents`.
- Sin desviaciones del plan. Sin cambios de producto, migraciones ni dependencias. CRLF respetado.
- Lint en lo cambiado: los 4 E501 que reportan ruff/flake8 en estos archivos ya existían en `main` (líneas no tocadas); ninguno nuevo.
- Deuda observada (fuera de alcance): otras pruebas con fechas fijas podrían caducar igual; no se revisaron.

## Review
**PASS** (subagente `qa-gate`). Suite backend completa en serie: `Ran 2690 tests` / `OK`. ruff/flake8: 0 avisos nuevos (los 4 E501 existen igual en `origin/main`, en líneas no tocadas). bandit: exit 0. Alcance: 2 pruebas + TASK, CRLF conservado. Frontend, build y npm audit no aplican (sin cambios).
- Hallazgo Low, no bloqueante: [REV-2026-12-03-arreglar-pruebas-rotas-main-01](../reviews/REV-2026-12-03-arreglar-pruebas-rotas-main-01.md) — otras fechas fijas en `test_api.py`.

## Publicación
PR #153 listo para aprobación humana (base `main`). No se mergea: cada merge a `main` despliega a producción. Sin cambios sensibles (solo pruebas).
