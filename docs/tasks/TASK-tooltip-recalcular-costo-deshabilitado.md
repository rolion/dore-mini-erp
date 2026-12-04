# TASK-tooltip-recalcular-costo-deshabilitado: Botón «Recalcular costo» deshabilitado con tooltip que explica qué habilitar

**Etapa actual:** REVIEW
**Veredicto de complejidad:** NEEDS_PLAN
**Diseño requerido:** NO
**Rama:** task/TASK-tooltip-recalcular-costo-deshabilitado (base: `produccion`; nació apilada sobre el PR #143, ya mergeado)
**Pull Request:** https://github.com/rolion/dore-mini-erp/pull/147 (base `produccion`)

## Historial de transiciones
| Fecha (UTC) | Transición | Motivo | Origen |
|---|---|---|---|
| 2026-11-28 | (nuevo) → INVESTIGATION | Task creado como subtarea del PR #143 | delivery-start |
| 2026-11-28 | INVESTIGATION → PLANNING | NEEDS_PLAN; sin diseño nuevo; decisiones resueltas con criterio (sin pregunta abierta) | delivery-start |
| 2026-11-28 | PLANNING → ENGINEERING | Specification READY; PLAN v1 y PR | delivery-start |
| 2026-12-03 | ENGINEERING → REVIEW | Implementación completa; rama actualizada con `produccion` (squash del #143 y merge de `main` #152) y PR reapuntado a `produccion` | delivery-build |

## Investigación

### Requerimiento
Pedido del usuario (`/delivery-start`): «Cuando el botón de recalcular costeo está deshabilitado agrega un tooltip que indique que necesitamos habilitar para que el botón esté enable, trabájalo en una subtarea». Insumo: el botón «Recalcular costo» nació en el PR #143 (AC-11, UI-04).

### Hechos encontrados
- `frontend/panel_admin/src/app/features/production/pages/order-detail/order-detail.component.html:34-36` — hoy el botón **no se muestra** si `order.canRecost` es falso; solo se deshabilita mientras corre (`[disabled]="recosting"`). No existe un estado «deshabilitado por falta de requisitos».
- `backend/modules/production/application/orders.py:231` — `ProductionOrders.can_recost(order, packings) -> bool` mezcla en un booleano cuatro causas: orden sin lote, sin costos vacíos, Costeo no habilitado/valorizado y falta de promedio de algún producto.
- `backend/modules/production/api/order_views.py:143,172` — el detalle devuelve solo `can_recost` (bool); el frontend no puede saber **por qué** no se puede.
- `backend/modules/production/infrastructure/adapters.py:224-228` — `CostingGateway._active()` = módulo habilitado **y** valoración adoptada; no distingue entre ambos casos.
- `frontend/.../reporting/pages/dashboard/dashboard.component.html:57` — precedente de tooltip con `NgbTooltip` (`[ngbTooltip]`, import en el componente).
- `docs/design/design-system.md` — sin sección de tooltips; el patrón de ayuda en botones deshabilitados no está definido.
- Un botón `disabled` no dispara eventos de ratón ni de foco: el tooltip debe ir en un contenedor (`span`), no en el `button`.

### Hipótesis / supuestos no confirmados
- «Habilitar» se entiende como lo que falta para poder calcular: habilitar el módulo Costeo, adoptar su valoración inicial o registrar el costo de un producto. No se pidieron textos exactos.
- El botón deshabilitado solo debe verse cuando **hay algo que recalcular** (orden con lote y costo vacío en el lote o en un empaque); en órdenes sin lote o ya costeadas sigue oculto.

### Módulos y dependencias relacionadas
`production` (caso de uso, vista, adaptador de Costeo) y `costing`/`modularity` solo por las fachadas ya usadas (`module_gate`, `costing.services`). Frontend: detalle de la orden.

### Implementaciones similares existentes
Estado «bloqueado» con motivo en `can_release`/`release-hint` del mismo detalle (`order-detail.component.html:36-38`): texto bajo el botón cuando aún no se cumple el mínimo.

### Comportamiento actual
Si Costeo no está habilitado o falta algún promedio, el botón simplemente no aparece y la persona no sabe que existe la acción ni qué hacer.

### Restricciones
Sin migraciones; cambio de contrato API solo **aditivo**; textos en es/en/pt (`i18n:check`); sin texto hardcodeado; pruebas Karma con `provideTestTranslations()`.

### Riesgos identificados
- Tooltips no se ven en pantallas táctiles (sin hover): se activa también con clic/foco y se agrega `aria-label`/descripción accesible.
- Mostrar un botón deshabilitado en empresas que nunca usarán Costeo puede ser ruido; se acota a órdenes con lote y costo vacío.

### Veredicto de complejidad
**NEEDS_PLAN** — cambio acotado en un solo módulo; agrega un campo aditivo al contrato y un estado de UI, sin decisión arquitectónica nueva.

### Diseño requerido
**NO** — ajuste menor de un botón existente (estado deshabilitado + tooltip) sobre el patrón del propio detalle; se documenta en el PLAN (UI-01).

## Diseño
No aplica (ver UI-01 del PLAN).

## Arquitectura
No aplica según veredicto.

## Plan
`docs/plans/PLAN-2026-11-28-tooltip-recalcular-costo-deshabilitado.md` (v1, COMPLETO, READY).

## Implementación
**Resumen.** El detalle de la orden devuelve `recost_blocker` y el botón «Recalcular costo» se muestra deshabilitado con un tooltip que dice qué falta habilitar.

- **Backend** (`production`):
  - `CostingGateway.availability()` distingue `disabled | not_valued | active` (paso 1; INV-02).
  - `ProductionOrders.recost_availability(order, packings) -> RecostAvailability(can, blocker)` aplica la prioridad `costing_disabled` → `costing_not_valued` → `missing_average`; la vista usa su `can` como `can_recost`, que conserva su significado; se quitaron `can_recost()` y `CostGateway.is_active()`, que quedaron sin uso (REV-02) (paso 2; INV-01, INV-02; AC-01..AC-05; EDGE-01, EDGE-02).
  - La vista de detalle expone `recost_blocker` (aditivo, solo en el detalle) junto a `can_recost`; `POST …/recost/` no cambia (paso 3; API-01; INV-03).
- **Frontend** (`features/production`):
  - `Order.recostBlocker` y su mapeo en `orders-api.service.ts`.
  - En `order-detail`, con motivo el botón va `disabled` (`tabindex=-1`) dentro de un `span` enfocable con `NgbTooltip` (`triggers="hover focus"`, `container="body"`; un clic o toque abre el tooltip al enfocar el contenedor, REV-04). El `span` es el control accesible: `role="button"`, `aria-disabled="true"` y `aria-label` con el motivo; el botón interno queda `aria-hidden` (REV-01). El getter `recostTooltip` traduce cada motivo con `tr()` y usa un texto genérico para motivos desconocidos (paso 5; UI-01; AC-06, AC-07; EDGE-03).
  - Textos `PRODUCTION.ORDERS.RECOST.BLOCKED.*` en es/en/pt.
- **Pruebas.**
  - API (`OrderRecostApiTests`): Costeo deshabilitado, sin valoración, sin promedio de insumo, sin promedio de bolsa con lote costeado, todo disponible y sin lote, y `recost_blocker` solo en el detalle.
  - Dominio/aplicación (`RecostAvailabilityTests`): prioridad de motivos, EDGE-01 y nada que recalcular.
  - Karma (`order-pages.spec.ts`, `orders-api.service.spec.ts`): botón habilitado, deshabilitado con texto por motivo, genérico, oculto, contenedor enfocable y mapeo.

**Desviaciones respecto al plan**
- Se agregaron pruebas unitarias en `production/tests/test_packing_domain.py`, que no figuraba en «Files/components affected». La regla de motivos se prueba también sin HTTP, con un doble de `CostGateway`, para cubrir la prioridad y EDGE-01 de forma directa.
- La rama nació apilada sobre el PR #143. Tras su merge con squash se actualizó con `origin/produccion`. Los conflictos (consecuencia del squash, no de cambios reales) se resolvieron tomando `produccion` y reaplicando solo el parche de esta subtarea. Frente a `produccion` el diff son 16 archivos.

**Deuda técnica.** Ninguna nueva. Ninguna. El patrón «acción secundaria bloqueada con tooltip» quedó documentado en `docs/design/design-system.md` (REV-03).

**UI.** Pantalla de detalle de la orden (patrón de detalle de `design-system.md`). Se reutilizó `NgbTooltip`, como en el dashboard de `reporting`, y el estilo `btn-light` del botón existente. No se crearon componentes compartidos.

**Verificación propia** (no es el Quality Gate), tras actualizar con `produccion` el 2026-12-03:
- Backend: `modules.production`, `modules.costing`, `modules.sales.tests.test_boundaries` y `modules.accounts`, 329 OK. `ruff` y `flake8` sin avisos en los `.py` cambiados.
- Frontend: Karma 2122 OK; `i18n:check` 0 faltantes; `npm run lint` limpio; `npm run build` OK.

## Review
_Pendiente_

## Publicación
_Pendiente_
