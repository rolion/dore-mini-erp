# PLAN-2026-12-01-precargar-servicios-desde-hallazgos (v4)

**Task:** TASK-precargar-servicios-desde-hallazgos · **Modo:** COMPLETO · **Specification readiness:** READY
**DDRs / ADRs:** `docs/design/DDR-precargar-servicios-desde-hallazgos-configuracion-y-precarga.md` · `docs/design/DDR-precargar-servicios-desde-hallazgos-catalogo-de-diagnosticos.md` · `docs/adr/ADR-precargar-servicios-desde-hallazgos-servicio-por-condicion-y-sugerencias.md` · `docs/adr/ADR-precargar-servicios-desde-hallazgos-catalogo-de-diagnosticos.md` · (v4) `docs/adr/ADR-precargar-servicios-desde-hallazgos-diagnostico-unica-fuente.md` (reemplaza al ADR de servicio por condición)

## Objective
Permitir configurar por clínica el servicio predeterminado (y alternativas) de cada condición del odontograma y precargar el plan de tratamiento desde los hallazgos de una evaluación, sin duplicar, con revisión de cambios al enmendarse la evaluación y exigiendo evaluación de referencia para confirmar.
**v2:** catálogo de diagnósticos por pieza + condición + superficies con servicio opcional (sección «Diagnóstico», importación CSV), precarga y verificación del diagnóstico en el odontograma, y el servicio del diagnóstico como primera fuente de la sugerencia del plan.
**v4:** el catálogo de diagnósticos es la **única** fuente del servicio sugerido: se retira la configuración «Servicios por condición» (pantalla, API y alternativas) y el respaldo por condición.

## Context
Continúa `TASK-crear-planes-tratamiento-por-pieza-dental` (PR #150, mergeado). Hechos y decisiones del usuario en el TASK.

# Specification

## Domain context
Bounded Context **Odontología** (`dentistry`). Relacionados por adaptadores existentes: Servicios (catálogo activo y precio base), Personal. Sin cambios en Cobros, Agenda ni Cotizaciones.

## Ubiquitous language
| Término | Significado | Fuente |
|---|---|---|
| Servicio predeterminado | (Retirado en v4) Servicio sugerido para una condición, por empresa | Tarjeta PB-ODO-003 |
| Alternativas | (Retirado en v4) Otros servicios activos sugeridos para esa condición; el odontólogo sigue pudiendo elegir cualquier servicio activo | Tarjeta |
| Sugerencia | Ítem propuesto desde un hallazgo (`source = suggested`) | Tarjeta / ADR |
| Clave de hallazgo | `pieza\|condición\|superficies`; identifica el hallazgo entre enmiendas | ADR |
| Ajuste manual | Ítem sugerido cuyo servicio difiere del servicio resuelto | ADR |
| Condición de estado | `healthy`, `missing`: sin indicación de servicio por condición (provisional) | Hipótesis del TASK |
| Diagnóstico (catálogo) | Texto posible para una pieza + condición + superficies, con servicio opcional, por empresa | Usuario 2026-12-03 / ADR catálogo |
| Clave de diagnóstico | `pieza\|condición\|superficies\|texto normalizado` (recortado, espacios simples, minúsculas) | ADR catálogo |
| Servicio resuelto | Servicio del diagnóstico del catálogo si existe y está activo (v4: única fuente; antes, respaldo por condición) | Usuario 2026-12-03 («Diagnóstico primero»; v4 «opción B») |

## Current behavior
El plan se arma ítem por ítem (`application/treatment_plans.py:352-392`); `evaluation_id` es opcional siempre (`:341-350`, `domain/treatment_plan.py:187-192`); no existe configuración de servicios por diagnóstico.

## Expected behavior
Existe la configuración por condición; al crear/editar un plan en borrador con evaluación se ofrecen sugerencias que se guardan como ítems vinculados al hallazgo; si la evaluación se enmienda, el borrador se sincroniza con revisión de ajustes manuales; confirmar exige evaluación confirmada.

## Domain rules / invariants
- **INV-01** (Retirada en v4: la configuración por condición deja de usarse; sus tablas se eliminan con la migración `0011`.) Servicio predeterminado: por `(empresa, condición)` único; condición del catálogo del odontograma; `healthy`/`missing` no admiten servicio; predeterminado y alternativas deben ser servicios activos de la empresa al guardar; alternativas ≤ 10, sin repetidos ni incluir el predeterminado. Predeterminado vacío es válido (solo alternativas).
- **INV-02** Sugerencia: un ítem por hallazgo de pieza con servicio resuelto activo (INV-13) (cantidad 1, fase 1, sesiones 1, pieza y superficies del hallazgo, precio de catálogo vigente). (v4) Los hallazgos sin diagnóstico con servicio activo en el catálogo no generan ítem y se informan como «sin servicio» con motivo `no_diagnosis_service`, o `state_only` si la condición es de estado.
- **INV-03** Ítem con hallazgo: guarda `finding_id`, `finding_key`, `source` y `adjusted`; no hay dos ítems sugeridos con la misma `finding_key` en un plan (idempotencia); el hallazgo debe pertenecer a la evaluación de referencia del plan.
- **INV-04** `adjusted = true` cuando un ítem sugerido tiene un servicio distinto del servicio resuelto vigente al guardarlo (v4: el del diagnóstico; si no hay, cualquier servicio es ajuste); los demás campos del ítem son propios del plan y no cuentan.
- **INV-05** Quitar un ítem sugerido de un borrador agrega su clave a `dismissed_finding_keys`; la sincronización no la vuelve a proponer. Los ítems heredados de una versión anterior no se quitan, ajustan ni sincronizan.
- **INV-06** Sincronización (solo plan `draft`): agrega hallazgos nuevos con servicio (salvo descartados o ya presentes), retira ítems sugeridos no ajustados cuyo hallazgo desapareció, y devuelve a revisión los ajustados; sin resolución explícita (`keep`|`remove`) para cada uno, la operación no cambia nada. Al aplicar, `evaluation_id` pasa a la evaluación vigente. Repetirla no cambia nada más.
- **INV-07** Confirmar un plan exige `evaluation_id` de una evaluación confirmada del paciente. No cambia los planes ya confirmados.
- **INV-08** Las proformas presentadas y sus líneas/precios no se modifican; el precio de la proforma sigue siendo el de catálogo vigente al generarla (comportamiento existente).
- **INV-09** Todo filtra por `company_id`; la empresa sale de la sesión.
- **INV-10** (v2) Entrada del catálogo de diagnósticos: pieza FDI válida; condición del catálogo del odontograma; superficies válidas para la pieza y coherentes con el alcance de la condición (pieza completa → sin superficies; solo superficies → al menos una); diagnóstico obligatorio ≤ 500; servicio opcional, activo y de la empresa al guardar. Única por `(empresa, pieza, condición, superficies, texto normalizado)`.
- **INV-11** (v2) Opciones del odontograma: las entradas cuya pieza, condición y superficies coinciden exactamente con el hallazgo en edición. Una → se precarga si el campo está vacío o conserva la precarga anterior; varias → se ofrecen para elegir sin precargar (v4: como botones visibles; un clic la elige); ninguna → campo libre.
- **INV-12** (v2) Verificación al agregar hallazgo con diagnóstico escrito: si su clave no está en el catálogo, se pregunta agregar (no hay entradas para la combinación) o actualizar (hay entradas con otro texto). La respuesta nunca bloquea el hallazgo; sin diagnóstico no se verifica. Actualizar = agregar como otra opción (por defecto) o reemplazar una opción existente de esa combinación.
- **INV-13** (v2, v4) Servicio resuelto de un hallazgo (sugerencia, `adjusted` y sincronización): el del diagnóstico del catálogo si existe y está activo (aunque la condición sea de estado); si no, no hay servicio resuelto (v4: se retira el respaldo por condición).
- **INV-14** (v2) Importación CSV idempotente: crea solo claves nuevas; condición por abreviatura de «Hallazgo»; superficies por códigos de «Superficie» («Toda la pieza», «No aplica», «No registrada» → sin superficies; texto tras coma ignorado); «—» o vacío → sin servicio; servicio por nombre exacto sin distinguir mayúsculas entre los activos de la empresa, los no encontrados quedan sin servicio y se informan; filas inválidas (p. ej. «S/E») se omiten con motivo. Límites: `.csv`, ≤ 1 MB, ≤ 5000 filas.
- **INV-15** (v3) Columnas opcionales «Especialidad odontológica» (si supera 150 caracteres se corta a 150), «precio_servicio» y «duracion». Si un servicio nombrado no existe en el catálogo (ni activo ni inactivo) y su fila trae precio (decimal ≥ 0, hasta 2 decimales) y duración (minutos enteros > 0) válidos, se **crea** con esos valores (los de la primera fila del servicio) y el diagnóstico queda enlazado; un servicio que ya existe **no se modifica**; uno inactivo con ese nombre no se duplica (queda sin enlazar y se informa); sin precio/duración válidos no se crea (se informa como no encontrado). La especialidad se busca por nombre sin distinguir mayúsculas entre las activas; si no existe se **crea** en Personal; si el módulo Personal no está habilitado, el servicio se crea sin especialidad. El archivo se acepta en UTF-8 (con o sin BOM) o, si no lo es, en Windows-1252 (exportación de Excel). Todo en una transacción.

## Acceptance criteria
- **AC-01** (Retirado en v4.) Un administrador guarda el servicio predeterminado y alternativas de una condición; una condición inválida, `healthy`/`missing` con servicio, o un servicio inactivo/ajeno responde 400 por campo. Guardar dos veces lo mismo no cambia nada.
- **AC-02** Registrar la misma condición en dos piezas precarga dos ítems con su pieza, superficies y referencia al hallazgo; repetir el guardado o la precarga no duplica.
- **AC-03** (v4) Un hallazgo sin diagnóstico con servicio activo en el catálogo (o de estado) se informa como «sin servicio» con su motivo; se puede agregar manualmente un ítem con pieza y superficies ya llenas y completarlo.
- **AC-04** El odontólogo puede cambiar el servicio (a otro del catálogo activo) o quitar la sugerencia; el cambio marca «Ajustado» y el retiro no vuelve a proponerse.
- **AC-05** Tras enmendar la evaluación, «Revisar cambios» lista lo que se agrega, retira y requiere decisión; aplicar sin decidir los ajustados falla con 409 `review_required` sin cambios; con decisiones se aplica y repetir no cambia nada.
- **AC-06** Una proforma ya presentada conserva líneas y precios aunque cambie el catálogo de diagnósticos o la evaluación; el cambio posterior sigue el flujo de versiones (revisión del plan → nueva versión de proforma).
- **AC-07** Confirmar sin evaluación responde 400 con error en `evaluation_id`; con evaluación confirmada funciona; planes ya confirmados no cambian.
- **AC-08** Con evaluación confirmada y línea de proforma aceptada, el ítem sugerido queda habilitado para registrar sesión en la atención (regla existente de PB-ODO-004) y el ítem no aceptado sigue bloqueado.
- **AC-09** Aislamiento y permisos: otra empresa → 404/sin datos ajenos; sin acceso clínico → 403; módulo `dentistry`, `customers` o `services` deshabilitado → `module_disabled`; plan no borrador → 409 en sincronizar.
- **AC-10** La UI cubre cargando/vacío/error/éxito, evita doble envío, conserva el formulario ante fallos y todo texto está en es/en/pt.
- **AC-11** (v2) En «Diagnóstico» se crea, edita, filtra y elimina una entrada; una entrada inválida (pieza, condición, superficies incoherentes, servicio inactivo/ajeno) o duplicada responde 400 por campo.
- **AC-12** (v2) Importar el CSV de ejemplo crea las entradas válidas, enlaza los servicios existentes por nombre, informa los no encontrados y omite «S/E» con motivo; importarlo otra vez no crea nada.
- **AC-17** (v3) Importar el CSV con especialidad, precio y duración (en Windows-1252) crea los servicios que faltan con esos valores y las especialidades que faltan, enlaza los diagnósticos e informa lo creado; los servicios ya existentes conservan su precio y duración; repetirlo no crea nada nuevo.
- **AC-13** (v2) En el odontograma, con pieza 11 + caries + M y dos diagnósticos registrados, el campo ofrece ambos sin precargar; con uno solo, se precarga; al cambiar superficies se recalcula.
- **AC-14** (v2) Agregar un hallazgo con un diagnóstico nuevo para una combinación sin entradas pregunta si agregarlo; aceptar abre el diálogo con pieza, condición, superficies, diagnóstico y servicio, guarda la entrada y agrega el hallazgo; rechazar solo agrega el hallazgo.
- **AC-15** (v2) Con entradas existentes para la combinación y otro texto, se pregunta si actualizar la tabla; el diálogo permite agregar como otra opción o reemplazar una existente.
- **AC-16** (v2) Al sugerir el plan, un hallazgo cuyo diagnóstico tiene servicio activo en el catálogo propone ese servicio (también para `missing`); (v4) sin él, el hallazgo va a «sin servicio»; repetir no duplica y el ajuste se mide contra el servicio resuelto.

## Edge cases / Error cases
- Servicio de un diagnóstico desactivado después: la sugerencia no se genera y el hallazgo va a «sin servicio» (v4).
- Hallazgo cuya condición cambia en la enmienda: se trata como retirado + nuevo (por clave natural).
- Evaluación de referencia sin enmiendas: sincronizar no encuentra cambios (`changed = false`, nada que aplicar).
- Evaluación distinta de la cadena de la de referencia: 400 en `evaluation_id`.
- Evaluación sin hallazgos de pieza: sugerencias vacías (no es error).
- Concurrencia: dos sincronizaciones simultáneas del mismo plan se serializan con el bloqueo del plan; el segundo resultado es «sin cambios».
- (v2) Dos usuarios agregan la misma entrada a la vez: la restricción única responde 400 `diagnosis` al segundo; el hallazgo igual queda agregado.
- (v2, v4) Servicio del diagnóstico desactivado después: no se usa (sin respaldo por condición); la lista lo muestra «(inactivo)».
- (v2) Editar el texto de una entrada no cambia hallazgos ya guardados; dejan de coincidir para futuras sugerencias.
- (v2) CSV con encabezados faltantes, archivo vacío, otro formato o que supera límites: 400 `file` sin crear nada.

## Authorization / permissions
`CompanyClinicalPermission` (acceso clínico V1) y `required_modules = ('dentistry','customers','services')`. Backend como autoridad; la UI no es barrera.

## API contract
Base `/api/dentistry/`; errores 400 (por campo), 403, 404, 409 con `code`.
- **API-01** (Retirado en v4: el endpoint deja de existir.) `GET service-defaults/` → `{conditions:[{condition, name, treatable, default_service:{id,name,price,active}|null, alternatives:[{id,name,price,active}]}]}`; `PUT service-defaults/` `{items:[{condition, default_service_id|null, alternative_service_ids[]}]}` reemplaza la configuración (idempotente).
- **API-02** `GET patients/<customer_id>/treatment-plans/suggestions/?evaluation_id=` → `{evaluation:{id, sequence}, items:[{finding_id, finding_key, piece, surfaces, condition, service:{id,name}, unit_price}], without_service:[{finding_id, finding_key, piece, surfaces, condition, reason}]}`. Solo lectura. (v4) Sin `alternatives`; `reason` ∈ `no_diagnosis_service` | `state_only`.
- **API-03** Plan (POST/PUT existentes): cada ítem acepta opcionalmente `finding_id` y `source` (`manual`|`suggested`); la respuesta del plan agrega por ítem `finding:{id, key, condition, evaluation_sequence}|null`, `source`, `adjusted`. Aditivo y compatible.
- **API-04** `GET treatment-plans/<id>/evaluation-sync/` → `{changed, evaluation:{id, sequence}, add[], remove[], review:[{item_id, reason}]}`; `POST` mismo recurso `{evaluation_id?, resolutions:{item_id:'keep'|'remove'}}` aplica (409 `review_required`, `plan_not_draft`).
- **API-05** `POST treatment-plans/<id>/confirm/` (existente) falla con 400 `evaluation_id` si falta la evaluación.
- **API-06** (v2) `GET diagnoses/?piece=&condition=&q=&page=` → paginado `{count, results:[{id, piece, condition, surfaces[], diagnosis, service:{id,name,price,active}|null}]}`; `POST diagnoses/` crea; `PUT diagnoses/<id>/` reemplaza; `DELETE diagnoses/<id>/` borra (204). 400 por campo (`piece`, `condition`, `surfaces`, `diagnosis`, `service_id`).
- **API-07** (v2) `POST diagnoses/import/` (multipart `file`) → `{created, existing, skipped:[{row, reason}], services_not_found:[nombre]}`; 400 `file` si el archivo no es válido. (v3) Suma `services_created:[nombre]` y `specialties_created:[nombre]`.
- **API-08** (v2) `GET patients/<id>/treatment-plans/suggestions/` y la sincronización aplican INV-13 sin cambiar su forma.

## UI behavior
- **UI-01** (Retirada en v4: se quita la pantalla y su botón en la lista de planes.) Configuración «Servicios por diagnóstico» (DDR §1).
- **UI-02** Panel «Sugerencias del odontograma» en el formulario del plan, «Precargar», «Hallazgos sin servicio» + «Agregar manualmente», badges «Sugerido»/«Ajustado» (DDR §2). (v4) El selector de servicio ya no agrupa «Alternativas».
- **UI-03** Banner y diálogo «Revisar cambios» en el borrador (DDR §3).
- **UI-04** Error de «Confirmar» junto a «Evaluación de referencia» con foco (DDR §4).
- **UI-05** Detalle del plan: en cada ítem sugerido, referencia al hallazgo/odontograma de origen. (v4, crítica de diseño aprobada por el usuario) Metadatos con etiqueta (Paciente, Profesional responsable, Fecha `dd/MM/yyyy`), versión «· vN», evaluación de referencia enlazada al odontograma, acciones por ítem como botones de icono `btn-tbl-*` con `aria-label` y `title`, alertas tenues.
- **UI-06** (v2) Sección «Diagnóstico» (menú Odontología): lista con filtros, diálogo de alta/edición y borrado con confirmación (DDR catálogo §1).
- **UI-07** (v2) Diálogo «Importar CSV» con resumen de resultado (DDR catálogo §1). (v3) El resumen lista también servicios y especialidades creados; la ayuda menciona las columnas opcionales.
- **UI-08** (v2) Odontograma: opciones/precarga del diagnóstico y diálogos «Diagnóstico no registrado» / «¿Actualizar la tabla?» → diálogo de diagnóstico (DDR catálogo §2).
- **UI-09** (v2; retirada en v4 junto con UI-01) «Servicios por diagnóstico» pasa a llamarse «Servicios por condición» (DDR catálogo §3).
- **UI-10** (v4) Formularios y detalle del plan usan alertas tenues (design-system §5).

## Non-functional requirements
Sin texto hardcodeado (es/en/pt); dinero en `Decimal`; las sugerencias hacen una consulta de hallazgos y una lectura de servicios por lote; accesibilidad AA y teclado; sin dependencias nuevas.

## Out of scope
Subtipos de diagnóstico (no existen en el catálogo); roles distintos de administrador; (v2) exportar el catálogo, catálogo por defecto en empresas nuevas, ~~crear servicios al importar~~ (incluido desde v3: INV-15), validar el diagnóstico en el backend del odontograma (la tabla es una ayuda); escribir en proformas presentadas; precarga automática al confirmar una evaluación; editar el catálogo clínico; vincular proformas existentes; Agenda y sesiones (PB-ODO-004 ya existe y no cambia).

## Open questions
- Validación clínica del catálogo (qué condiciones llevan servicio): hereda `PENDING_CLINICAL_VALIDATION`; no bloquea (el conjunto de condiciones de estado vive en un solo dato del dominio).

# Test Specification

## Unit tests
`test_service_defaults_domain.py` (INV-01: condiciones, estados, alternativas) y ampliación de `test_treatment_plan_domain.py` (INV-03/05/07: unicidad de clave, descartes, `confirm` sin evaluación, copia en revisión). `suggest_items` y el cálculo de sincronización como funciones puras (INV-02/04/06).

## Integration tests
`test_service_defaults_api.py` y ampliación de `test_treatment_plan_api.py` (PostgreSQL): AC-01..AC-09; dos empresas; servicio inactivo; idempotencia con repetición; enmienda de evaluación real; proforma presentada intacta; regresión de confirmar/revisar/generar. `makemigrations --check`. Frontend (Karma): servicio API, pantalla de configuración, panel de sugerencias en el formulario, diálogo de sincronización, claves i18n (`i18n:check`).

(v2) Unit: `test_diagnoses_domain.py` (INV-10 normalización/validación, `parse_rows` con las variantes del CSV de ejemplo, INV-13 en `suggest`). Integración: `test_diagnoses_api.py` (AC-11/12 con el CSV de ejemplo recortado como fixture, dos empresas, permisos) y ampliación de `test_service_defaults_api.py` (AC-16). Frontend: specs de `diagnosis-list` (lista, diálogo, importación) y del odontograma (AC-13..15).

## E2E
**NO** — el flujo se cubre con integración de API y componentes; no se instala Playwright.

## Regression tests
Suites de `dentistry`, `test_boundaries`, specs de plan, formulario, detalle y menú; `npm run i18n:check`.

## Acceptance criteria mapping
| AC | Verification |
|---|---|
| AC-01 | Retirado en v4 |
| AC-02 | Unit `suggest_items`/INV-03 + API crear con sugerencias repetidas |
| AC-03 | API suggestions (`without_service`) + spec del panel |
| AC-04 | Unit INV-04/05 + API actualizar plan + spec del formulario |
| AC-05 | Unit sincronización + API evaluación enmendada real + spec del diálogo |
| AC-06 | API: proforma presentada antes/después de cambiar configuración y revisión |
| AC-07 | Unit INV-07 + API confirmar con/sin evaluación |
| AC-08 | API: sesión sobre ítem sugerido aceptado y no aceptado |
| AC-09 | API multiempresa, permisos, módulos, 409 no borrador |
| AC-10 | Specs de estados, doble envío y conservación; `i18n:check` |
| AC-11 | Unit INV-10 + API diagnoses CRUD + spec de la sección |
| AC-12 | Unit `parse_rows` + API import (repetida) + spec del diálogo de importación |
| AC-17 | Unit `parse_rows` (columnas opcionales) + API import en Windows-1252 (crea, no modifica existente, inactivo, repetición) + spec del resumen |
| AC-13 | Spec del odontograma (opciones, precarga, recálculo) |
| AC-14 | Spec del odontograma (diálogo agregar → POST → hallazgo agregado; rechazar) |
| AC-15 | Spec del odontograma (actualizar: otra opción / reemplazar → PUT) |
| AC-16 | Unit `suggest` con mapa de diagnósticos + API suggestions (v4: sin respaldo por condición) |

# Implementation Plan

## Architecture considerations
Ver ADR. Dominio sin Django; funciones puras de sugerencia y sincronización en `domain/`; el caso de uso compone repositorios existentes y `ServiceLookup`; bloqueo del plan antes de sincronizar (orden existente plan → proforma → atención).

## Proposed solution
Tablas nuevas de configuración, cuatro columnas aditivas en el ítem y una en el plan, casos de uso `ServiceDefaultsService` y extensión de `TreatmentPlanService` (sugerir, sincronizar, validar al guardar), vistas DRF delgadas y tres piezas de UI.

## Files/components affected
- **Backend (`backend/modules/dentistry/`):** `domain/service_defaults.py` (nuevo), `domain/treatment_plan.py` (campos de ítem y plan, `confirm`, descartes), `application/service_defaults.py` (nuevo), `application/treatment_plans.py` (sugerencias, sync, validación), `infrastructure/service_default_models.py` y repositorio (nuevos), `infrastructure/treatment_plan_models.py`/`treatment_plan_repository.py` (columnas, lectura de hallazgos), `api/service_default_views.py` (nuevo), `api/treatment_plan_views.py`, `api/urls.py`, `models.py`, `migrations/0009_service_defaults_and_suggestions.py`, tests; nota en `docs/architecture/ddd.md`.
- **(v2) Backend:** `domain/diagnoses.py` (nuevo), `domain/service_defaults.py` (`FindingRef.diagnosis`, servicio resuelto), `infrastructure/diagnosis_models.py` y `diagnosis_repository.py` (nuevos), `infrastructure/adapters.py` (`ServiceLookup.active_by_names`), `service_catalog/services.py` (`active_services_by_names`), `application/diagnoses.py` (nuevo), `application/treatment_plans.py` y `service_defaults.py` (mapa de diagnósticos), `api/diagnosis_views.py` (nuevo), `api/urls.py`, `models.py`, `migrations/0010_diagnoses.py`, `accounts/test_guards.py` si aplica, tests.
- **(v2) Frontend:** `models/diagnosis.ts`, `services/diagnoses-api.service.ts`, `pages/diagnosis-list.component.*` (+ diálogos de edición e importación), `pages/odontogram.component.*` (opciones, verificación y diálogos), `dentistry.routes.ts`, `assets/data/routes.json` (menú), i18n es/en/pt (`MENUITEMS.DENTISTRY.DIAGNOSES`, `DENTISTRY.DIAGNOSES.*`, renombre de `CFG_TITULO/CFG_BOTON`), specs.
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
10. (v2) Dominio `diagnoses.py` (INV-10, `parse_rows` INV-14) + unit tests.
11. (v2) Modelo, migración `0010_diagnoses`, repositorio, fachada `active_services_by_names` y adaptador.
12. (v2) Casos de uso y API CRUD + importación (API-06/07; AC-11/12, AC-09 para la sección).
13. (v2) Servicio resuelto en `suggest`/`compute_sync`/`adjusted` (INV-13, API-08; AC-16) + regresión de sugerencias y sincronización.
14. (v2) Frontend: modelos, servicio API, sección «Diagnóstico» con diálogo e importación, ruta y menú (UI-06/07).
15. (v2) Frontend: odontograma — opciones, precarga, verificación y diálogos (UI-08; AC-13..15); renombre UI-09; i18n.
16. (v2) Regresión completa, lint, build, `i18n:check`, `makemigrations --check`, nota en `ddd.md`.
17. (v3) Fachadas `service_catalog.create_service` y `personnel.ensure_specialties`; `services_by_names` con inactivos; adaptadores; lectura Windows-1252; `parse_rows` e `import_rows` con creación (INV-15, AC-17) + tests.
18. (v3) Frontend: resumen con creados, ayuda e i18n; regresión, lint, build.
19. (v4) Backend: `resolve`/`suggest`/`compute_sync` sin reglas ni alternativas; motivo `no_diagnosis_service`; `TreatmentPlanService` sin `defaults`; se quitan `ServiceDefaultsService`, repositorio, vista y ruta `service-defaults/`; migración `0011` que elimina los modelos `ServiceDefault*` y sus tablas. Tests reescritos sobre el catálogo de diagnósticos (AC-02..09, AC-16).
20. (v4) Frontend: se quitan la pantalla «Servicios por condición», su servicio API, ruta y botón, «Alternativas» del formulario y claves i18n sin uso; motivos de «sin servicio» actualizados; detalle y formulario con alertas tenues y espacios (UI-05, UI-10).
21. (v4) Regresión completa, lint, build, `i18n:check`, `makemigrations --check`; ADR nuevo y notas en DDR/`ddd.md`.

## Database / migrations
`0009_service_defaults_and_suggestions` aditiva: tablas `dentistry_service_default` y `dentistry_service_default_alternative`; en ítem `finding_id` (UUID null), `finding_key` (varchar), `source` (default `manual`), `adjusted` (default false), restricción única condicional `(plan, finding_key)` cuando `source='suggested'`; en plan `dismissed_finding_keys` (JSON, default `[]`). Nunca editar `0008`.
(v2) `0010_diagnoses` aditiva: tabla `dentistry_diagnosis` (`company_id`, `piece`, `condition`, `surfaces`, `diagnosis`, `diagnosis_key`, `service_id` null, `created_by`, `created_at`, `updated_at`), única `(company_id, piece, condition, surfaces, diagnosis_key)`, índice `(company_id, piece)`. `0009` no se edita.
(v4) `0011_remove_service_defaults`: elimina las tablas `dentistry_service_default` y `dentistry_service_default_alternative` (creadas en `0009` en este mismo PR, nunca desplegadas). `0009` y `0010` no se editan.

## Risks
Cambio de regla de «confirmar» (sin evaluación ya no se confirma; se informa al usuario); correspondencia por clave natural; catálogo clínico provisional; tamaño backend + frontend.

## New dependencies
Ninguna (CSV con la librería estándar).

## Changelog
- **v2** (2026-12-03): [Specification] Catálogo de diagnósticos por pieza + condición + superficies con servicio opcional, sección «Diagnóstico» con importación CSV, precarga y verificación del diagnóstico en el odontograma y servicio del diagnóstico como primera fuente de la sugerencia (INV-10..14, AC-11..16, API-06..08, UI-06..09). Pedido y aprobado explícitamente por el usuario en el chat, con sus decisiones: dentro del PR #151, «Diagnóstico primero», «Lista para elegir», «Importar desde la sección». [Implementation Plan] Pasos 10-16 y migración `0010`.
- **v3** (2026-12-03): [Specification] La importación crea servicios y especialidades faltantes con precio, duración y especialidad del CSV, sin modificar servicios existentes, y acepta Windows-1252 (INV-15, AC-17, API-07 y UI-07 ampliados). Pedido y aprobado por el usuario en el chat: «Crearlo», «No tocarlo», «Crearla (especialidad)», «Dentro del PR #151». [Implementation Plan] Pasos 17-18; sin migraciones.
- **v4** (2026-12-03): [Specification] El catálogo de diagnósticos es la única fuente del servicio sugerido: se retiran la configuración por condición y sus alternativas (INV-01, AC-01, API-01, UI-01, UI-09 retirados; INV-02/04/13, AC-03/04/06/16, API-02 y casos borde ajustados; motivo `no_diagnosis_service`). Aprobado por el usuario en el chat («opción B», tras ver que la pantalla no se relaciona con pieza ni superficie). También recoge cambios ya aprobados tras v3 (REV-2026-12-03-13): INV-15 corta la especialidad a 150 caracteres (pedido del usuario), INV-11/UI-08 opciones como botones, UI-05 detalle del plan rediseñado según la crítica de diseño aprobada, UI-10 alertas tenues. El campo `basis` que se agregó a API-02 tras v3 se retira con el respaldo por condición. [Implementation Plan] Pasos 19-21; migración `0011_remove_service_defaults` (tras REV-2026-12-03-14: las tablas de `0009` nunca llegaron a producción). Nuevo ADR `ADR-precargar-servicios-desde-hallazgos-diagnostico-unica-fuente`.
