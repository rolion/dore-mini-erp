# ADR-precargar-servicios-desde-hallazgos-servicio-por-condicion-y-sugerencias: Servicio por condición y sugerencias en el plan

**Estado:** Reemplazado (decisión 1, configuración por condición) por `ADR-precargar-servicios-desde-hallazgos-diagnostico-unica-fuente` (v4); el resto sigue vigente
**Task relacionado:** TASK-precargar-servicios-desde-hallazgos
**Fecha:** 2026-12-01

## Contexto
PB-ODO-003 pide asociar diagnósticos con servicios y precargar sugerencias desde los hallazgos de una evaluación. El plan versionado (ADR `…agregado-versionado-y-sesiones`) ya existe en `dentistry`; las enmiendas de evaluación copian hallazgos con ids nuevos; la proforma se genera desde el plan confirmado.

## Decisión
1. **Configuración por empresa y condición** en `dentistry`: tabla `dentistry_service_default(company_id, condition, default_service_id NULL)` única por `(company_id, condition)` y tabla hija `dentistry_service_default_alternative(default, service_id, position)`. Solo UUID de servicio (sin FK entre módulos); la validez («activo, de la empresa») se comprueba al guardar con `ServiceLookup.for_new_use` y al sugerir. Lógica pura en `domain/service_defaults.py`; caso de uso `ServiceDefaultsService`; API `GET|PUT /api/dentistry/service-defaults/` (reemplazo completo, idempotente). Las condiciones `healthy` y `missing` no admiten servicio.
2. **Sugerencia = función pura** `suggest_items(findings, defaults, services)` que, por cada hallazgo de pieza de una evaluación confirmada con servicio predeterminado activo, devuelve un ítem propuesto (servicio, precio de catálogo, pieza, superficies, cantidad 1, fase 1, sesiones 1) más la lista de hallazgos **sin servicio** (para selección manual). Se expone en solo lectura (`GET patients/<id>/treatment-plans/suggestions/?evaluation_id=`) para que el odontólogo la revise antes de guardar; el backend vuelve a validarla al guardar.
3. **Vínculo ítem ↔ hallazgo** en el ítem: `finding_id` (hallazgo de la evaluación de referencia), `finding_key` (`pieza|condición|superficies`, clave natural que sobrevive a las enmiendas), `source` (`manual`|`suggested`) y `adjusted` (el servicio difiere del predeterminado). Restricción: un `finding_key` sugerido no se repite dentro del plan (idempotencia: repetir el guardado no duplica). Dos piezas ⇒ dos claves ⇒ dos ítems.
4. **Plan** guarda `dismissed_finding_keys` (JSON de claves): al quitar un ítem sugerido de un borrador su clave se recuerda para que la sincronización no lo vuelva a proponer.
5. **Sincronización con la evaluación** (solo plan en borrador; los ítems heredados de una versión anterior nunca se tocan): `GET|POST treatment-plans/<id>/evaluation-sync/`. Compara la evaluación vigente del paciente (la confirmada más reciente de la cadena de enmiendas de la de referencia) contra los ítems sugeridos por clave natural: **agrega** los hallazgos nuevos con servicio (salvo descartados), **retira** los ítems sugeridos no ajustados cuyo hallazgo desapareció o cambió, y devuelve para **revisión** los ajustados (`keep`|`remove` por ítem en `resolutions`; sin resolución ⇒ 409 `review_required`). Al aplicar, `evaluation_id` del plan pasa a la nueva evaluación. Idempotente.
6. **Confirmar** exige `evaluation_id` (evaluación confirmada del paciente): error por campo `evaluation_id`. No afecta planes ya confirmados ni su revisión.
7. **Proforma:** sin cambios de modelo. `generate_proforma` sigue creando líneas con el precio de catálogo vigente; el vínculo con el hallazgo vive en el ítem del plan. Las proformas presentadas no se tocan.
8. **Permisos:** `CompanyClinicalPermission` (admin en V1) y `required_modules = ('dentistry','customers','services')`, como el resto del plan.

## Alternativas consideradas
- *Precarga al confirmar cada evaluación (automática)*: rechazada por el usuario; crea planes no pedidos y exige reconciliarlos.
- *Escribir las sugerencias directo en un borrador de proforma*: obliga a una proforma antes del plan confirmado, rompe la correspondencia ítem↔línea ya mergeada.
- *Vincular por `finding_id` solamente*: se rompe con cada enmienda (ids nuevos); se usa la clave natural.
- *Configuración como columnas del catálogo de servicios*: acopla `service_catalog` con el catálogo clínico de Odontología.

## Estrategia de rollback / mitigación
Migración aditiva (tablas nuevas y columnas con valor por defecto en `dentistry_treatment_plan*`); revertir el código deja los datos sin uso. «Confirmar exige evaluación» es solo regla de dominio: revertible sin migración; los planes confirmados no se alteran.

## Consecuencias
Más lógica en `TreatmentPlan` (claves de hallazgo, descartes). La sugerencia depende del catálogo clínico provisional (`healthy`/`missing` sin servicio). Un hallazgo cuya condición cambia entre evaluaciones se trata como «retirado + nuevo».
