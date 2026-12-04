# ADR-precargar-servicios-desde-hallazgos-diagnostico-unica-fuente: El catálogo de diagnósticos es la única fuente del servicio sugerido

**Estado:** Propuesto
**Task relacionado:** TASK-precargar-servicios-desde-hallazgos
**Fecha:** 2026-12-03
**Reemplaza a:** `ADR-precargar-servicios-desde-hallazgos-servicio-por-condicion-y-sugerencias` (decisión 1, configuración por condición) y la decisión 4 de `ADR-precargar-servicios-desde-hallazgos-catalogo-de-diagnosticos` (respaldo por condición y alternativas). El resto de ambos ADR (sugerencias como función pura, ítems vinculados al hallazgo, sincronización, confirmar con evaluación, catálogo e importación) sigue vigente.

## Contexto
Con el catálogo de diagnósticos (pieza + condición + superficies + texto, con servicio opcional), la pantalla «Servicios por condición» quedó como respaldo poco visible: no se relaciona con la pieza ni la superficie y confundía el origen de las sugerencias. El usuario decidió (2026-12-03, «opción B») retirarla y dejar el catálogo de diagnósticos como única fuente.

## Decisión
1. **Servicio resuelto = el del diagnóstico** del catálogo si existe y está activo; si no, no hay servicio resuelto. `resolve`/`suggest`/`compute_sync` dejan de recibir reglas. Un hallazgo sin servicio resuelto va a «sin servicio» con motivo `no_diagnosis_service` (o `state_only` para `healthy`/`missing`). Desaparecen `no_default` y `service_inactive`.
2. **Sin alternativas sugeridas**: la respuesta de sugerencias ya no trae `alternatives`; en el plan el odontólogo puede elegir cualquier servicio activo del catálogo (como ya podía). `adjusted` compara con el servicio resuelto; si no hay, cualquier servicio elegido es ajuste.
3. **Se retiran** la API `GET|PUT /api/dentistry/service-defaults/`, el caso de uso `ServiceDefaultsService`, su repositorio y la pantalla `treatment-plans/servicios` (con su botón y claves i18n).
4. **Sin migración**: los modelos `ServiceDefaultModel` y `ServiceDefaultAlternativeModel` y sus tablas se conservan sin uso. Los datos configurados no se pierden y el cambio se revierte con solo restaurar el código. Eliminar las tablas queda como limpieza posterior con su propia migración.

## Alternativas consideradas
- **Mantener la pantalla y explicarla como respaldo** (opción A): menor cambio, pero mantiene dos fuentes y la confusión que motivó la decisión. Descartada por el usuario.
- **Eliminar las tablas ahora**: borra configuración existente sin necesidad y hace irreversible el cambio dentro del PR. Pospuesta.

## Estrategia de rollback / mitigación
Revertir el commit restaura pantalla, API y respaldo; las tablas y sus datos siguen intactos. Las clínicas que dependían solo de la configuración por condición deben registrar el servicio en sus diagnósticos (importación CSV o sección «Diagnóstico»); mientras tanto esos hallazgos aparecen en «Hallazgos sin servicio» y se agregan a mano.

## Consecuencias
- Hallazgos sin diagnóstico escrito nunca generan sugerencia: el doctor debe usar el catálogo para aprovechar la precarga.
- Quedan dos tablas sin uso hasta la limpieza.
