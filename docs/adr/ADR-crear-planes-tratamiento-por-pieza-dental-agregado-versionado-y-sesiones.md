# ADR-crear-planes-tratamiento-por-pieza-dental-agregado-versionado-y-sesiones: Plan de tratamiento versionado, vínculo con proforma y sesiones

**Estado:** Propuesto · **Punto 6 (sesiones) reemplazado por** `ADR-registrar-ejecucion-evolucion-tratamientos-sesion-clinica-y-enmiendas` (2026-12-04)
**Task relacionado:** TASK-crear-planes-tratamiento-por-pieza-dental
**Fecha:** 2026-12-01

## Contexto
La proforma odontológica (`DentalProforma`) ya guarda pieza como texto, versiones y decisión de aceptación por línea. La atención (`Encounter`, PB-ODO-007) existe por cita pero no registra qué tratamiento se ejecutó. La tarjeta pide planificar por pieza/fase, vincular con la proforma conservando la correspondencia de ítems, ejecutar solo lo aceptado, repartir un ítem en varias sesiones y versionar sin tocar acuerdos anteriores. Todo vive en `dentistry`; `ddd.md` permite agregados nuevos dentro del módulo y fachadas para lo externo.

## Decisión
1. **Agregado `TreatmentPlan` en `modules/dentistry`** (`domain/ application/ infrastructure/ api/`), versionado como las proformas: una fila por `(company, number, version)`, número `PT-NNNNNN` por empresa con contador bloqueado. Estados: `draft → confirmed → superseded`, y `cancelled` (motivo obligatorio). Solo un borrador por número.
2. **Ítems** (`TreatmentPlanItem`): `lineage_id` (id del primer ítem; se conserva al copiar a una revisión), servicio congelado (`service_id`, nombre, precio de referencia), `piece` (entero FDI o nulo) y `surfaces` (solo con pieza, validadas con `valid_surfaces`), `phase` (1-20), `position`, `quantity` (`Decimal`), `planned_sessions` (1-99), `observations`, `proforma_line_lineage_id` (nulo hasta generar proforma). Confirmado el plan, el contenido del ítem es inmutable; solo cambia su estado clínico.
3. **Revisión:** desde un plan confirmado vigente, `revision` crea el borrador `version + 1` con los ítems copiados (bloqueados) donde se añaden ítems nuevos. Confirmarlo marca la versión anterior `superseded` y deja su contenido intacto.
4. **Generar proforma** (`proforma/`): con el plan confirmado, crea un `DentalProforma` en borrador (una línea por ítem aún sin vínculo, cantidad y precio base del servicio, pieza como `16` o `16-OD`) o, si el plan ya tiene número de proforma, su nueva versión (`new_version` de la presentada vigente) con las líneas de los ítems nuevos. Guarda en cada ítem el `proforma_line_lineage_id` (id de la línea nueva; los ítems heredados conservan el suyo). Sin ítems pendientes de vincular → 409 `nothing_to_generate`; proforma vigente no presentada o con borrador abierto → 409 con código. El plan guarda `proforma_number`.
5. **Aceptación derivada, no copiada:** el estado comercial de un ítem se calcula leyendo la instantánea de la proforma (`services.get_commitment`, líneas con `lineage_id`, `decision`, `collected`), nunca se guarda en el plan. Motivos de «no aceptado»: `no_proforma`, `proforma_not_presented`, `pending`, `rejected`, `line_missing`; cada uno devuelve el `proforma_id` para el enlace.
6. **Sesiones** (`TreatmentSession`, tabla propia): `(company, encounter, lineage_id, performed_on, notes, author)`, único por `(encounter, lineage_id)` (reintento idempotente → 200 con la misma sesión). Se registra con `POST encounters/<id>/sessions/` solo si: la atención está `in_progress` y es del mismo paciente, el ítem pertenece al plan `confirmed` vigente, no está cancelado/completado y está **aceptado** (si no, 409 `item_not_accepted` con motivo). La sesión no modifica la proforma, no marca «prestado» en Cobros ni genera asientos.
7. **Cierre de ítem** (`TreatmentItemClosure`, único por `(company, lineage_id)`): `completed` (requiere ≥1 sesión; acción explícita) o `cancelled` (motivo obligatorio, conserva sesiones, no toca proforma ni pagos). **Estado clínico derivado:** `planned` (sin sesiones ni cierre), `in_progress` (≥1 sesión), `completed`, `cancelled`; si el plan está `cancelled`, los ítems no completados se muestran `cancelled`. Un ítem no se completa por tener sesiones previstas cumplidas.
8. **Orden de bloqueos:** plan → proforma → atención (`select_for_update`); registrar sesión bloquea atención y luego el plan, y valida sin escribir en proforma, de modo que no hay ciclo.
9. **Tablas nuevas, sin FK a otros módulos** (`customer_id`, `service_id`, `professional_id`, `evaluation_id` como UUID; FK solo `TreatmentSession → EncounterModel` con `PROTECT` y entre las propias tablas del plan). Migración aditiva `0008` en `dentistry`: `dentistry_treatment_plan`, `_item`, `_counter`, `_session`, `_item_closure`; `CheckConstraint` de cantidad > 0, sesiones previstas 1-99, fase 1-20; índices `(company_id, customer_id, status)` y `(company_id, lineage_id)`.
10. **API** (`/api/dentistry/`, `required_modules = ('dentistry','customers','services')`, `CompanyClinicalPermission`): `treatment-plans/` (lista con `status`, `patient`, `q`, paginada), `patients/<id>/treatment-plans/` (GET/POST), `treatment-plans/<id>/` (GET, PUT en borrador), acciones POST `confirm`, `cancel`, `revision`, `proforma`, `items/<item_id>/complete|cancel`, y `encounters/<id>/treatment-items/` (GET ítems elegibles del paciente) y `encounters/<id>/sessions/` (POST). El `company_id` sale de la sesión; `customer_id` de la URL; el cuerpo nunca lo trae.
11. **Sin dependencias nuevas entre módulos** ni cambios en Agenda (`treatment_item_id` sigue reservado) ni Cobros. `ALLOWED_DEPENDENCIES` de `dentistry` no cambia.

## Alternativas consideradas
- **Un plan mutable con bitácora de adiciones:** más simple, pero no conserva «la versión original» que exige el AC; descartado.
- **Guardar la aceptación en el ítem:** duplica la fuente de verdad y se desincroniza al rectificar; se prefiere derivarla de la proforma.
- **Vincular proformas existentes:** descartado por el usuario (el plan genera la proforma).
- **Estado clínico guardado en el ítem y copiado entre versiones:** exige sincronizar al confirmar una revisión; el cálculo derivado por linaje evita estados contradictorios.
- **Sesión como campo de la atención:** impide varios ítems por atención y consulta por ítem; tabla propia.
- **Bloquear en Agenda el agendamiento de ítems no aceptados:** requiere ligar citas a ítems y tocar `agenda`; fuera de alcance (control al ejecutar).

## Estrategia de rollback / mitigación
Migración aditiva (tablas nuevas, sin tocar tablas existentes). Deshabilitar `dentistry` o `services` retira el acceso conservando los datos; revertir el código deja las tablas sin uso; no aplicar migración inversa destructiva con datos sin respaldo. Las proformas generadas son borradores/versiones normales y no dependen del plan. Pruebas con dos empresas, paciente ajeno/archivado, módulo deshabilitado, concurrencia (contador, sesión duplicada, revisión simultánea).

## Consecuencias
- Duplicación consciente de patrones de versionado de proforma (≈ el mismo ciclo); sin extraer abstracción compartida hasta que haya una tercera necesidad.
- Aceptación y cobro consultados en cada lectura: una consulta por plan (`get_commitment`), aceptable al volumen del consultorio.
- La situación de cobro se limita a «con movimiento» (`collected`); el estado de cuenta detallado queda en Cobros.
- Agendar sin ítem aceptado sigue siendo posible: el control ocurre al registrar la sesión.
