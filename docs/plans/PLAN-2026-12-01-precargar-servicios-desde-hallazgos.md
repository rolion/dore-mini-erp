# PLAN-2026-12-01-precargar-servicios-desde-hallazgos (v1)

**Task:** TASK-precargar-servicios-desde-hallazgos · **Modo:** COMPLETO · **Specification readiness:** READY
**DDRs / ADRs:** `docs/design/DDR-precargar-servicios-desde-hallazgos-configuracion-y-precarga.md` · `docs/adr/ADR-precargar-servicios-desde-hallazgos-servicio-por-condicion-y-sugerencias.md`

## Objective
Permitir configurar por clínica el servicio predeterminado (y alternativas) de cada condición del odontograma y precargar el plan de tratamiento desde los hallazgos de una evaluación, sin duplicar, con revisión de cambios al enmendarse la evaluación y exigiendo evaluación de referencia para confirmar.

## Context
Continúa `TASK-crear-planes-tratamiento-por-pieza-dental` (PR #150, mergeado). Hechos y decisiones del usuario en el TASK.

# Specification

## Domain context
Bounded Context **Odontología** (`dentistry`). Relacionados por adaptadores existentes: Servicios (catálogo activo y precio base), Personal. Sin cambios en Cobros, Agenda ni Cotizaciones.

## Ubiquitous language
| Término | Significado | Fuente |
|---|---|---|
| Servicio predeterminado | Servicio sugerido para una condición, por empresa | Tarjeta PB-ODO-003 |
| Alternativas | Otros servicios activos que el odontólogo puede elegir para esa condición | Tarjeta |
| Sugerencia | Ítem propuesto desde un hallazgo (`source = suggested`) | Tarjeta / ADR |
| Clave de hallazgo | `pieza\|condición\|superficies`; identifica el hallazgo entre enmiendas | ADR |
| Ajuste manual | Ítem sugerido cuyo servicio difiere del predeterminado | ADR |
| Condición de estado | `healthy`, `missing`: sin indicación de servicio (provisional) | Hipótesis del TASK |

## Current behavior
El plan se arma ítem por ítem (`application/treatment_plans.py:352-392`); `evaluation_id` es opcional siempre (`:341-350`, `domain/treatment_plan.py:187-192`); no existe configuración de servicios por diagnóstico.

## Expected behavior
Existe la configuración por condición; al crear/editar un plan en borrador con evaluación se ofrecen sugerencias que se guardan como ítems vinculados al hallazgo; si la evaluación se enmienda, el borrador se sincroniza con revisión de ajustes manuales; confirmar exige evaluación confirmada.

## Domain rules / invariants
- **INV-01** Servicio predeterminado: por `(empresa, condición)` único; condición del catálogo del odontograma; `healthy`/`missing` no admiten servicio; predeterminado y alternativas deben ser servicios activos de la empresa al guardar; alternativas ≤ 10, sin repetidos ni incluir el predeterminado. Predeterminado vacío es válido (solo alternativas).
- **INV-02** Sugerencia: un ítem por hallazgo de pieza con servicio predeterminado activo (cantidad 1, fase 1, sesiones 1, pieza y superficies del hallazgo, precio de catálogo vigente). Hallazgos sin predeterminado, con servicio inactivo o de condición de estado no generan ítem y se informan como «sin servicio».
- **INV-03** Ítem con hallazgo: guarda `finding_id`, `finding_key`, `source` y `adjusted`; no hay dos ítems sugeridos con la misma `finding_key` en un plan (idempotencia); el hallazgo debe pertenecer a la evaluación de referencia del plan.
- **INV-04** `adjusted = true` cuando un ítem sugerido tiene un servicio distinto del predeterminado vigente al guardarlo; los demás campos del ítem son propios del plan y no cuentan.
- **INV-05** Quitar un ítem sugerido de un borrador agrega su clave a `dismissed_finding_keys`; la sincronización no la vuelve a proponer. Los ítems heredados de una versión anterior no se quitan, ajustan ni sincronizan.
- **INV-06** Sincronización (solo plan `draft`): agrega hallazgos nuevos con servicio (salvo descartados o ya presentes), retira ítems sugeridos no ajustados cuyo hallazgo desapareció, y devuelve a revisión los ajustados; sin resolución explícita (`keep`|`remove`) para cada uno, la operación no cambia nada. Al aplicar, `evaluation_id` pasa a la evaluación vigente. Repetirla no cambia nada más.
- **INV-07** Confirmar un plan exige `evaluation_id` de una evaluación confirmada del paciente. No cambia los planes ya confirmados.
- **INV-08** Las proformas presentadas y sus líneas/precios no se modifican; el precio de la proforma sigue siendo el de catálogo vigente al generarla (comportamiento existente).
- **INV-09** Todo filtra por `company_id`; la empresa sale de la sesión.

## Acceptance criteria
- **AC-01** Un administrador guarda el servicio predeterminado y alternativas de una condición; una condición inválida, `healthy`/`missing` con servicio, o un servicio inactivo/ajeno responde 400 por campo. Guardar dos veces lo mismo no cambia nada.
- **AC-02** Registrar la misma condición en dos piezas precarga dos ítems con su pieza, superficies y referencia al hallazgo; repetir el guardado o la precarga no duplica.
- **AC-03** Un hallazgo sin predeterminado, con servicio inactivo o de estado se informa como «sin servicio»; se puede agregar manualmente un ítem con pieza y superficies ya llenas y completarlo.
- **AC-04** El odontólogo puede cambiar el servicio (a una alternativa u otro del catálogo activo) o quitar la sugerencia; el cambio marca «Ajustado» y el retiro no vuelve a proponerse.
- **AC-05** Tras enmendar la evaluación, «Revisar cambios» lista lo que se agrega, retira y requiere decisión; aplicar sin decidir los ajustados falla con 409 `review_required` sin cambios; con decisiones se aplica y repetir no cambia nada.
- **AC-06** Una proforma ya presentada conserva líneas y precios aunque cambie la configuración o la evaluación; el cambio posterior sigue el flujo de versiones (revisión del plan → nueva versión de proforma).
- **AC-07** Confirmar sin evaluación responde 400 con error en `evaluation_id`; con evaluación confirmada funciona; planes ya confirmados no cambian.
- **AC-08** Con evaluación confirmada y línea de proforma aceptada, el ítem sugerido queda habilitado para registrar sesión en la atención (regla existente de PB-ODO-004) y el ítem no aceptado sigue bloqueado.
- **AC-09** Aislamiento y permisos: otra empresa → 404/sin datos ajenos; sin acceso clínico → 403; módulo `dentistry`, `customers` o `services` deshabilitado → `module_disabled`; plan no borrador → 409 en sincronizar.
- **AC-10** La UI cubre cargando/vacío/error/éxito, evita doble envío, conserva el formulario ante fallos y todo texto está en es/en/pt.

## Edge cases / Error cases
- Servicio predeterminado desactivado después de configurarlo: la sugerencia no se genera, el hallazgo va a «sin servicio» y la pantalla de configuración lo marca «Inactivo».
- Hallazgo cuya condición cambia en la enmienda: se trata como retirado + nuevo (por clave natural).
- Evaluación de referencia sin enmiendas: sincronizar no encuentra cambios (`changed = false`, nada que aplicar).
- Evaluación distinta de la cadena de la de referencia: 400 en `evaluation_id`.
- Evaluación sin hallazgos de pieza: sugerencias vacías (no es error).
- Concurrencia: dos sincronizaciones simultáneas del mismo plan se serializan con el bloqueo del plan; el segundo resultado es «sin cambios».

## Authorization / permissions
`CompanyClinicalPermission` (acceso clínico V1) y `required_modules = ('dentistry','customers','services')`. Backend como autoridad; la UI no es barrera.

## API contract
Base `/api/dentistry/`; errores 400 (por campo), 403, 404, 409 con `code`.
- **API-01** `GET service-defaults/` → `{conditions:[{condition, name, treatable, default_service:{id,name,price,active}|null, alternatives:[{id,name,price,active}]}]}`; `PUT service-defaults/` `{items:[{condition, default_service_id|null, alternative_service_ids[]}]}` reemplaza la configuración (idempotente).
- **API-02** `GET patients/<customer_id>/treatment-plans/suggestions/?evaluation_id=` → `{evaluation:{id, sequence}, items:[{finding_id, finding_key, piece, surfaces, condition, service:{id,name}, unit_price, alternatives[]}], without_service:[{finding_id, finding_key, piece, surfaces, condition, reason}]}`. Solo lectura.
- **API-03** Plan (POST/PUT existentes): cada ítem acepta opcionalmente `finding_id` y `source` (`manual`|`suggested`); la respuesta del plan agrega por ítem `finding:{id, key, condition, evaluation_sequence}|null`, `source`, `adjusted`. Aditivo y compatible.
- **API-04** `GET treatment-plans/<id>/evaluation-sync/` → `{changed, evaluation:{id, sequence}, add[], remove[], review:[{item_id, reason}]}`; `POST` mismo recurso `{evaluation_id?, resolutions:{item_id:'keep'|'remove'}}` aplica (409 `review_required`, `plan_not_draft`).
- **API-05** `POST treatment-plans/<id>/confirm/` (existente) falla con 400 `evaluation_id` si falta la evaluación.

## UI behavior
- **UI-01** Configuración «Servicios por diagnóstico» (DDR §1) con estados y guardado idempotente.
- **UI-02** Panel «Sugerencias del odontograma» en el formulario del plan, «Precargar», «Hallazgos sin servicio» + «Agregar manualmente», badges «Sugerido»/«Ajustado» (DDR §2).
- **UI-03** Banner y diálogo «Revisar cambios» en el borrador (DDR §3).
- **UI-04** Error de «Confirmar» junto a «Evaluación de referencia» con foco (DDR §4).
- **UI-05** Detalle del plan: en cada ítem sugerido, referencia al hallazgo/odontograma de origen.

## Non-functional requirements
Sin texto hardcodeado (es/en/pt); dinero en `Decimal`; las sugerencias hacen una consulta de hallazgos y una lectura de servicios por lote; accesibilidad AA y teclado; sin dependencias nuevas.

## Out of scope
Subtipos de diagnóstico (no existen en el catálogo); roles distintos de administrador; escribir en proformas presentadas; precarga automática al confirmar una evaluación; editar el catálogo clínico; vincular proformas existentes; Agenda y sesiones (PB-ODO-004 ya existe y no cambia).

## Open questions
- Validación clínica del catálogo (qué condiciones llevan servicio): hereda `PENDING_CLINICAL_VALIDATION`; no bloquea (el conjunto de condiciones de estado vive en un solo dato del dominio).

# Test Specification

## Unit tests
`test_service_defaults_domain.py` (INV-01: condiciones, estados, alternativas) y ampliación de `test_treatment_plan_domain.py` (INV-03/05/07: unicidad de clave, descartes, `confirm` sin evaluación, copia en revisión). `suggest_items` y el cálculo de sincronización como funciones puras (INV-02/04/06).

## Integration tests
`test_service_defaults_api.py` y ampliación de `test_treatment_plan_api.py` (PostgreSQL): AC-01..AC-09; dos empresas; servicio inactivo; idempotencia con repetición; enmienda de evaluación real; proforma presentada intacta; regresión de confirmar/revisar/generar. `makemigrations --check`. Frontend (Karma): servicio API, pantalla de configuración, panel de sugerencias en el formulario, diálogo de sincronización, claves i18n (`i18n:check`).

## E2E
**NO** — el flujo se cubre con integración de API y componentes; no se instala Playwright.

## Regression tests
Suites de `dentistry`, `test_boundaries`, specs de plan, formulario, detalle y menú; `npm run i18n:check`.

## Acceptance criteria mapping
| AC | Verification |
|---|---|
| AC-01 | Unit INV-01 + API service-defaults + spec de configuración |
| AC-02 | Unit `suggest_items`/INV-03 + API crear con sugerencias repetidas |
| AC-03 | API suggestions (`without_service`) + spec del panel |
| AC-04 | Unit INV-04/05 + API actualizar plan + spec del formulario |
| AC-05 | Unit sincronización + API evaluación enmendada real + spec del diálogo |
| AC-06 | API: proforma presentada antes/después de cambiar configuración y revisión |
| AC-07 | Unit INV-07 + API confirmar con/sin evaluación |
| AC-08 | API: sesión sobre ítem sugerido aceptado y no aceptado |
| AC-09 | API multiempresa, permisos, módulos, 409 no borrador |
| AC-10 | Specs de estados, doble envío y conservación; `i18n:check` |

# Implementation Plan

## Architecture considerations
Ver ADR. Dominio sin Django; funciones puras de sugerencia y sincronización en `domain/`; el caso de uso compone repositorios existentes y `ServiceLookup`; bloqueo del plan antes de sincronizar (orden existente plan → proforma → atención).

## Proposed solution
Tablas nuevas de configuración, cuatro columnas aditivas en el ítem y una en el plan, casos de uso `ServiceDefaultsService` y extensión de `TreatmentPlanService` (sugerir, sincronizar, validar al guardar), vistas DRF delgadas y tres piezas de UI.

## Files/components affected
- **Backend (`backend/modules/dentistry/`):** `domain/service_defaults.py` (nuevo), `domain/treatment_plan.py` (campos de ítem y plan, `confirm`, descartes), `application/service_defaults.py` (nuevo), `application/treatment_plans.py` (sugerencias, sync, validación), `infrastructure/service_default_models.py` y repositorio (nuevos), `infrastructure/treatment_plan_models.py`/`treatment_plan_repository.py` (columnas, lectura de hallazgos), `api/service_default_views.py` (nuevo), `api/treatment_plan_views.py`, `api/urls.py`, `models.py`, `migrations/0009_service_defaults_and_suggestions.py`, tests; nota en `docs/architecture/ddd.md`.
- **Frontend (`features/dentistry/`):** `models/treatment-plan.ts` y `models/service-defaults.ts`, `services/treatment-plans-api.service.ts` y `service-defaults-api.service.ts`, `pages/service-defaults.component.*`, `pages/treatment-plan-form.component.*` (panel), `pages/treatment-plan-detail.component.*` (banner, diálogo, origen), `components/treatment-plan-sync-dialog`, `dentistry.routes.ts`, botón en `treatment-plan-list`, `assets/i18n/{es,en,pt}.json`, specs.

## Implementation steps
1. Dominio: `service_defaults`, campos de ítem/plan, `confirm` con evaluación, funciones puras de sugerencia y sincronización + unit tests (INV-01..07).
2. Modelos y migración `0009`; repositorios (configuración, hallazgos de evaluación).
3. Casos de uso y API de configuración (API-01; AC-01, AC-09).
4. Sugerencias y guardado con hallazgo/`adjusted`/descartes (API-02, API-03; AC-02..04, AC-08).
5. Sincronización (API-04; AC-05, AC-06) y confirmar con evaluación (API-05; AC-07); pruebas de integración.
6. Frontend: modelos, servicios API y pantalla de configuración (UI-01).
7. Frontend: panel de sugerencias y errores de confirmar en el formulario (UI-02, UI-04), origen en el detalle (UI-05).
8. Frontend: banner y diálogo de sincronización (UI-03); i18n es/en/pt.
9. Regresión completa, lint, build, `i18n:check`, `makemigrations --check`, nota en `ddd.md`.

## Database / migrations
`0009_service_defaults_and_suggestions` aditiva: tablas `dentistry_service_default` y `dentistry_service_default_alternative`; en ítem `finding_id` (UUID null), `finding_key` (varchar), `source` (default `manual`), `adjusted` (default false), restricción única condicional `(plan, finding_key)` cuando `source='suggested'`; en plan `dismissed_finding_keys` (JSON, default `[]`). Nunca editar `0008`.

## Risks
Cambio de regla de «confirmar» (sin evaluación ya no se confirma; se informa al usuario); correspondencia por clave natural; catálogo clínico provisional; tamaño backend + frontend.

## New dependencies
Ninguna.
