# TASK-registrar-ejecucion-evolucion-tratamientos: Registrar ejecución y evolución de tratamientos (PB-ODO-004)

**Etapa actual:** PUBLISH
**Veredicto de complejidad:** NEEDS_ARCHITECTURE
**Diseño requerido:** SI
**Rama:** task/TASK-registrar-ejecucion-evolucion-tratamientos
**Pull Request:** https://github.com/rolion/dore-mini-erp/pull/156
**Fuente:** https://trello.com/c/SfZO4tpl/11-pb-odo-004-registrar-ejecuci%C3%B3n-y-evoluci%C3%B3n-de-tratamientos
**Specification readiness:** READY (3 decisiones de negocio respondidas por el usuario el 2026-12-04)

## Historial de transiciones
| Fecha (UTC) | Transición | Motivo | Origen |
|---|---|---|---|
| 2026-12-04 | (nuevo) → INVESTIGATION | Task creado desde tarjeta PB-ODO-004 | delivery-start |
| 2026-12-04 | INVESTIGATION → DESIGN → ARCHITECTURE → PLANNING | NEEDS_ARCHITECTURE, diseño requerido; 3 decisiones de negocio respondidas | delivery-start |
| 2026-12-04 | PLANNING → ENGINEERING | Plan v1 READY y PR abierto | delivery-start |
| 2026-12-04 | ENGINEERING → REVIEW | Implementación y pruebas completas | delivery-build |
| 2026-12-04 | REVIEW → PUBLISH | Quality Gate PASS (6 hallazgos Low, no bloqueantes) | delivery-publish |
| 2026-12-04 | PUBLISH → ENGINEERING → REVIEW | Corrección de REV-01..06 a pedido del usuario; nuevo Quality Gate | delivery-build |
| 2026-12-04 | REVIEW → PUBLISH | Segundo Quality Gate PASS (2 hallazgos Low) | delivery-publish |
| 2026-12-11 | PUBLISH → ENGINEERING → REVIEW | Corrección de REV-08 a pedido del usuario; nuevo Quality Gate | delivery-build |
| 2026-12-11 | REVIEW → PUBLISH | Tercer Quality Gate PASS (REV-07 Low abierto) | delivery-publish |

## Investigación

### Requerimiento
Fuente: tarjeta Trello PB-ODO-004 «Registrar ejecución y evolución de tratamientos» (insumo, no Specification aprobada). Orden 11 de 16, prioridad P2. Dependencias: PB-ODO-003 (planes, `main` #150 y #151) y PB-AGE-002 (citas/atención, `main` #138). Alcance inicial: un consultorio por empresa; sin Sucursales ni reserva de sillón/sala/equipo.

Historia: como odontólogo, registrar cada sesión y evolución para documentar qué se realizó y quién lo realizó.

Resumen fiel de la tarjeta:
- **Menú y vistas:** Odontología → Citas → Atención odontológica → «Iniciar tratamiento»; pestaña «Evolución cronológica» con detalle de sesiones, correcciones y enlace a cita/ítem.
- **Campos:** por sesión: paciente, cita, profesional ejecutor y fecha/hora de atención. Por intervención: ítem aceptado, pieza/superficie cuando aplique, procedimiento realizado, evolución/notas, resultado y avance del ítem. Conservar autor y fecha de registro; motivo y registro original para enmiendas.
- **Acciones/validaciones:** «Iniciar tratamiento» habilita la primera sesión de un ítem con diagnóstico confirmado y línea de proforma aceptada; al confirmar la primera sesión el ítem pasa a En curso sin cobro automático. Guardar borrador y confirmar acto clínico con permiso. Solo un médico con especialidad y acceso a la atención edita un borrador o enmienda una nota confirmada (interfaz y API). Mismo paciente en cita/plan, profesional válido; rechazar ítems rechazados/pendientes. Confirmación inmutable; enmiendas agregan autor, fecha y motivo sin borrar el original. Una sesión registra una o más intervenciones de ítems aceptados (incluso en distintas piezas) con avance independiente. Varias sesiones pueden referir al mismo ítem; completar exige acción explícita y no cobra. No convertir cita atendida en acto clínico sin registro. Un reintento no duplica la sesión ni sus intervenciones; las correcciones no generan cobro ni honorario.
- **UI:** resumen antes de confirmar, aviso de registro inmutable, cronología con autor; separar fin de sesión y tratamiento completo; las enmiendas muestran registro previo y motivo; recepción/caja no accede a notas clínicas.
- **AC funcionales:** solo líneas aceptadas se inician (proforma parcialmente aceptada); primera sesión → En curso sin cambiar saldo; usuario sin perfil de médico con especialidad no edita ni enmienda, ni por API; sesión 1 de 3 conserva En curso y completar en la final lo marca Completado; corregir nota conserva original; reintentar confirmación deja una sola sesión y una copia de cada intervención, sin cambiar saldo. Ejemplo: piezas 11 y 24 en la misma sesión; completar 11 la deja Completada y 24 sigue En curso para otra cita; cada intervención conserva sus notas.
- **Integración:** usa el ítem del plan PB-ODO-003 con diagnóstico confirmado y línea de proforma aceptada (PB-COT-002); una sugerencia precargada en un borrador no habilita el inicio. Validación por ítem.
- Reglas transversales: módulos habilitados, empresa de sesión, permisos UI/API (backend autoridad), componentes de PocketBiz, estados carga/vacío/error/éxito, conservar datos ante fallos, sin doble envío, teclado, confirmar acciones irreversibles.

Decisiones de negocio respondidas por el usuario (2026-12-04):
1. **Permiso «médico con especialidad»:** usuario con acceso clínico **y** vinculado (`Professional.user_id`) a un profesional **activo con al menos una especialidad**. Puede guardar borrador, confirmar y enmendar sesiones de cualquier atención de la empresa.
2. **Profesional ejecutor:** el profesional vinculado al usuario que **confirma** la sesión; queda fijo y se muestra en la cronología.
3. **Diagnóstico confirmado:** basta con que el ítem pertenezca al plan **confirmado vigente** (que ya exige evaluación confirmada) y su línea esté aceptada; los ítems manuales (sin hallazgo) también se pueden iniciar.

### Hechos encontrados
- `backend/modules/dentistry/infrastructure/treatment_plan_models.py:80-99` — `TreatmentSessionModel` (`dentistry_treatment_session`): una fila por `(encounter, lineage_id)` con `performed_on`, `notes` (≤500), autor; sin borrador, sin profesional, sin enmiendas ni agrupación por sesión.
- `backend/modules/dentistry/application/treatment_plans.py:288-318` — `register_session`: bloquea la atención (`encounters.get(locked=True)`), exige `in_progress`, mismo paciente, plan `confirmed`, paciente activo, ítem sin cierre y aceptado (`acceptance`, `:52-65`); idempotente por `(atención, linaje)`; crea la sesión ya definitiva.
- `backend/modules/dentistry/application/treatment_plans.py:259-268` — `complete_item` exige ≥1 sesión y crea `TreatmentItemClosureModel` (`treatment_plan_models.py:102-117`, único por linaje); `cancel_item` con motivo.
- `backend/modules/dentistry/application/treatment_plans.py:320-344` — `encounter_items`: ítems abiertos de planes confirmados del paciente con aceptación, `sessions_done` y `registered_here`.
- `backend/modules/dentistry/domain/treatment_plan.py:130-136` — estado clínico derivado `planned → in_progress` (≥1 sesión) `→ completed|cancelled` (cierre explícito).
- `backend/modules/dentistry/domain/treatment_plan.py:209-219` — confirmar plan exige ≥1 ítem y `evaluation_id` (evaluación confirmada, `application/treatment_plans.py:485-487`).
- `backend/modules/dentistry/api/urls.py:63-67` y `api/treatment_plan_views.py:188-203` — `items/<id>/complete|cancel`, `encounters/<id>/treatment-items/` (GET) y `encounters/<id>/sessions/` (POST).
- `backend/modules/dentistry/application/encounters.py:88-97` — `finish` rechaza con 409 `draft_pending` si hay un odontograma en borrador (precedente para el borrador de sesión).
- `backend/modules/dentistry/domain/encounter.py:45-86` — `Encounter` (`in_progress|finished|cancelled`), `professional_id` de la cita.
- `backend/config/permissions.py:40-43` y `backend/modules/accounts/api/permissions.py:6-8` — `CompanyClinicalPermission` = rol admin (V1); no existe rol recepción/caja.
- `backend/modules/personnel/infrastructure/django/models.py:32-37` — `ProfessionalModel.user_id` opcional y único por usuario; `specialties` M2M; `active`. `backend/modules/personnel/services.py:52-58` — fachada con `professional_names`/`professional_exists`; no hay búsqueda por usuario.
- `backend/modules/sales/tests/test_boundaries.py:23` — `dentistry` ya puede depender de `personnel` (vía `infrastructure/adapters.py:30-40`, `ProfessionalLookup`).
- `backend/modules/dentistry/infrastructure/evaluation_models.py:27-29` — patrón de confirmación con `confirmed_by(_name)`/`confirmed_at`; las evaluaciones se enmiendan con una fila nueva (`amends`).
- `frontend/panel_admin/src/app/features/dentistry/components/encounter-treatment-sessions.component.ts:14-57` — panel «Tratamientos del paciente» en la atención: «Registrar sesión» por ítem aceptado con una nota; consume `POST encounters/<id>/sessions/` (`services/treatment-plans-api.service.ts:137`).
- `frontend/panel_admin/src/app/features/dentistry/pages/encounter-detail.component.html:93-118` — columna clínica: Odontograma, `<app-encounter-treatment-sessions>`, Recetas, Observaciones; sin pestañas.
- `frontend/panel_admin/src/app/features/dentistry/pages/patient-detail.component.html:189-197` — ficha con `app-patient-encounters`, `app-patient-treatment-plans`, `app-patient-proformas`.
- `docs/design/design-system.md` §5 — «Detalle de atención clínica…» (`:190-194`), «Detalle con pestañas…» y «Pestaña con resumen y alta por diálogo» (`:196-198`), «Detalle con edición por sección y línea de estado» (`:186-188`), «Diálogo de acción irreversible con motivo» (`:227-230`), «Tabla agrupada por fase…» (`:219-221`).

### Hipótesis / supuestos no confirmados
- Una atención (cita) tiene **a lo sumo una sesión**; «sesión» = registro clínico de la atención con N intervenciones. Coincide con la tarjeta («en una cita se registran intervenciones… en la misma sesión») y con la unicidad actual `(encounter, lineage)`.
- Las sesiones existentes (PB-ODO-003) se migran como sesiones **confirmadas** (una por atención), con ejecutor = profesional de la atención (dato histórico; el autor real se conserva).
- «Resultado» es texto libre opcional; «avance del ítem» es `continúa` o `completa el tratamiento` (la segunda es la acción explícita de completar).
- La pieza de la intervención es la del ítem; solo se pueden ajustar las superficies tratadas dentro de las válidas para esa pieza.

### Módulos y dependencias relacionadas
`dentistry` (agregado nuevo de sesión, cambios en planes y atención), `personnel` (nueva función de fachada: profesional por usuario), `agenda`/`customers` (solo lectura, ya integrados). `receivables`, `quotations` y `accounting` no cambian.

### Implementaciones similares existentes
Evaluaciones (borrador/confirmación/enmienda con autor), `register_session` (bloqueos, idempotencia), diálogo de confirmación con resumen y aviso (decisión de proforma), historial embebido y diálogo con motivo del sistema de diseño.

### Comportamiento actual
Desde la atención en progreso se registra una «sesión realizada» por ítem aceptado con una nota, definitiva al instante, sin borrador, sin profesional ejecutor, sin enmiendas y sin vista cronológica; cualquier usuario con acceso clínico puede hacerlo.

### Restricciones
`CLAUDE.md`: `company_id` en toda consulta; dominio sin Django; estados por métodos del agregado; migraciones nuevas (nunca editar aplicadas); i18n es/en/pt sin texto hardcodeado; módulos solo por fachadas/adaptadores (`test_boundaries`); no instalar dependencias sin avisar; un PR.

### Riesgos identificados
- Migración de datos sobre `dentistry_treatment_session` existente (agrupar por atención). Mitigación: migración aditiva + backfill reversible, sin borrar columnas.
- Cambio de permisos: usuarios admin no vinculados a un profesional con especialidad dejan de poder registrar sesiones. Es lo pedido; la UI lo explica.
- Finalizar una atención con sesión en borrador pasa a bloquearse (409), igual que el odontograma.
- Concurrencia: doble confirmación y guardados simultáneos sobre la misma atención (bloqueo atención → sesión).

### Veredicto de complejidad
**NEEDS_ARCHITECTURE** — nuevo agregado clínico con borrador/confirmación/enmiendas, migración de datos existentes, regla de autorización nueva basada en Personal, contrato API nuevo y cambio en el flujo de finalizar atención.

### Diseño requerido
**SI** — el panel de la atención pasa a un formulario de sesión con varias intervenciones, resumen de confirmación, enmiendas y una vista cronológica nueva.

## Diseño
Ver `docs/design/DDR-registrar-ejecucion-evolucion-tratamientos-sesion-y-evolucion.md`.

## Arquitectura
Ver `docs/adr/ADR-registrar-ejecucion-evolucion-tratamientos-sesion-clinica-y-enmiendas.md`.

## Plan
`docs/plans/PLAN-2026-12-04-registrar-ejecucion-evolucion-tratamientos.md` (v1, COMPLETO).

## Implementación
**Resumen.** Sesión clínica por atención (`ClinicalSession`, una por encuentro) con borrador editable, confirmación inmutable e idempotente que fija al profesional ejecutor, intervenciones por ítem del plan y enmiendas con motivo que conservan el original. Evolución cronológica paginada en la atención y en la ficha del paciente. Ningún paso genera cobros.

**Backend** (`backend/modules/dentistry`, `personnel`):
- Fachada `personnel.services.practitioner_for_user` + adaptador `PractitionerLookup` (permiso de escritura: AC-03, ejecutor: AC-12).
- Dominio `domain/clinical_session.py` (agregado `ClinicalSession`, `Intervention`, `Amendment`; reglas de borrador, confirmación, avance y enmienda: INV-01..09).
- Modelos `ClinicalSessionModel`, `InterventionAmendmentModel`; `TreatmentSessionModel` pasa a ser la fila de intervención (FK `session`, pieza, superficies, procedimiento, resultado, avance). Migraciones `0012` (esquema), `0013` (backfill: una sesión confirmada por atención, AC-11, con reversa) y `0014` (sesión obligatoria).
- Servicio `application/clinical_sessions.py` (guardar/descartar/confirmar/enmendar/evolución; elegibilidad por aceptación de la línea de proforma y plan confirmado: AC-01, AC-08; cierres al completar: AC-04, AC-07; bloqueo de orden encuentro → planes → sesión e idempotencia: AC-06). `EncounterCommands.finish` responde 409 `session_draft_pending` (AC-09).
- API: `encounters/<id>/clinical-session/` (GET/PUT/DELETE), `.../confirm/`, `clinical-sessions/<sid>/interventions/<iid>/amend/`, `patients/<id>/evolution/` (API-01..06). Se retiró `encounters/<id>/sessions/` y `register_session`.
- Pruebas: `test_clinical_session_domain.py` (6), `test_clinical_session_api.py` (13, AC-01..AC-12, concurrencia y backfill); `test_treatment_plan_api.py` y `test_service_defaults_api.py` adaptadas.

**Frontend** (`features/dentistry`):
- `models/clinical-session.ts`, `services/clinical-sessions-api.service.ts`.
- `components/encounter-clinical-session` (pestañas Sesión de hoy / Evolución, FormArray de intervenciones, línea de estado, diálogos de confirmar y descartar, lista de no elegibles: UI-01..04, UI-06, UI-07) y `components/patient-evolution` (lista paginada, correcciones en `<details>`, diálogo de enmienda: UI-05, UI-08), integrados en `encounter-detail` y `patient-detail`. Se eliminó `encounter-treatment-sessions`.
- i18n es/en/pt: bloque `DENTISTRY.SESSION` y `DENTISTRY.ENCOUNTER.VAL_SESSION_DRAFT_PENDING`; se quitaron claves `PLANS.*` de la sesión antigua.
- Specs: servicio, ambos componentes, `encounter-detail` (AC-09) y `patient-detail`.
- Referencias visuales: `encounter-detail` (diálogo nativo, estados), `treatment-plan-detail` (botón deshabilitado con motivo y enlace). Patrón nuevo documentado en `design-system.md` §5 («Sesión clínica con borrador, confirmación inmutable y enmiendas»).

**Desviaciones respecto al plan.**
- `TreatmentSessionModel` no se renombró (se conserva nombre y tabla): evita una migración de renombre sin beneficio funcional; el ADR lo planteaba como opcional de nombre.
- Diálogos con `<dialog>` nativo en lugar de `NgbModal`/Swal, por coherencia con `encounter-detail`, donde vive el componente.
- Un ítem de otro paciente responde 409 `item_not_eligible` con motivo `not_found` (no 404), para devolver la lista completa de no elegibles en una sola respuesta.
- Un ítem de una versión reemplazada del plan se resuelve por linaje a la versión confirmada vigente (antes devolvía 409).
- El diálogo de confirmación no muestra el código de cita (ya está en la cabecera de la atención).
- La tarjeta de evolución se oculta si el módulo de servicios está deshabilitado (misma regla que los planes).

**Correcciones tras el Quality Gate (REV-01..06, Low).**
- REV-01: aviso amarillo con botón a «Sesión de hoy» al finalizar con borrador.
- REV-02: alertas legibles en tema oscuro en los componentes nuevos (parcial `styles/_dark-alerts.scss`); la deuda en pantallas previas queda en design-system §10.
- REV-03: error del servidor bajo la fecha y hora, con `max`.
- REV-04: AC-09 probado por API; casos borde (ítem cerrado entre guardar y confirmar, paciente archivado, plan revisado) y specs de frontend nuevos. Al probarlos apareció un bug: el 409 `item_not_eligible` enviaba `proforma_id` como texto `'None'`; ahora `SessionConflict` conserva los tipos.
- REV-05: paciente y cita en el resumen de confirmación.
- REV-06: tarjeta de evolución con el estilo de las vecinas, pestañas por teclado y badge «Borrador».
- Desviación adicional: las pruebas planeadas en `test_clinical_session_migration.py`, `personnel/tests` y `test_encounter_api.py` viven en `test_clinical_session_api.py` (backfill, fachada `practitioner_for_user`, AC-09 por API), junto al resto del flujo que comparten las mismas ayudas.

**Verificación propia (no es el Quality Gate).** Backend: dentistry, agenda, receivables, personnel y boundaries, 378 pruebas OK; `makemigrations --check` sin cambios; ruff/flake8 limpios en lo cambiado. Frontend: `ng build` OK, `ng lint` OK, `i18n:check` 0 faltantes, Karma 2057 OK (las pruebas del servicio detectaron y se corrigió una URL sin `/`).

**Deuda técnica.** Ninguna nueva relevante; el nombre `TreatmentSessionModel` para la fila de intervención queda como nombre histórico.

## Review
**Quality Gate (subagente `qa-gate`, 2026-12-04): PASS.** Backend 2753 pruebas OK; `makemigrations --check` sin cambios; ruff/flake8 OK; bandit sin hallazgos. Frontend Karma 2057 OK (cobertura líneas 89.37 %); lint, build, `i18n:check` (0 faltantes) y `npm audit` (0 vulnerabilidades) OK. AC-01..AC-12 cubiertos. Revisión visual en navegador (1440/390 px, claro/oscuro): OK con hallazgos Low. mypy no realizado (sin configuración en el repo).

Hallazgos (no bloqueantes, abiertos):
- REV-2026-12-04-registrar-ejecucion-evolucion-tratamientos-01 (Low): Aviso de borrador al finalizar sin enlace ni tono del DDR
- REV-2026-12-04-registrar-ejecucion-evolucion-tratamientos-02 (Low): Alertas de éxito ilegibles en tema oscuro
- REV-2026-12-04-registrar-ejecucion-evolucion-tratamientos-03 (Low): Error del servidor en `attended_at` no se muestra bajo el campo
- REV-2026-12-04-registrar-ejecucion-evolucion-tratamientos-04 (Low): Casos borde de la Specification sin prueba dedicada
- REV-2026-12-04-registrar-ejecucion-evolucion-tratamientos-05 (Low): Resumen de confirmación sin paciente ni cita
- REV-2026-12-04-registrar-ejecucion-evolucion-tratamientos-06 (Low): Detalles menores de consistencia visual y accesibilidad

**Segundo Quality Gate (tras corregir REV-01..06): PASS.** Backend 2756 pruebas OK; `makemigrations --check` sin cambios; ruff/flake8/bandit OK. Frontend Karma 2061 OK (líneas 89.49 %); lint, build e `i18n:check` (0 faltantes) OK. `npm audit` reporta 9 vulnerabilidades en dependencias de desarrollo/transitivas, sin cambios de `package.json`/`package-lock.json` en este PR (deuda previa). Revisión visual en navegador OK; los estados de borrador, aviso al finalizar, error de fecha y resumen con paciente/cita quedaron cubiertos por specs, no recorridos en navegador.

Hallazgos nuevos (no bloqueantes, abiertos):
- REV-2026-12-04-registrar-ejecucion-evolucion-tratamientos-07 (Low, PLAN): pruebas consolidadas en `test_clinical_session_api.py` sin actualizar el plan.
- REV-2026-12-04-registrar-ejecucion-evolucion-tratamientos-08 (Low): orden de `takeUntilDestroyed` en `confirm()`. **Resuelto** (2026-12-11) a pedido del usuario.

**Tercer Quality Gate (2026-12-11, tras corregir REV-08): PASS.** Backend 2756 pruebas OK; `makemigrations --check` sin cambios; ruff/flake8/bandit OK. Frontend Karma 2061 OK (líneas 89.49 %); lint, build e `i18n:check` (0 faltantes) OK. `npm audit`: 15 vulnerabilidades previas en dependencias (el PR no toca `package.json`/`package-lock.json`). Revisión visual en navegador OK (parcial: formulario de borrador y diálogos cubiertos por specs). Abierto solo REV-07 (Low, PLAN).

## Publicación
PR #156 listo para aprobación humana (no se mergea). Cambio sensible: base de datos (migraciones 0012-0014 con backfill) y autorización (permiso de escritura por profesional con especialidad), respaldado por ADR-registrar-ejecucion-evolucion-tratamientos-sesion-clinica-y-enmiendas. Hallazgos Low abiertos en `docs/reviews/`.
