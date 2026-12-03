# PLAN-2026-12-01-crear-planes-tratamiento-por-pieza-dental (v1)

**Task:** TASK-crear-planes-tratamiento-por-pieza-dental · **Modo:** COMPLETO · **Specification readiness:** READY
**DDRs / ADRs:** `docs/design/DDR-crear-planes-tratamiento-por-pieza-dental-pantallas-planes.md` · `docs/adr/ADR-crear-planes-tratamiento-por-pieza-dental-agregado-versionado-y-sesiones.md`

## Objective
Permitir al odontólogo crear planes de tratamiento por pieza y fase, generar su proforma conservando la correspondencia por ítem, registrar sesiones desde la atención solo sobre ítems aceptados, y versionar el plan al agregar tratamientos sin alterar lo acordado.

## Context
Detalle de hechos y decisiones de negocio en el TASK. Reutiliza `DentalProforma`, `Encounter`, el catálogo del odontograma y `service_catalog`.

# Specification

## Domain context
Bounded Context **Odontología** (`dentistry`). Relacionados (solo lectura por adaptadores existentes): Servicios (nombre/precio base), Personal (profesional), Clientes (paciente). Cobros y Agenda no cambian.

## Ubiquitous language
| Término | Significado | Fuente |
|---|---|---|
| Plan de tratamiento | Documento versionado con ítems por pieza/fase de un paciente | Tarjeta PB-ODO-003 |
| Ítem | Un tratamiento del plan (servicio + pieza opcional + fase + sesiones previstas) | Tarjeta |
| Linaje (`lineage_id`) | Identidad estable del ítem entre versiones del plan | ADR |
| Aceptación | Decisión comercial de la línea de proforma vinculada (pendiente/aceptada/rechazada) | PB-COT-002 |
| Avance clínico | Planificado / En curso / Completado / Cancelado, derivado de sesiones y cierres | Decisión del usuario |
| Sesión | Registro de que se trabajó un ítem dentro de una atención | Decisión del usuario |
| Situación de cobro | «Con/sin movimiento» según `collected` de la línea | ADR |

## Current behavior
No hay planes ni registro de ejecución por ítem (`TASK` → Comportamiento actual). Proforma: `backend/modules/dentistry/domain/proforma.py:155`. Atención: `backend/modules/dentistry/domain/encounter.py:35`.

## Expected behavior
Existe el ciclo plan borrador → confirmado → (revisión) con proforma generada; las sesiones se registran por atención sobre ítems aceptados; el plan muestra por ítem aceptación, avance y cobro por separado.

## Domain rules / invariants
- **INV-01** Plan: `draft→confirmed→superseded`, y `cancelled`; transiciones solo por métodos del agregado. Un único borrador por número.
- **INV-02** Confirmar exige ≥1 ítem activo, paciente activo y profesional existente; tras confirmar el contenido del ítem es inmutable.
- **INV-03** Ítem: pieza FDI del catálogo o ninguna (servicio general); superficies solo con pieza y válidas para ella; fase 1-20; sesiones previstas 1-99; cantidad 0 < q ≤ 9999.99 con dos decimales.
- **INV-04** Revisión: copia ítems con el mismo `lineage_id` y bloquea su edición; confirmar la revisión marca la versión anterior `superseded` sin modificarla.
- **INV-05** Generar proforma vincula cada ítem sin vínculo a una línea nueva (misma pieza como texto, cantidad, precio base congelado); no duplica líneas ya vinculadas.
- **INV-06** Aceptación derivada de la línea vinculada (por linaje) en la proforma vigente; nunca copiada al plan.
- **INV-07** Solo se registra sesión si el ítem es de un plan `confirmed` vigente, está aceptado, no está cancelado/completado, la atención está `in_progress` y es del mismo paciente; única por `(atención, linaje)`.
- **INV-08** Un ítem no se completa automáticamente; completar exige ≥1 sesión y es explícito; cancelar exige motivo. Cancelar (ítem o plan) conserva sesiones y no modifica proforma ni pagos.
- **INV-09** Todo filtra por `company_id`; la empresa sale de la sesión.

## Acceptance criteria
- **AC-01** Crear un borrador con cabecera e ítems por pieza/fase; un servicio general se acepta sin pieza; pieza o superficie inválida se rechaza con error por campo.
- **AC-02** Editar solo en borrador; confirmar valida INV-02 y asigna número `PT-NNNNNN` versión 1 (al crear).
- **AC-03** Generar proforma crea un borrador con una línea por ítem, correspondencia estable, e idempotente (sin ítems pendientes → 409).
- **AC-04** El detalle muestra en columnas separadas aceptación, avance clínico y cobro, agrupado por fase, con enlaces a proforma y a las atenciones de las sesiones.
- **AC-05** Con dos ítems (uno aceptado, otro pendiente) solo el aceptado admite sesión; el otro responde 409 `item_not_accepted` con motivo y `proforma_id`.
- **AC-06** Un ítem de tres sesiones conserva un solo ítem y acumula tres sesiones en tres atenciones; sigue «En curso» tras la primera y solo pasa a «Completado» con la acción explícita; repetir la sesión en la misma atención es idempotente.
- **AC-07** Agregar un tratamiento: revisión `v2` borrador → confirmar → `v1` queda `superseded` intacta y la proforma histórica se conserva; generar proforma crea una versión nueva del mismo número con las líneas adicionales.
- **AC-08** Cancelar ítem/plan con motivo conserva sesiones y no cambia proforma ni cobros.
- **AC-09** Aislamiento: otra empresa o paciente ajeno → 404; sin acceso clínico → 403; módulo deshabilitado → `module_disabled`.
- **AC-10** Una evaluación inicial/atención sin plan sigue funcionando sin cambios.
- **AC-11** La UI cubre cargando/vacío/error/éxito, evita doble envío y conserva el formulario ante fallos.

## Edge cases / Error cases
- Línea de proforma eliminada o alterada en borrador → ítem «línea no encontrada», sin sesiones hasta resolver.
- Proforma presentada con borrador abierto al generar revisión → 409 `proforma_draft_open`; proforma no presentada → 409 `proforma_not_presented`.
- Paciente archivado: no se crea, edita, confirma ni se registran sesiones (409 como en proformas).
- Atención finalizada/cancelada → 409 `encounter_finished|cancelled`.
- Concurrencia: número de plan, revisión simultánea y sesión duplicada resueltos por contador/constraints/bloqueos.

## Authorization / permissions
`CompanyClinicalPermission` (acceso clínico V1, rol admin) en todas las rutas; `required_modules = ('dentistry','customers','services')`. El profesional responsable se elige y valida por existencia; el autor de cada sesión/cierre se registra.

## API contract
Rutas del ADR (decisión 10). Respuestas aditivas: el plan incluye `items[]` con `acceptance` (`state`, `reason`, `proforma_id`), `clinical_status`, `sessions_done`, `sessions[]` (`encounter_id`, `appointment_id`, fecha), `payment` (`collected`), `allowed_actions`. Errores 409 con `code` estable (`item_not_accepted`, `nothing_to_generate`, `proforma_not_presented`, `proforma_draft_open`, `plan_not_confirmed`, `encounter_*`). Sin cambios en contratos existentes.

## UI behavior
- **UI-01** Listado: plantilla *Lista de solo lectura con filtros* (DDR).
- **UI-02** Formulario con líneas: pieza (select FDI), superficies, fase/orden, sesiones, observaciones; ítems heredados bloqueados.
- **UI-03** Detalle: tabla agrupada por fase con tres columnas de estado; acciones según `allowed_actions`; diálogos de confirmar y de cancelar (motivo).
- **UI-04** Panel de la atención: ítems elegibles, «Registrar sesión», no aceptados deshabilitados con motivo y enlace.
- **UI-05** Menú «Planes de tratamiento» bajo Odontología y sección en la ficha del paciente; textos en es/en/pt.

## Non-functional requirements
Sin texto hardcodeado; dinero en `Decimal`; ≤ N+1 constante en detalle y listado (consulta por plan, una instantánea de proforma por número); accesibilidad AA y teclado.

## Out of scope
Agendar citas por ítem o bloquear Agenda; marcar «prestado»/asientos contables al registrar sesión; estado de cuenta detallado de cobro; odontograma interactivo para elegir pieza; vincular proformas ya existentes; recetas; sucursales y reserva de sillón/equipo; roles nuevos.

## Open questions
- Validación clínica del catálogo de piezas/superficies (hereda `PENDING_CLINICAL_VALIDATION`).
- Si la clínica exige bloquear Agenda para ítems no aceptados, será una tarea de seguimiento.

# Test Specification

## Unit tests
Dominio puro (`test_treatment_plan_domain.py`): INV-01..08 (transiciones, validación de pieza/superficies/fase/sesiones, inmutabilidad tras confirmar, copia con linaje en revisión, derivación de estado clínico, completar sin sesiones, cancelar con/sin motivo).

## Integration tests
API (`test_treatment_plan_api.py`): flujo crear→confirmar→generar proforma→presentar→decidir→sesión; AC-05 (aceptado vs pendiente vs rechazado vs sin proforma); AC-06 con tres atenciones; AC-07 revisión y proforma histórica; AC-08; AC-09 (dos empresas, paciente ajeno/archivado, sin acceso clínico, módulo deshabilitado); concurrencia con hilos (contador, sesión duplicada, revisión); migración aditiva (`makemigrations --check`); regresión de proformas y atenciones. Frontend (Karma): servicios API, listado, formulario (validaciones, bloqueados, doble envío), detalle (columnas, grupos por fase, diálogos), panel en atención, menú, paridad i18n (`i18n:check`).

## E2E
**NO** — el flujo se cubre con pruebas de API de extremo a extremo y de componentes; Playwright no está instalado y añadirlo exige confirmar una dependencia nueva. Si el usuario lo exige, se decide en la etapa de publicación.

## Regression tests
Suites existentes de `dentistry`, `agenda`, `receivables`, `test_boundaries`, specs de menú y de `encounter-detail`.

## Acceptance criteria mapping
| AC | Verification |
|---|---|
| AC-01 | Unit INV-03 + API crear/validar + spec del formulario |
| AC-02 | Unit INV-01/02 + API confirmar/editar + spec detalle |
| AC-03 | API generar proforma (líneas, idempotencia) |
| AC-04 | API detalle (estados derivados) + spec del detalle |
| AC-05 | API sesión aceptada/pendiente/rechazada/sin proforma + spec panel |
| AC-06 | API tres atenciones, idempotencia, completar explícito |
| AC-07 | API revisión, supersede, proforma nueva versión |
| AC-08 | API cancelar ítem/plan, proforma y cobros intactos |
| AC-09 | API multiempresa, permisos, módulo deshabilitado |
| AC-10 | Regresión de atenciones sin plan |
| AC-11 | Specs de estados de pantalla, doble envío y conservación de datos |

# Implementation Plan

## Architecture considerations
Agregado nuevo en `dentistry` siguiendo `DentalProforma`/`Encounter`; dominio sin Django; puertos para catálogo/personal/pacientes ya existentes; orden de bloqueos plan → proforma → atención.

## Proposed solution
Ver ADR (decisiones 1-11): plan versionado, ítems con linaje, aceptación derivada del snapshot de proforma, sesiones y cierres en tablas propias, estado clínico derivado.

## Files/components affected
- **Backend:** `dentistry/domain/treatment_plan.py`; `application/treatment_plans.py`; `infrastructure/treatment_plan_models.py`, `treatment_plan_repository.py` y adaptadores; `api/treatment_plan_views.py`, `urls.py`; `migrations/0008_treatment_plans.py`; `models.py` (registro); pruebas en `dentistry/tests/`.
- **Frontend:** `features/dentistry/models/treatment-plan.ts`, `services/treatment-plans-api.service.ts`, `pages/treatment-plan-list|form|detail`, `components/patient-treatment-plans`, `components/encounter-treatment-sessions`, `dentistry.routes.ts`, `layout/sidebar` (ítem y specs), `assets/i18n/{es,en,pt}.json`.
- **Docs:** `design-system.md` §5 (nuevo patrón).

## Implementation steps
1. Dominio y pruebas unitarias (INV-01..08).
2. Modelos, migración `0008`, repositorio y contador.
3. Casos de uso: crear/editar/confirmar/cancelar/revisión; lectura con aceptación derivada (AC-01, AC-02, AC-04).
4. Generar proforma y vínculo por linaje (AC-03, AC-07).
5. Sesiones, completar/cancelar ítem y elegibles (AC-05, AC-06, AC-08).
6. API, permisos y módulos (AC-09) y pruebas de integración/concurrencia.
7. Frontend: modelos y servicio, listado y formulario (UI-01, UI-02).
8. Frontend: detalle y panel en atención, menú y ficha del paciente (UI-03..05); i18n.
9. Regresión completa, lint, build, `i18n:check`.

## Database / migrations
`0008_treatment_plans` aditiva; nunca editar migraciones aplicadas; `makemigrations --check` limpio.

## Risks
Correspondencia frágil ítem↔línea si se edita la proforma; Agenda sin control previo; catálogo clínico provisional; concurrencia (mitigada con constraints y bloqueos).

## New dependencies
Ninguna. (Playwright no se instala.)
