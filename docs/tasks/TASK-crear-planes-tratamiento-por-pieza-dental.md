# TASK-crear-planes-tratamiento-por-pieza-dental: Planes de tratamiento por pieza dental (PB-ODO-003)

**Etapa actual:** PUBLISH
**Veredicto de complejidad:** NEEDS_ARCHITECTURE
**Diseño requerido:** SI
**Rama:** task/TASK-crear-planes-tratamiento-por-pieza-dental
**Pull Request:** https://github.com/rolion/dore-mini-erp/pull/150
**Fuente:** https://trello.com/c/of6zeve7/10-pb-odo-003-crear-planes-de-tratamiento-por-pieza-dental
**Specification readiness:** READY (decisiones de negocio resueltas con el usuario el 2026-12-01, ver Investigación)

## Historial de transiciones
| Fecha (UTC) | Transición | Motivo | Origen |
|---|---|---|---|
| 2026-12-01 | (nuevo) → INVESTIGATION | Task creado desde tarjeta PB-ODO-003 | delivery-start |
| 2026-12-01 | INVESTIGATION → DESIGN → ARCHITECTURE → PLANNING | NEEDS_ARCHITECTURE, diseño requerido; 4 decisiones de negocio respondidas | delivery-start |
| 2026-12-01 | PLANNING → ENGINEERING | Plan v1 READY y PR abierto | delivery-start |
| 2026-12-01 | ENGINEERING → REVIEW | Implementación y pruebas completas | delivery-build |
| 2026-12-01 | REVIEW → PUBLISH | Quality Gate PASS (sin hallazgos bloqueantes) | delivery-publish |

## Investigación

### Requerimiento
Fuente: tarjeta Trello PB-ODO-003 «Crear planes de tratamiento por pieza dental» (insumo, no Specification aprobada). Orden 10 de 16, prioridad P2. Dependencias: PB-ODO-002 (odontograma), PB-SRV-001 (servicios), PB-COT-002 (aceptación de proformas), todas ya en `main`; Agenda no bloquea. Alcance inicial: un consultorio por empresa; sin Sucursales ni reserva de sillón/sala/equipo.

Historia: como odontólogo, planificar tratamientos por pieza y fase para organizar varias sesiones y vincular lo acordado con su proforma.

Resumen fiel de la tarjeta:
- **Vistas:** Odontología → Pacientes → Planes de tratamiento: listado, formulario y detalle; tabla por fase/pieza/procedimiento con enlaces a proforma y citas.
- **Campos:** paciente, diagnóstico/evaluación de referencia, profesional responsable, fecha y versión; líneas con servicio, pieza/superficie si aplica, fase/orden, cantidad/sesiones previstas y observaciones clínicas. Estado clínico por ítem y vínculo estable a línea/versiones de proforma; aceptación comercial visible por separado.
- **Acciones/validaciones:** crear/editar borrador y confirmar; generar/vincular proforma conservando la correspondencia entre ítems; un servicio general puede no exigir pieza; solo programar ejecución de ítems aceptados (una evaluación inicial puede agendarse sin plan); tratamientos adicionales generan revisión/adición vinculada y nueva propuesta sin modificar acuerdos anteriores; un ítem puede ejecutarse en varias citas sin duplicarse ni marcarse completo por la primera sesión; cancelar trabajo pendiente no elimina evolución ni resuelve pagos.
- **UI:** columnas distintas para aceptación, avance clínico y situación de cobro; agrupar por fase; navegar a sesiones; al intentar ejecutar un ítem no aceptado, mostrar motivo y vínculo para resolver su aceptación.
- **AC funcionales:** (1) dos tratamientos, uno aceptado y otro pendiente → solo se ejecuta el aceptado; (2) tratamiento de tres sesiones = un ítem y tres registros de atención; (3) agregar otro tratamiento mantiene versión original y proforma histórica.
- Reglas transversales: módulos habilitados, empresa de sesión, permisos en UI/API (el backend manda); reutilizar componentes de PocketBiz; estados de carga/vacío/error/éxito; conservar datos ante fallos; evitar doble envío; teclado; confirmar acciones irreversibles.

Decisiones de negocio respondidas por el usuario (2026-12-01):
1. **Plan ↔ proforma:** el plan confirmado **genera** un borrador de proforma odontológica (una línea por ítem); cada ítem guarda el vínculo estable a su línea (por linaje entre versiones). La aceptación se sigue registrando en la proforma existente; el plan solo la muestra. No se «vincula» una proforma ya creada.
2. **Sesiones:** dentro de una **atención en progreso** (PB-ODO-007) se registra «sesión realizada» contra un ítem aceptado; el ítem pasa a En curso y solo se marca Completado con una acción explícita.
3. **Permisos/estados:** acceso clínico (`has_clinical_access`, V1); el profesional responsable se elige (no se infiere del usuario). Estados del ítem: Planificado → En curso → Completado, más Cancelado (con motivo, sin borrar evolución).
4. **Pieza:** código FDI validado con el catálogo del odontograma y superficies opcionales; servicios generales sin pieza. A la proforma generada pasa como texto (≤20 caracteres, p. ej. `16-OD`).

Decisiones tomadas por el agente (constan en ADR/PLAN, sin impacto de negocio abierto): situación de cobro mostrada como «con movimiento» desde `collected` de la línea (el detalle de pagos sigue en Cobros); Agenda no cambia (el control se aplica al registrar la sesión, no al agendar); cancelar el plan cancela de forma derivada sus ítems no completados.

### Hechos encontrados
- `backend/modules/dentistry/domain/proforma.py:155-192` — `DentalProforma` con estados `draft→presented→superseded`, líneas con `dental_piece` (≤20), `origin_line_id`, decisiones por línea y `collected`; `new_version()` (`:229`) copia líneas con `origin_line_id`.
- `backend/modules/dentistry/application/proformas.py:47-110` — `DentalProformaService` (create/update/present/new_version/decide/rectify) con puertos `repository`, `services` (catálogo), `patients`, `professionals`; `_lines` congela nombre y precio desde `service_catalog`.
- `backend/modules/dentistry/services.py:19-39` — fachada pública que arma `CommitmentSnapshot` por número (líneas con `lineage_id`, `decision`, `collected`); reutilizable dentro del módulo para resolver aceptación por linaje.
- `backend/shared/domain/commitment.py:21-35,60-87` — `build_snapshots` calcula el linaje raíz de cada línea entre versiones.
- `backend/modules/dentistry/infrastructure/proforma_models.py:5-103` — tablas `dentistry_proforma*`, contador por empresa `dentistry_proforma_counter`, libro de decisiones append-only.
- `backend/modules/dentistry/domain/encounter.py:35-86` y `infrastructure/encounter_models.py:6-35` — `Encounter` (`in_progress|finished|cancelled`, única por cita); `application/encounters.py:32-140` `EncounterCommands` con bloqueo cita→atención.
- `backend/modules/dentistry/infrastructure/evaluation_models.py:7-46` — `EvaluationModel` por paciente (`confirmed|draft`, enmiendas), hallazgos por pieza FDI y superficies.
- `backend/modules/dentistry/domain/odontogram_catalog.py:20-86` — piezas FDI permanentes/temporales, superficies M/D/V/O|I/P|L y `valid_surfaces(piece)`.
- `backend/modules/agenda/models.py:46-60` — `Appointment.treatment_item_id` reservado «para el futuro módulo de tratamientos», sin validar ni exponer.
- `backend/modules/dentistry/api/urls.py:20-50` — rutas `/api/dentistry/…`; vistas con `required_modules` y `CompanyClinicalPermission`.
- `backend/modules/receivables/domain/obligation.py:110-220` — `RenderedService`/«marcar prestado» es un hecho financiero propio de Cobros; esta tarea **no** lo toca.
- `frontend/panel_admin/src/app/features/dentistry/dentistry.routes.ts:25-40` — rutas con `clinicalGuard`; páginas `patient-detail`, `encounter-detail`, `dental-proforma-detail` como referencias.
- `frontend/panel_admin/src/app/layout/sidebar/menu-layout.ts:28-34` — menú de odontología; `docs/design/design-system.md` §5 (plantillas lista/formulario/detalle, detalle de atención clínica, selección de líneas y decisión).

### Hipótesis / supuestos no confirmados
- El catálogo del odontograma sigue marcado como pendiente de validación clínica (`PENDING_CLINICAL_VALIDATION`); las piezas y superficies del plan lo reutilizan tal cual.
- Si una línea de la proforma generada se quita o altera en su borrador, el ítem pierde su correspondencia (se muestra «línea no encontrada»); se asume que el formulario de proforma conserva los ids de línea existentes (ya lo hace).
- Se asume que un odontólogo solo agenda tratamientos de un plan confirmado; Agenda no lo exige hoy (ver Riesgos).

### Módulos y dependencias relacionadas
`dentistry` (nuevo agregado y casos de uso), `service_catalog` (congelar nombre/precio, ya dependencia), `personnel` (existencia del profesional, ya adaptador), `customers` (paciente activo, ya adaptador). Sin dependencias nuevas entre módulos. `agenda` y `receivables` no se modifican.

### Implementaciones similares existentes
`DentalProforma` (versionado, bloqueo de líneas heredadas, contador por empresa), `Encounter`/`EncounterCommands` (bloqueos, idempotencia), `Evaluation` (referencia clínica), plantillas de lista, formulario con líneas y detalle de atención/proforma del sistema de diseño.

### Comportamiento actual
No existe planificación de tratamientos: la proforma odontológica se arma a mano con piezas en texto libre y el ejecutar un tratamiento no deja registro clínico por ítem; las atenciones (PB-ODO-007) no registran qué se hizo.

### Restricciones
`CLAUDE.md`: `company_id` en toda consulta; dominio sin Django; estados por métodos del agregado; dinero en `Decimal`; migraciones nuevas (nunca editar aplicadas); sin texto hardcodeado (i18n es/en/pt); módulos solo por fachadas/adaptadores; no instalar dependencias sin avisar; una rama y un PR.

### Riesgos identificados
- Cruce de tres agregados del mismo módulo (plan, proforma, atención): orden de bloqueos plan → proforma → atención a documentar para evitar interbloqueos.
- Correspondencia ítem↔línea frágil si la proforma se edita (mitigado: estado visible «línea no encontrada» y bloqueo de sesiones).
- Agenda no impide agendar tratamientos no aceptados (control solo al ejecutar); posible expectativa de la tarjeta («solo programar…»), queda como límite conocido y tarea de seguimiento.
- Situación de cobro limitada a «con movimiento» (booleano); el detalle por pagos requeriría lectura desde Cobros.

### Veredicto de complejidad
**NEEDS_ARCHITECTURE** — nuevo agregado clínico versionado con migración, integración con proformas y atenciones, reglas de aceptación y contrato API nuevo.

### Diseño requerido
**SI** — pantallas nuevas (listado, formulario con líneas agrupadas por fase, detalle con tres columnas de estado) y un panel de registro de sesión en la atención.

## Diseño
Ver `docs/design/DDR-crear-planes-tratamiento-por-pieza-dental-pantallas-planes.md`.

## Arquitectura
Ver `docs/adr/ADR-crear-planes-tratamiento-por-pieza-dental-agregado-versionado-y-sesiones.md`.

## Plan
`docs/plans/PLAN-2026-12-01-crear-planes-tratamiento-por-pieza-dental.md` (v1, COMPLETO).

## Implementación
**Backend (hecho).** Dominio `dentistry/domain/treatment_plan.py` (INV-01..08, estado clínico derivado), modelos y migración aditiva `0008_treatment_plans`, repositorio, casos de uso `application/treatment_plans.py` (crear/editar/confirmar/cancelar/revisión/generar proforma/sesiones/cierres) y API `/api/dentistry/treatment-plans/…`, `patients/<id>/treatment-plans/`, `encounters/<id>/treatment-items|sessions/`. Cobertura: `test_treatment_plan_domain.py` (11) y `test_treatment_plan_api.py` (21, con 3 de concurrencia) cubren AC-01..AC-10; suites `dentistry`+`agenda`+`receivables` 292 OK; `test_boundaries` OK; `ruff`/`flake8` sin avisos en lo nuevo.

**Desviaciones respecto al plan.**
- Generar proforma: si la última versión de la proforma es un borrador, se le añaden las líneas (no existe el 409 `proforma_draft_open` del plan: el borrador abierto es el destino); si es la presentada, se crea la nueva versión.
- El listado muestra la versión más reciente por número; `accepted_count` se calcula con una instantánea por número.
- Orden canónico de superficies del catálogo (D antes que O): el texto de pieza de la proforma queda `16-DO`.

**Frontend (hecho, commit `c716f0e8`).** Modelos y servicio (`treatment-plans-api.service`), páginas `treatment-plan-list|form|detail`, componentes `patient-treatment-plans` y `encounter-treatment-sessions`, rutas con `clinicalGuard`, submenú «Planes de tratamiento» en `assets/data/routes.json` (módulo `services`, como exige la API) e i18n es/en/pt. Cubre UI-01..UI-05 y AC-04/05/11. Pantallas de referencia: movement-list, dental-proforma-form, encounter-detail y dental-proforma-detail; sin componentes nuevos en `shared/`. Verificación propia: lint limpio, `i18n:check` 0 faltantes, Karma 1999 OK, build OK.

**Desviaciones del frontend.** La lista enlaza a Pacientes para «Nuevo plan» (la creación parte de la ficha, `?patientId=`); cobro mostrado como «Con/Sin movimiento» con enlace a Cobros; submenú atado a `services`.

**Deuda.** Sin revisión visual en navegador (claro/oscuro, 390/1440 px); sin E2E (Playwright no instalado); select FDI en vez de odontograma.

## Review
**Quality Gate (subagente aislado, 2026-12-01): PASS** sin hallazgos Critical/High/Medium.
- Backend: `dentistry`+`agenda`+`receivables` 292 OK; `test_boundaries` 8 OK; `makemigrations --check` sin cambios; `ruff`/`flake8`/`bandit` limpios en lo nuevo.
- Frontend: Karma 1999/1999; `ng lint` limpio; `i18n:check` 2838 claves, 0 faltantes; `ng build` OK; `npm audit` ejecutado (dependencias de la plantilla, sin triage).
- No realizado: revisión visual en navegador (claro/oscuro, 390/1440 px), E2E (Playwright no instalado, el plan lo declara NO), cobertura medida, mypy.
- Observaciones Low (sin REV, ya declaradas): control al ejecutar y no al agendar (PLAN, límite conocido); sin medición de cobertura; desviaciones menores del plan documentadas en Implementación.
- Suite completa de backend: no confirmada por el gate; la corrió el autor aparte (ver Publicación).

**Revisión visual (2026-12-01, a pedido del usuario, app local con datos de prueba):** lista, formulario y detalle revisados en escritorio (800 px) y móvil (375 px). El detalle muestra aceptación, avance y cobro en columnas separadas agrupadas por fase y pasa a tarjetas en móvil; submenú «Planes de tratamiento» visible. Ajustes hechos: badge de estado del encabezado (`fs-6`) y total de la lista sin plural fijo («Total: N»). No verificado visualmente: panel «Registrar sesión» en el detalle de la atención (requiere una cita real de Agenda), modo oscuro propio de la plantilla y 1440 px.

**Defecto encontrado por el usuario en la prueba manual (2026-12-01) y corregido:** los formularios del diálogo del detalle y del panel de sesiones usaban `(ngSubmit)` sin `FormsModule`/`[formGroup]`, por lo que el envío era nativo (recargaba la página sin llamar a la API) y «Completar»/«Registrar sesión» no hacían nada. Ahora usan `(submit)` con `preventDefault`; las pruebas nuevas disparan el `submit` real del DOM (las anteriores llamaban al método y no lo detectaban). Verificado en el navegador: «Ítem completado», avance «Completado» y sin botones.

## Publicación
PR listo para aprobación humana (no se mergea). Cambio sensible: base de datos (migración aditiva `0008`) con ADR `ADR-crear-planes-tratamiento-por-pieza-dental-agregado-versionado-y-sesiones`.
