# TASK-precargar-servicios-desde-hallazgos: Servicio predeterminado por diagnóstico y precarga en el plan (PB-ODO-003, parte 2)

**Etapa actual:** ENGINEERING
**Veredicto de complejidad:** NEEDS_ARCHITECTURE
**Diseño requerido:** SI
**Rama:** task/TASK-precargar-servicios-desde-hallazgos
**Pull Request:** https://github.com/rolion/dore-mini-erp/pull/151
**Fuente:** https://trello.com/c/of6zeve7/10-pb-odo-003-crear-planes-de-tratamiento-por-pieza-dental

## Historial de transiciones
| Fecha (UTC) | Transición | Motivo | Origen |
|---|---|---|---|
| 2026-12-01 | (nuevo) → INVESTIGATION | La tarjeta PB-ODO-003 ganó la sección «Configuración y precarga de servicios» después de iniciar el PR #150; #150 se mergeó sin ella y esto es el resto | delivery-start |
| 2026-12-01 | INVESTIGATION → DESIGN → ARCHITECTURE → PLANNING | NEEDS_ARCHITECTURE (nueva configuración por empresa, migración, cambio en el agregado `TreatmentPlan`); 3 decisiones de negocio respondidas por el usuario | delivery-start |
| 2026-12-01 | PLANNING → ENGINEERING | Plan v1 READY | delivery-start |

## Investigación

### Requerimiento
Fuente: tarjeta de Trello PB-ODO-003 (insumo, no Specification aprobada). Continúa `TASK-crear-planes-tratamiento-por-pieza-dental` (PR #150, mergeado en `main` como `d6585a00`), que entregó el plan versionado, la generación de proforma, las sesiones y las pantallas, pero **no** la sección de la tarjeta «Configuración y precarga de servicios». Esa sección, tal como está en la tarjeta:

- Por clínica, usuarios autorizados asocian cada diagnóstico o subtipo con un **servicio predeterminado opcional** y **alternativas** del catálogo activo de esa clínica. El diagnóstico conserva el vínculo al hallazgo de PB-ODO-002, la pieza y las superficies si aplican.
- Al registrar un diagnóstico a partir de un hallazgo, **precargar** el servicio predeterminado y su precio de catálogo en el borrador de la proforma, vinculado al diagnóstico y al ítem del plan. El odontólogo revisa, cambia o quita la sugerencia. Sin asociación o con servicio inactivo, selección manual. Los hallazgos de estado sin indicación de servicio se registran sin generar líneas.
- Si cambia o se retira el hallazgo, **actualizar o retirar** la sugerencia automática sin duplicarla. Si el odontólogo ya hizo un ajuste manual, **mostrar el cambio para revisión** antes de sustituirlo. Las proformas presentadas conservan sus líneas y precios; los cambios posteriores siguen las versiones de PB-COT-002.
- Aceptación: el mismo diagnóstico en dos piezas precarga dos líneas con sus referencias; repetir el guardado no duplica; un diagnóstico sin servicio activo puede registrarse y completarse manualmente; confirmar el diagnóstico y aceptar la línea habilitan el inicio del ítem en PB-ODO-004.

Decisiones del usuario en el chat (2026-12-01):
1. La evaluación (odontograma confirmado) de referencia es **obligatoria al confirmar** el plan (el borrador puede existir sin ella). *Esto cambia el comportamiento ya mergeado, donde la evaluación es siempre opcional.*
2. La precarga ocurre **al crear el plan desde una evaluación**: cada hallazgo con servicio asociado propone un ítem; si la evaluación se enmienda, se ofrece sincronizar el borrador.
3. El servicio predeterminado se configura **por condición del catálogo del odontograma, solo administrador** (acceso clínico V1, como el resto de Odontología).
4. Camino 1 elegido por el usuario: #150 se mergea tal cual y la precarga es un task nuevo (este).

### Hechos encontrados
- `backend/modules/dentistry/domain/treatment_plan.py:92-120,134-220` — `TreatmentItem` (sin referencia al hallazgo) y `TreatmentPlan` con `evaluation_id` opcional; `confirm()` (`:187`) solo exige ≥ 1 ítem; `replace_content` (`:158`) bloquea la edición de ítems heredados; `new_revision` (`:205`) copia ítems con `replace(item, id=uuid4())`.
- `backend/modules/dentistry/application/treatment_plans.py:26-44,166-189,341-392` — `ItemInput`/`PlanInput`, `create`/`update`, `_check_references` (la evaluación, si viene, debe ser confirmada y del paciente) y `_items` (congela nombre y precio de `service_catalog`; `self.services.for_new_use`).
- `backend/modules/dentistry/application/treatment_plans.py:219-244` — `generate_proforma` crea la proforma con `LineInput(quantity, service_id, dental_piece)`: el precio sale del catálogo vigente al generar.
- `backend/modules/dentistry/infrastructure/treatment_plan_models.py:8-55` y `treatment_plan_repository.py:97` — tablas `dentistry_treatment_plan*`, `evaluation_usable()`; migración vigente `0008_treatment_plans.py`.
- `backend/modules/dentistry/infrastructure/evaluation_models.py:48-69` — `EvaluationFindingModel(piece, condition, surfaces, diagnosis, notes)`; **las enmiendas copian los hallazgos como filas nuevas** (id distinto), por lo que la correspondencia entre evaluaciones debe hacerse por clave natural `(pieza, condición, superficies)`.
- `backend/modules/dentistry/domain/odontogram_catalog.py:25-110` — condiciones `healthy`, `caries`, `filling`, `crown`, `missing`, `endodontics`, `implant`, `fracture`, `other` (provisional hasta validación clínica); `healthy` y `missing` son estados sin tratamiento.
- `backend/modules/dentistry/infrastructure/adapters.py:57-79` — `ServiceLookup.for_new_use` devuelve el servicio activo con `base_price` (`service_catalog/services.py:31`); `None` si no existe o está inactivo.
- `backend/modules/dentistry/api/urls.py:50-60` — rutas del plan; `api/treatment_plan_views.py` (serializer de plan con `evaluation_id` opcional, `treatment_plan_views.py:41`); permisos `CompanyClinicalPermission`.
- `frontend/panel_admin/src/app/features/dentistry/pages/treatment-plan-form.component.ts:56,120,151,213` — el formulario ya elige una evaluación confirmada (opcional), pero no precarga ítems; `treatment-plan-list` y `treatment-plan-detail` existentes.
- `backend/modules/sales/tests/test_boundaries.py:23` — `dentistry` ya depende de `service_catalog` y `personnel`: no hay dependencias nuevas entre módulos.
- `docs/design/design-system.md` §5 — plantillas «Formulario de configuración con pestañas» (`settings/module-settings`) y «Formulario con líneas y paso de resumen».

### Hipótesis / supuestos no confirmados
- «Diagnóstico/subtipo» = la **condición** del catálogo del odontograma (no existen subtipos hoy). El vínculo del diagnóstico al hallazgo se guarda en el ítem del plan (id del hallazgo + clave natural).
- «Borrador de la proforma»: con el modelo vigente la proforma se genera desde el plan confirmado. La precarga se materializa en **el borrador del plan** (servicio y precio de catálogo, con el hallazgo de origen), y «Generar proforma» lleva esas líneas al borrador de proforma con el precio de catálogo vigente. Nada se escribe en una proforma presentada.
- `healthy` y `missing` no admiten servicio predeterminado (estados sin indicación); resto de condiciones, sí. Es provisional, igual que el catálogo.
- Ajuste manual = el odontólogo cambió el servicio (distinto del predeterminado vigente) de un ítem sugerido; cantidad/fase/sesiones/observaciones son datos propios del plan y no cuentan como ajuste.

### Módulos y dependencias relacionadas
Solo `dentistry` (configuración nueva + cambios en `TreatmentPlan`); lee `service_catalog` y `Evaluation` como hoy. `agenda`, `receivables`, `quotations` sin cambios.

### Implementaciones similares existentes
Configuración por empresa con listados y diálogo (`inventory/pages/inventory-configuration`), `ServiceLookup`, `_items` del plan, evaluaciones y su enmienda.

### Comportamiento actual
El plan se arma a mano ítem por ítem; no hay servicio por diagnóstico, ni precarga, ni vínculo ítem ↔ hallazgo, ni sincronización con evaluaciones enmendadas; confirmar no exige evaluación.

### Restricciones
`CLAUDE.md`: `Decimal`, `company_id`, i18n es/en/pt, módulos solo por fachada, migraciones nuevas (no editar `0008`), sin dependencias nuevas, backend autoridad; `docs/architecture/ddd.md` (estados por métodos del agregado; serializers solo forma).

### Riesgos identificados
Cambio de comportamiento de «confirmar» (plan sin evaluación ya no se confirma; los planes existentes no se tocan); correspondencia entre evaluaciones por clave natural (dos hallazgos idénticos en una misma pieza no existen: INV-05 de PB-ODO-002); catálogo clínico provisional; idempotencia al sincronizar.

### Veredicto de complejidad
**NEEDS_ARCHITECTURE** — nueva configuración por empresa con migración, cambios en el agregado versionado `TreatmentPlan`, regla de sincronización con evaluaciones y cambio de una regla ya mergeada.

### Diseño requerido
**SI** — pantalla de configuración, panel de precarga en el formulario y diálogo de revisión de cambios.

## Diseño
Ver [DDR-precargar-servicios-desde-hallazgos-configuracion-y-precarga](../design/DDR-precargar-servicios-desde-hallazgos-configuracion-y-precarga.md).

## Arquitectura
Ver [ADR-precargar-servicios-desde-hallazgos-servicio-por-condicion-y-sugerencias](../adr/ADR-precargar-servicios-desde-hallazgos-servicio-por-condicion-y-sugerencias.md).

## Plan
[PLAN-2026-12-01-precargar-servicios-desde-hallazgos](../plans/PLAN-2026-12-01-precargar-servicios-desde-hallazgos.md) v1 · COMPLETO · Specification readiness: READY.

## Implementación
_Pendiente_

## Review
_Pendiente_

## Publicación
_Pendiente_
