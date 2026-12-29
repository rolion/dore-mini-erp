# PLAN-2026-11-28-tooltip-recalcular-costo-deshabilitado (v1)

**Task:** TASK-tooltip-recalcular-costo-deshabilitado · **Modo:** COMPLETO · **Specification readiness:** READY
**DDRs / ADRs:** Ninguno

## Objective
Mostrar el botón «Recalcular costo» deshabilitado, con un tooltip que explique qué hay que habilitar, cuando la orden tiene costos vacíos pero Costeo todavía no puede calcularlos.

## Context
El botón nació en el PR #143 (AC-11, UI-04) y hoy se oculta si no se puede usar. Ver `docs/tasks/TASK-tooltip-recalcular-costo-deshabilitado.md`.

# Specification

## Current behavior
- El botón solo aparece si `can_recost` es verdadero; si no, no hay rastro de la acción (`order-detail.component.html:34`).
- `can_recost` es un bool sin motivo (`orders.py:231`, `order_views.py:172`).

## Expected behavior
Cuando la orden tiene lote y algún costo vacío (lote o empaque) y Costeo no puede calcularlo, el detalle muestra «Recalcular costo» **deshabilitado** y, al pasar el cursor, enfocar o tocar, un tooltip dice qué falta habilitar. Cuando se puede, el botón está habilitado como hoy. Si no hay nada que recalcular (sin lote o todo costeado), el botón sigue oculto.

## Domain rules / invariants
- INV-01 `can_recost` conserva su significado exacto (hay costos vacíos **y** Costeo puede calcularlos). Es la única fuente de la regla (`ProductionOrders`).
- INV-02 Motivo de bloqueo (`recost_blocker`), solo si hay costos vacíos y `can_recost` es falso, por prioridad: `costing_disabled` (módulo Costeo no habilitado) → `costing_not_valued` (sin valoración inicial adoptada) → `missing_average` (falta el costo promedio de un insumo, o de la bolsa/etiqueta/producto granel necesarios para costear los empaques). Con `can_recost` verdadero, o sin nada que recalcular, es `null`.
- INV-03 El backend sigue siendo la barrera: `POST …/recost/` valida igual que antes (409 `cost_unavailable`); el frontend no habilita nada por su cuenta.

## Acceptance criteria
- AC-01 El detalle devuelve `recost_blocker` con el motivo de INV-02 (o `null`); `can_recost` no cambia de significado.
- AC-02 Orden con lote y sin costo, con Costeo **deshabilitado** → `can_recost=false`, `recost_blocker='costing_disabled'`.
- AC-03 Con Costeo habilitado pero **sin valoración adoptada** → `costing_not_valued`.
- AC-04 Con Costeo valorizado pero **sin promedio de un insumo** (o de bolsa/etiqueta con el lote ya costeado y un empaque pendiente) → `missing_average`.
- AC-05 Con todo disponible → `can_recost=true`, `recost_blocker=null`; sin lote o todo costeado → ambos nulos/falsos y el botón oculto.
- AC-06 En el frontend, con `recostBlocker` presente el botón se muestra **deshabilitado**, dentro de un contenedor con tooltip cuyo texto es el del motivo (es/en/pt); con `canRecost` el botón está habilitado y sin tooltip; sin ninguno, oculto.
- AC-07 El tooltip es alcanzable por teclado y táctil (contenedor enfocable, se abre con hover, foco y clic) y el botón expone el motivo accesible (`aria-describedby`/`aria-label`).

## Edge cases / Error cases
- EDGE-01 Orden sin consumo registrado (sin insumos con cantidad): sin costo posible → `missing_average`.
- EDGE-02 Lote costeado y empaque pendiente cuando falta el promedio del producto granel o de la bolsa/etiqueta → `missing_average`.
- EDGE-03 Valor de motivo desconocido (backend más nuevo que el frontend): el botón se muestra deshabilitado con un texto genérico.

## Authorization / permissions
Sin cambios: usuario autenticado con empresa y módulo `production` (`required_modules`).

## API contract
- API-01 `GET /api/production-orders/<id>/` agrega (aditivo, solo en el detalle) `recost_blocker: 'costing_disabled' | 'costing_not_valued' | 'missing_average' | null`. Compatible hacia atrás. `can_recost` y `POST …/recost/` no cambian.

## UI behavior
- UI-01 En las acciones de la orden, «Recalcular costo» (`btn-light`) se muestra deshabilitado con tooltip (`NgbTooltip`) en un `span` enfocable (un botón `disabled` no recibe hover/foco). Textos: Costeo no habilitado («Habilita el módulo Costeo en Ajustes para poder recalcular el costo»), sin valoración («Adopta la valoración inicial en Costeo…»), falta promedio («Falta el costo promedio de algún producto…»), y uno genérico para motivos desconocidos.

## Non-functional requirements
Sin consultas nuevas por orden fuera del detalle; textos en es/en/pt; accesibilidad básica del tooltip.

## Out of scope
Cambiar cuándo se calcula el costo, el cálculo del promedio, o un asistente para habilitar Costeo; mostrar el motivo cuando no hay nada que recalcular; tooltips en otras pantallas.

## Open questions
Textos exactos del tooltip (decididos con criterio; se ajustan sin cambiar la Specification).

# Test Specification

## Unit tests
Dominio/aplicación: la regla de motivos de `ProductionOrders` (vía API, ver abajo); formateo de motivo → clave de texto en el componente.

## Integration tests
API (`OrderRecostApiTests`): AC-01..AC-05 y EDGE-01/02 con Costeo deshabilitado, sin valoración, sin promedio de insumo, sin promedio de bolsa con lote costeado, todo disponible y sin lote. Karma: AC-06/07 y EDGE-03 en `order-pages.spec.ts` y mapeo en `orders-api.service.spec.ts`.

## E2E
NO — flujo de un botón cubierto por API + componente; sin flujo crítico de punta a punta.

## Regression tests
Las pruebas existentes de `recost`, `can_recost` y del botón siguen pasando (AC-11 del PR #143).

## Acceptance criteria mapping
| AC | Verification |
|---|---|
| AC-01 | API: campo presente en el detalle; servicio Karma: mapeo |
| AC-02 | API: Costeo deshabilitado → `costing_disabled` |
| AC-03 | API: módulo habilitado sin adopción → `costing_not_valued` |
| AC-04 | API: sin promedio de insumo / de bolsa con lote costeado → `missing_average` |
| AC-05 | API: disponible, sin lote y todo costeado |
| AC-06 | Karma: botón habilitado, deshabilitado con texto por motivo, oculto; `i18n:check` |
| AC-07 | Karma: contenedor enfocable y descripción accesible |

# Implementation Plan

## Architecture considerations
Se mantiene la regla en `ProductionOrders` (una sola fuente, REV-03 del PR #143). Se reemplaza `can_recost -> bool` por una consulta que devuelve `(can_recost, blocker)`; la vista solo formatea.

## Proposed solution
`ProductionOrders.recost_availability(order, packings) -> RecostAvailability(can, blocker)`; `CostingGateway.availability()` distingue `disabled | not_valued | active`. La vista expone `can_recost` y `recost_blocker`. El componente muestra el botón si `canRecost || recostBlocker` y lo deshabilita si hay motivo.

## Files/components affected
- Backend: `production/application/orders.py`, `production/infrastructure/adapters.py`, `production/api/order_views.py`, `production/tests/test_packing_api.py`.
- Frontend: `features/production/{models/order.ts, services/orders-api.service.ts, pages/order-detail/*}`, specs y i18n `es/en/pt`.
- Docs: este PLAN y el TASK.

## Implementation steps
1. Gateway: `availability()` (INV-02).
2. Caso de uso: `recost_availability` y adaptar `can_recost` (INV-01, INV-02; AC-01..05).
3. Vista y contrato: `recost_blocker` (API-01).
4. Pruebas de API (AC-02..05, EDGE-01/02).
5. Frontend: modelo, servicio, botón deshabilitado con tooltip y textos (UI-01; AC-06/07; EDGE-03).
6. Lint, `i18n:check`, Karma, `ng build`, suites de backend por módulo.

## Database / migrations
Ninguna.

## Risks
Tooltip táctil (mitigado con clic/foco); más consultas en el detalle (una lectura de módulo/adopción que ya se hacía).

## New dependencies
Ninguna (`NgbTooltip` ya está en `@ng-bootstrap/ng-bootstrap`).
