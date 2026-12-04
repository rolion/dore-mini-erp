# PLAN-2026-12-04-registrar-ejecucion-evolucion-tratamientos (v1)

**Task:** TASK-registrar-ejecucion-evolucion-tratamientos · **Modo:** COMPLETO · **Specification readiness:** READY
**DDRs / ADRs:** `docs/design/DDR-registrar-ejecucion-evolucion-tratamientos-sesion-y-evolucion.md`, `docs/adr/ADR-registrar-ejecucion-evolucion-tratamientos-sesion-clinica-y-enmiendas.md`

## Objective
Registrar, desde la atención odontológica, una sesión clínica con una o más intervenciones sobre ítems aceptados del plan (borrador → confirmación inmutable con ejecutor), con enmiendas que conservan el original y una evolución cronológica del paciente, restringido a profesionales con especialidad vinculados al usuario y sin efectos de cobro.

## Context
Ver TASK (investigación y decisiones del usuario del 2026-12-04). Extiende el registro de sesiones de PB-ODO-003 (`register_session`), que se reemplaza.

# Specification

## Domain context
Bounded context `dentistry` (plan de tratamiento, atención, proforma odontológica). Lectura de `personnel` (vínculo usuario ↔ profesional, especialidades) por fachada. `agenda` y `customers` solo lectura (ya integrados). `receivables`/`accounting` no intervienen.

## Ubiquitous language
| Término | Significado | Fuente |
|---|---|---|
| Sesión (clínica) | Registro clínico de una atención: fecha/hora, ejecutor, intervenciones; una por atención | Tarjeta PB-ODO-004, ADR punto 1 |
| Intervención | Lo realizado sobre un ítem del plan dentro de una sesión (pieza/superficies, procedimiento, evolución, resultado, avance) | Tarjeta |
| Profesional ejecutor | Profesional vinculado al usuario que confirma la sesión | Decisión 2 del usuario |
| Médico con especialidad | Usuario con acceso clínico vinculado a un profesional activo con ≥1 especialidad activa | Decisión 1 del usuario |
| Enmienda | Corrección de una intervención confirmada con motivo, autor y fecha; conserva el original | Tarjeta |
| Iniciar tratamiento | Agregar a la sesión la primera intervención de un ítem aceptado | Tarjeta |
Inconsistencia declarada: en código, la tabla `dentistry_treatment_session` (PB-ODO-003) pasa a guardar **intervenciones**.

## Current behavior
- `application/treatment_plans.py:288-318` registra una sesión definitiva por (atención, ítem) con nota ≤500; sin borrador, ejecutor, enmiendas ni permiso de profesional.
- `domain/treatment_plan.py:130-136`: `in_progress` con ≥1 sesión. `complete_item` (`:259-268`) exige ≥1 sesión.
- `application/encounters.py:88-97`: finalizar bloquea solo por odontograma en borrador.

## Expected behavior
Desde una atención en progreso, un médico con especialidad arma una sesión (borrador) con intervenciones de ítems elegibles, la guarda, la confirma tras ver el resumen y el aviso de inmutabilidad; la confirmación fija ejecutor y autor, pasa a En curso los ítems y completa los marcados «Completa el tratamiento». Después solo se enmiendan intervenciones con motivo. La evolución lista las sesiones confirmadas del paciente con intervenciones y enmiendas. Ningún paso modifica proformas, saldos, cobros ni asientos.

## Domain rules / invariants
- **INV-01 (nueva)** Una atención tiene a lo sumo una sesión; una sesión tiene a lo sumo una intervención por linaje de ítem (BD).
- **INV-02 (nueva)** Solo una sesión `draft` se edita o descarta; `confirmed` es inmutable salvo enmiendas.
- **INV-03 (nueva)** Confirmar exige ≥1 intervención, atención `in_progress` y elegibilidad vigente de cada ítem; es idempotente.
- **INV-04 (nueva)** Elegible = ítem de plan `confirmed` vigente del mismo paciente de la atención, paciente activo, sin cierre, línea de proforma `accepted`.
- **INV-05 (nueva)** Enmienda: motivo obligatorio (≤500), al menos un campo cambiado entre `surfaces|procedure|notes|result`; el original y las enmiendas previas no se modifican.
- **INV-06 (modificada)** Avance: `in_progress` cuenta solo intervenciones confirmadas; `completed` solo por cierre explícito (intervención `completes` al confirmar o acción del plan).
- **INV-07 (nueva)** Superficies ⊆ `valid_surfaces(pieza del ítem)`; sin pieza → sin superficies. `attended_at` no futura (tolerancia 5 min) ni anterior a 1 día antes del inicio de la atención.
- **INV-08 (existente)** Aislamiento por `company_id`; la empresa sale del usuario.
- **INV-09 (nueva)** Ninguna operación de sesión crea ni cambia líneas de proforma, cobros, honorarios ni asientos.

## Acceptance criteria
- **AC-01** Con proforma parcialmente aceptada, solo los ítems con línea aceptada se pueden agregar a la sesión; los pendientes/rechazados → 409 `item_not_eligible` (y la UI muestra motivo y enlace, sin botón).
- **AC-02** Guardar borrador no cambia el avance del ítem; confirmar la primera sesión pasa el ítem a En curso; el saldo/`collected` de la proforma y las obligaciones de Cobros no cambian.
- **AC-03** Un usuario con acceso clínico pero sin profesional vinculado, con profesional inactivo o sin especialidad recibe 403 `not_practitioner` al guardar, descartar, confirmar o enmendar (API), y la UI no ofrece esas acciones.
- **AC-04** Ítem de 3 sesiones previstas: tras la sesión 1 (avance «Continúa») sigue En curso; en la sesión final con «Completa el tratamiento» queda Completado.
- **AC-05** Enmendar una intervención conserva el texto original y muestra autor, fecha, motivo y antes/después; la intervención confirmada no cambia en BD.
- **AC-06** Reintentar confirmar (secuencial y concurrente) deja una sola sesión, una intervención por ítem y un solo cierre; responde 200 la segunda vez; saldo sin cambios.
- **AC-07** Piezas 11 y 24 en la misma sesión con notas distintas; 11 con «Completa», 24 con «Continúa»: 11 Completado, 24 En curso y elegible en otra atención; cada intervención conserva sus notas.
- **AC-08** Plan en borrador (aunque tenga ítems sugeridos) o de otro paciente, o ítem cerrado → no elegible.
- **AC-09** Finalizar una atención con sesión en borrador → 409 `session_draft_pending`; tras confirmar o descartar, finaliza.
- **AC-10** Evolución del paciente: sesiones confirmadas en orden cronológico descendente con ejecutor, cita, autor/fecha de confirmación, intervenciones y enmiendas; no incluye borradores; paginada.
- **AC-11** Las sesiones existentes antes de la migración aparecen como sesiones confirmadas (una por atención) y mantienen el avance de sus ítems.
- **AC-12** Ejecutor = profesional vinculado al usuario que confirma; autor y fechas de creación/confirmación se conservan.

## Edge cases / Error cases
- Atención finalizada/cancelada → 409 `encounter_finished|encounter_cancelled` al guardar/confirmar; enmendar sí se permite.
- Ítem cerrado (completado/cancelado) entre guardar y confirmar → 409 `item_not_eligible` al confirmar, el borrador se conserva.
- Plan revisado (nueva versión confirmada) entre guardar y confirmar: la intervención guarda el linaje; se resuelve el ítem vigente por linaje; si ya no está en el plan vigente → no elegible.
- Sesión vacía al confirmar → 400 `interventions`.
- Enmienda sin cambios o sin motivo → 400. Enmendar intervención de otra empresa → 404.
- Descartar sesión confirmada → 409 `session_confirmed`.
- Paciente archivado → 409 como en planes.
- Varias pestañas: guardar un borrador sobre otro guardado concurrente → último gana dentro del bloqueo (borrador); confirmar sobre borrador modificado confirma lo persistido (el diálogo muestra lo guardado; la UI guarda antes de abrir el resumen).

## Authorization / permissions
- Lectura (`GET clinical-session`, `GET evolution`, `treatment-items`): `CompanyClinicalPermission` + módulos `dentistry, customers, services`.
- Escritura (PUT/DELETE sesión, confirm, amend): además `practitioner_for_user` activo con ≥1 especialidad activa → si no, 403 `not_practitioner`. Respuestas de lectura incluyen `can_write` y `write_block_reason` (`no_practitioner|practitioner_inactive|no_specialty`).
- `complete_item`/`cancel_item` del plan mantienen su permiso actual (acceso clínico).
- No hay rol recepción/caja: quien no tiene acceso clínico no ve nada clínico (sin cambio).

## API contract
- **API-01** `GET /api/dentistry/encounters/<id>/clinical-session/` → `{session: Session|null, can_write, write_block_reason, practitioner: {id,name}|null}`. `Session = {id, status, attended_at, professional:{id,name}|null, created_by_name, created_at, confirmed_by_name, confirmed_at, interventions: [{id, item_id, lineage_id, plan_id, plan_number, description, piece, surfaces[], procedure, notes, result, progress, amendments_count}]}`.
- **API-02** `PUT` mismo recurso, cuerpo `{attended_at, interventions: [{item_id, surfaces[], procedure, notes, result, progress}]}` → 201 (creada) / 200 (reemplazada). 409 `session_confirmed`, `item_not_eligible` (`detail.items: [{item_id, reason, proforma_id}]`), `encounter_*`; 400 por campo.
- **API-03** `DELETE` mismo recurso → 204 (solo borrador); 404 si no hay.
- **API-04** `POST …/clinical-session/confirm/` → 200 `{session, created: bool}` (`created=false` si ya estaba confirmada).
- **API-05** `POST /api/dentistry/clinical-sessions/<sid>/interventions/<iid>/amend/` `{reason, surfaces?, procedure?, notes?, result?}` → 201 con la intervención vigente y su enmienda.
- **API-06** `GET /api/dentistry/patients/<id>/evolution/?page=` → `{count, results: [Session + appointment {id, number} + interventions[].amendments[{author_name, created_at, reason, before, after}]]}`.
- **API-07** `GET encounters/<id>/treatment-items/` añade `in_draft` y `sessions_done` cuenta solo confirmadas (compatible).
- **API-08** Se elimina `POST encounters/<id>/sessions/` (sin consumidores fuera de este PR).
- **API-09** `POST appointments/<id>/encounter/finish/` puede responder 409 `session_draft_pending`.

## UI behavior
- **UI-01** Detalle de atención: pestañas «Sesión de hoy» / «Evolución» en la columna clínica (DDR §Flujo; plantilla «Detalle de atención clínica» + «Detalle con pestañas»).
- **UI-02** Formulario de sesión con intervenciones, «Iniciar tratamiento»/«Agregar a la sesión», guardar borrador con línea de estado, descartar con confirmación.
- **UI-03** «Confirmar sesión» guarda cambios pendientes y abre el resumen con aviso de inmutabilidad; doble envío bloqueado; errores dentro del diálogo.
- **UI-04** Evolución cronológica (componente reutilizado en atención y ficha) con enmiendas en `<details>`, paginada.
- **UI-05** Diálogo «Enmendar» (patrón acción irreversible con motivo).
- **UI-06** Sin `can_write`: solo lectura con aviso del motivo. Atención no en progreso: sesión en solo lectura.
- **UI-07** Finalizar atención con borrador: aviso 409 con enlace a la pestaña.
- **UI-08** Estados carga/vacío/error/éxito; teclado; i18n es/en/pt.

## Non-functional requirements
Transacciones atómicas; bloqueos en orden atención → planes → sesión; consultas de evolución con `prefetch` (sin N+1) y paginación de 10.

## Out of scope
Honorarios/comisiones por profesional; cobro automático o «marcar prestado» en Cobros; recetas; reserva de recursos; cambiar el control de Agenda al agendar; adjuntos/imágenes clínicas; firma digital.

## Open questions
Ninguna bloqueante.

# Test Specification

## Unit tests
`tests/test_clinical_session_domain.py`: INV-02, INV-03 (vacía, idempotente), INV-05 (sin motivo, sin cambios, conserva original), INV-07 (superficies, fecha), progreso `completes`.

## Integration tests
`tests/test_clinical_session_api.py` (PostgreSQL de pruebas): AC-01..AC-10, AC-12; 403 por cada variante de AC-03; dos empresas; módulo deshabilitado; concurrencia de confirmación con hilos (AC-06); saldo/`collected` y obligaciones de Cobros sin cambios (AC-02/06). `tests/test_clinical_session_migration.py`: función de backfill (AC-11). `personnel/tests`: `practitioner_for_user`. Ajustes en `test_treatment_plan_api.py` (sesiones ahora por sesión clínica) y `test_encounter_api.py` (AC-09). `test_boundaries` sigue verde.

## E2E
**NO** — Playwright no está instalado (requeriría dependencia); el flujo se cubre con pruebas de componente que disparan el `submit` real y pruebas de API de punta a punta.

## Regression tests
Suites `dentistry`, `agenda`, `receivables`, `personnel`; Angular completo; `i18n:check`.

## Acceptance criteria mapping
| AC | Verification |
|---|---|
| AC-01 | API: proforma parcial, PUT con ítem pendiente → 409; spec de componente: sin botón y con enlace |
| AC-02 | API: estado del ítem tras PUT (planned) y confirm (in_progress); `collected`/obligaciones iguales |
| AC-03 | API: 3 variantes × 4 operaciones → 403; spec: sin acciones con `can_write=false` |
| AC-04 | API: dos atenciones, continues → in_progress; completes → completed |
| AC-05 | Dominio + API: amend, original intacto, evolución con antes/después; spec del diálogo |
| AC-06 | API: confirm ×2 y concurrente → 1 sesión, N intervenciones, 1 cierre |
| AC-07 | API: piezas 11 y 24; segunda atención acepta 24 |
| AC-08 | API: plan borrador, otro paciente, ítem cerrado → 409 |
| AC-09 | API finish 409 y luego OK; spec de atención muestra aviso |
| AC-10 | API evolution orden/paginación/sin borradores; spec del componente |
| AC-11 | Prueba de la función de backfill de `0013` |
| AC-12 | API: ejecutor y autor según usuario que confirma |

# Implementation Plan

## Architecture considerations
Según el ADR: agregado puro en `domain/clinical_session.py`; casos de uso en `application/clinical_sessions.py` reutilizando `acceptance()` y repositorios del plan; puerto `practitioners` implementado por adaptador sobre la fachada de `personnel`.

## Proposed solution
Ampliar la tabla de sesiones existente como intervenciones, agregar cabecera de sesión y libro de enmiendas, nuevos endpoints y un componente de sesión con pestañas en la atención.

## Files/components affected
- Backend: `personnel/services.py` (+`practitioner_for_user`); `dentistry/domain/clinical_session.py` (nuevo); `dentistry/infrastructure/clinical_session_models.py` (nuevo: sesión, enmienda) y `treatment_plan_models.py` (`TreatmentSessionModel` → `InterventionModel`, campos nuevos); `clinical_session_repository.py` (nuevo); `adapters.py` (+`PractitionerLookup`); `application/clinical_sessions.py` (nuevo); `application/treatment_plans.py` (quitar `register_session`; contar solo confirmadas; `encounter_items` con `in_draft`); `application/encounters.py` (409 borrador); `api/clinical_session_views.py` (nuevo), `api/urls.py`, `api/treatment_plan_views.py` (quitar `EncounterSessionView`); migraciones `0012`, `0013`, `0014`; tests.
- Frontend (`features/dentistry/`): `models/clinical-session.ts`, `services/clinical-sessions-api.service.ts`, `components/encounter-clinical-session` (pestañas + formulario + diálogo de confirmación), `components/patient-evolution` (+ diálogo `intervention-amend-dialog`), `pages/encounter-detail` (usar el nuevo componente; aviso 409), `pages/patient-detail` (tarjeta Evolución); retirar `encounter-treatment-sessions` y `registerSession` del servicio de planes; `assets/i18n/{es,en,pt}.json`; specs.
- Docs: `design-system.md` §5 (patrón nuevo), TASK.

## Implementation steps
1. Fachada `practitioner_for_user` + prueba (AC-03).
2. Dominio `ClinicalSession`/`Intervention`/enmienda + pruebas unitarias (INV-02, 03, 05, 07).
3. Modelos y migraciones `0012` (esquema), `0013` (backfill con inversa), `0014` (`session` no nula); prueba del backfill (AC-11, INV-01).
4. Repositorio y casos de uso (guardar, descartar, confirmar con cierres, enmendar, evolución), elegibilidad (INV-04, 06, 09), bloqueos.
5. Ajustes de planes (conteo confirmado, `in_draft`, `complete_item`) y de atención (409 borrador) (AC-02, AC-09).
6. API y permisos (`not_practitioner`), retirar endpoint viejo; pruebas de API AC-01..AC-12 con concurrencia.
7. Frontend: modelo, servicio, componente de sesión (UI-01..03, 06, 07), evolución y enmienda (UI-04, 05), ficha; i18n; specs.
8. `design-system.md`; lint (`ruff`, `flake8`, `ng lint`), `i18n:check`, build, suites.

## Database / migrations
`0012_clinical_sessions` (aditiva), `0013_backfill_clinical_sessions` (RunPython con inversa que desvincula), `0014_intervention_session_required`. Ninguna migración aplicada se edita.

## Risks
Backfill sobre datos reales (probado con la función); cambio de permisos para usuarios admin sin vínculo (documentado en la UI y el PR); bloqueo de finalizar atención con borrador.

## New dependencies
Ninguna.
