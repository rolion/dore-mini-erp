# TASK-tooltip-recalcular-costo-deshabilitado: Botón «Recalcular costo» deshabilitado con tooltip que explica qué habilitar

**Etapa actual:** ENGINEERING
**Veredicto de complejidad:** NEEDS_PLAN
**Diseño requerido:** NO
**Rama:** task/TASK-tooltip-recalcular-costo-deshabilitado (base: `task/TASK-empacar-bolsas-de-6-venta-detalle`, PR #143)
**Pull Request:** https://github.com/rolion/dore-mini-erp/pull/147 (base `task/TASK-empacar-bolsas-de-6-venta-detalle`, apilado sobre el #143)

## Historial de transiciones
| Fecha (UTC) | Transición | Motivo | Origen |
|---|---|---|---|
| 2026-11-28 | (nuevo) → INVESTIGATION | Task creado como subtarea del PR #143 | delivery-start |
| 2026-11-28 | INVESTIGATION → PLANNING | NEEDS_PLAN; sin diseño nuevo; decisiones resueltas con criterio (sin pregunta abierta) | delivery-start |
| 2026-11-28 | PLANNING → ENGINEERING | Specification READY; PLAN v1 y PR | delivery-start |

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
_Pendiente_

## Review
_Pendiente_

## Publicación
_Pendiente_
