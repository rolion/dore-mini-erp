# TASK-precargar-servicios-desde-hallazgos: Servicio predeterminado por diagnóstico y precarga en el plan (PB-ODO-003, parte 2)

**Etapa actual:** REVIEW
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
| 2026-12-01 | ENGINEERING → REVIEW | Implementación completa y autoverificaciones propias | delivery-build |
| 2026-12-01 | REVIEW → PUBLISH | Quality Gate: PASS con 2 hallazgos Low abiertos (REV-01 visual, REV-02 lint heredado) | delivery-publish |
| 2026-12-03 | PUBLISH → INVESTIGATION → DESIGN → ARCHITECTURE → PLANNING | Ampliación pedida por el usuario dentro del mismo PR: catálogo de diagnósticos, precarga y verificación en el odontograma; 4 decisiones respondidas | delivery-start |
| 2026-12-03 | PLANNING → ENGINEERING | Plan v2 READY (Specification ampliada con aprobación explícita del usuario) | delivery-start |
| 2026-12-03 | ENGINEERING → REVIEW | Implementación v2 completa y autoverificaciones propias | delivery-build |
| 2026-12-03 | REVIEW (FAIL) | Quality Gate v2: FAIL solo por 2 tests de `sales` con fecha fija, fuera del diff (REV-2026-12-03-01); 3 hallazgos Low | delivery-publish |
| 2026-12-03 | REVIEW → PUBLISH | Merge de `origin/main` (#153 arregla las fechas); Quality Gate re-ejecutado: PASS, 1 Medium y 1 Low visuales | delivery-publish |
| 2026-12-03 | PUBLISH → PLANNING → ENGINEERING | Plan v3: la importación crea servicios y especialidades faltantes (columnas nuevas del CSV) y acepta Windows-1252; 4 decisiones del usuario | delivery-start |
| 2026-12-03 | ENGINEERING → REVIEW | Implementación v3 completa y autoverificaciones propias | delivery-build |
| 2026-12-03 | REVIEW → PUBLISH | Quality Gate v3: PASS; 2 Medium y 2 Low nuevos | delivery-publish |
| 2026-12-03 | PUBLISH (re-gate) | Quality Gate sobre los ajustes de UX posteriores a v3: PASS; 3 Low nuevos (REV-2026-12-03-11..13) | delivery-publish |
| 2026-12-03 | PUBLISH → PLANNING → ENGINEERING | Plan v4: el catálogo de diagnósticos es la única fuente del servicio sugerido; se retira «Servicios por condición» (decisión del usuario, «opción B»); ADR nuevo | delivery-start |
| 2026-12-03 | ENGINEERING → REVIEW | Implementación v4 y REV-2026-12-03-11..13 resueltos; autoverificaciones propias | delivery-build |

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

**Ampliación del 2026-12-03 (palabras del usuario, resumidas fielmente).** Nueva sección «Diagnóstico» en Odontología para registrar diagnósticos posibles y el servicio posible asociado. En el odontograma, al seleccionar pieza y superficie se precarga el diagnóstico en el campo «Diagnóstico». Al agregar el hallazgo se verifica que pieza, superficies y diagnóstico existan en la tabla; si no, un popup avisa que no existe y pregunta si agregarlo; si acepta, otro popup muestra pieza, superficies, diagnóstico y servicio asociado. Si la pieza y superficie ya tienen un diagnóstico y el doctor escribe uno nuevo, se pregunta si actualizar la tabla y se muestra el popup con la información para actualizar. Archivo de ejemplo: `diagnosticos_denticion_permanente (1).csv` (columnas «Nombre diente», «Pieza», «Hallazgo», «Superficie», «Diagnóstico», «Servicio posible»; 580 filas, piezas 11-48, 15 servicios como texto y «—», 52 combinaciones pieza + hallazgo + superficie con más de un diagnóstico, filas «S/E · Sin evaluar»).
Decisiones del usuario (2026-12-03): 5. va **dentro del PR #151**; 6. **«Diagnóstico primero»**: el plan usa el servicio del diagnóstico del hallazgo y, si no tiene, el de la condición; 7. varias opciones por combinación → **lista para elegir** (una sola se precarga); 8. el CSV se **importa desde la sección**, enlazando servicios por nombre y dejando sin servicio los que no existan.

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
- (v2) `backend/modules/dentistry/infrastructure/evaluation_models.py:45-57` — el hallazgo ya tiene `diagnosis` (texto ≤ 500, `domain/odontogram.py:9,76`); no hay catálogo de diagnósticos.
- (v2) `frontend/panel_admin/src/app/features/dentistry/pages/odontogram.component.ts:82-87,279-325` y `.html:255-291` — formulario de hallazgo (condición, superficies por checkbox, `textarea` de diagnóstico, notas) y `addFinding()` sin consulta al servidor; diálogos con `NgbModal` (`:390-425`).
- (v2) `backend/modules/dentistry/domain/odontogram_catalog.py:20-25,92-95` — superficies `M D V O I P L`, `valid_surfaces(piece)` y alcance `whole/surfaces/either` por condición; abreviaturas `SAN CAR OBT COR AUS END IMP FRA OTR` (el CSV trae además `S/E`).
- (v2) `frontend/panel_admin/src/assets/data/routes.json:70-105` — menú de Odontología (Pacientes, Planes de tratamiento, Citas…).
- (v2) `backend/modules/data_import/infrastructure/file_parsers.py` — lector CSV con límites, pero es infraestructura de otro módulo (no se importa); `service_catalog/services.py:21,31` solo busca por id.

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
Ver [DDR-precargar-servicios-desde-hallazgos-configuracion-y-precarga](../design/DDR-precargar-servicios-desde-hallazgos-configuracion-y-precarga.md) y (v2) [DDR-precargar-servicios-desde-hallazgos-catalogo-de-diagnosticos](../design/DDR-precargar-servicios-desde-hallazgos-catalogo-de-diagnosticos.md).

## Arquitectura
Ver [ADR-precargar-servicios-desde-hallazgos-servicio-por-condicion-y-sugerencias](../adr/ADR-precargar-servicios-desde-hallazgos-servicio-por-condicion-y-sugerencias.md) y (v2) [ADR-precargar-servicios-desde-hallazgos-catalogo-de-diagnosticos](../adr/ADR-precargar-servicios-desde-hallazgos-catalogo-de-diagnosticos.md).

## Plan
[PLAN-2026-12-01-precargar-servicios-desde-hallazgos](../plans/PLAN-2026-12-01-precargar-servicios-desde-hallazgos.md) v4 · COMPLETO · Specification readiness: READY (v2: catálogo de diagnósticos, INV-10..14, AC-11..16; v3: crear servicios y especialidades al importar, INV-15, AC-17; v4: el catálogo de diagnósticos es la única fuente del servicio sugerido, se retira «Servicios por condición»).

## Implementación
**Backend (`backend/modules/dentistry/`).** Dominio `domain/service_defaults.py` (reglas, `suggest`, `compute_sync`, clave natural de hallazgo) y ampliación de `domain/treatment_plan.py` (ítem con `finding_id/finding_key/source/adjusted`, plan con `dismissed_finding_keys`, `confirm()` exige evaluación, `apply_sync`). Modelos `service_default_models.py` y columnas aditivas, migración `0009_service_defaults_and_suggestions`, repositorios (`service_default_repository.py`, hallazgos y cadena de enmiendas en `treatment_plan_repository.py`), casos de uso `application/service_defaults.py` y ampliación de `treatment_plans.py` (sugerencias, sincronización, validación del vínculo al guardar), API `service-defaults/`, `patients/<id>/treatment-plans/suggestions/` y `treatment-plans/<id>/evaluation-sync/`.
**Frontend (`features/dentistry/`).** Pantalla `service-defaults` (ruta `treatment-plans/servicios`, botón en el listado), panel de sugerencias y badges «Sugerido/Ajustado» en el formulario, origen del ítem, banner y diálogo «Revisar cambios» y aviso de evaluación faltante en el detalle; servicios API, modelos e i18n es/en/pt.
**Cobertura.** INV-01 → `test_service_defaults_domain.py` y API de configuración; INV-02/03 y AC-02/03 → unit de `suggest`, `ServiceDefaultsApiTests` y specs del formulario; INV-04/05 y AC-04 → unit del plan y API (`adjusted`, descarte); INV-06 y AC-05 → unit de `compute_sync`, API con enmienda real y spec del diálogo; INV-07 y AC-07 → unit + API de confirmar; INV-08 y AC-06/08 → API (proforma presentada intacta, sesión solo del ítem aceptado); AC-09 → API multiempresa/permisos/módulos; AC-10 → specs de estados, doble envío y conservación de datos, `i18n:check`.
**Verificación propia (no es el Quality Gate).** Backend `dentistry` + `accounts` + fronteras: 283 OK (PostgreSQL); `makemigrations --check` limpio; ruff/flake8 sin avisos nuevos en lo cambiado (salvo líneas largas de la migración generada y dos de `test_guards.py` previas). Frontend: `ng test` 2021 OK, `ng lint`, `ng build` e `i18n:check` (2882 claves, 0 faltantes) limpios. **No verificado visualmente en navegador.**
**Desviaciones respecto al plan.** (1) `accounts/test_guards.py` ya fallaba en `main` por `TreatmentPlanItemModel` (tabla hija de #150 sin declarar): se declaró como hija junto con `ServiceDefaultAlternativeModel`. (2) Las pruebas existentes de planes se ajustaron al nuevo requisito (el ayudante de pruebas crea una evaluación confirmada); es la consecuencia directa de INV-07. (3) DDR §4: sin campo de evaluación en el detalle, el error de «Confirmar» se muestra en una alerta de la página con enlace a «Elegir evaluación» (abre el formulario en ese campo) en lugar de enfocar el campo. (4) Nota nueva en `docs/architecture/ddd.md`.
**Deuda técnica / límites.** La clave natural trata una condición cambiada como «retirado + nuevo»; el catálogo clínico sigue provisional (`healthy`/`missing` sin servicio); el worktree usa `node_modules` enlazado al repo principal (no versionado).
**UI.** Pantallas de referencia: «Formulario de configuración» (`settings/module-settings`) para la configuración, «Formulario con líneas» (`treatment-plan-form` existente) para el panel y el patrón `<dialog>` de `treatment-plan-detail`; sin componentes nuevos en `shared/` y sin cambios al sistema de diseño.

### Implementación v2 (catálogo de diagnósticos)
**Backend.** Dominio puro `domain/diagnoses.py` (clave `pieza|condición|superficies|texto normalizado`, `validate`, lectura del CSV con sus variantes de hallazgo y superficie) y `resolve` en `domain/service_defaults.py` (servicio del diagnóstico primero, regla de la condición como respaldo y alternativa). Modelo `DiagnosisModel` (`dentistry_diagnosis`), migración `0010_diagnoses`, `DjangoDiagnosisRepository`, lector `diagnosis_csv.py` (≤1 MB, ≤5000 filas, `;` o `,`), casos de uso `application/diagnoses.py`, API `diagnoses/`, `diagnoses/<id>/`, `diagnoses/import/`. Fachada `service_catalog.services.active_services_by_names` (solo lectura). Sugerencias, sincronización y `adjusted` usan el servicio resuelto.
**Frontend.** Sección «Diagnóstico» (`/pocketbiz/dentistry/diagnoses`, menú Odontología): lista con filtros, diálogo compartido `components/diagnosis-dialog` (alta, edición, y desde el odontograma «agregar» o «actualizar» con pieza, condición y superficies fijas), borrado con confirmación e «Importar CSV» con resumen. Odontograma: carga del catálogo de la pieza al seleccionarla, campo diagnóstico como `input` + `datalist`, precarga de la única opción sin pisar lo escrito, y tras agregar el hallazgo los avisos «Diagnóstico no registrado» / «¿Actualizar la tabla?» que abren el diálogo. Renombre a «Servicios por condición». i18n es/en/pt.
**Cobertura.** INV-10/14 y AC-11/12 → `test_diagnoses_domain.py`, `test_diagnoses_api.py` (CRUD, 400 por campo, duplicado, aislamiento y módulos, importación idempotente, archivos inválidos), specs `diagnosis-list`, `diagnosis-dialog`, `diagnoses-api.service`; INV-11/AC-13 → spec del odontograma (precarga, recálculo al cambiar superficies, lista sin precarga, lo escrito no se pisa); AC-14/15 → spec del odontograma (avisos y apertura del diálogo en modo agregar/actualizar) + spec del diálogo (crear, reemplazar → PUT, errores por campo); INV-13/AC-16 → unit de `resolve`/`suggest`/`compute_sync` y `test_dx_suggestion_prefers_the_diagnosis_service`.
**Verificación propia (no es el Quality Gate).** Backend `dentistry` + `accounts` + `service_catalog`: 309 OK; `makemigrations --check` limpio; ruff limpio en lo nuevo. Frontend: `ng test` completo 2037 OK (tras ajustar 4 pruebas del menú que fijan los ítems de Odontología), `ng lint` y `ng build` limpios, `i18n:check` 0 faltantes. Migración 0010 aplicada en la base de desarrollo del worktree. **No verificado visualmente en navegador.**
**Desviaciones respecto al plan v2.** (1) Los errores del campo `file` de la importación muestran el mensaje del servidor (columnas faltantes, tamaño) en lugar de un texto genérico traducido, igual que los motivos de filas omitidas: son más útiles y vienen en español. (2) Las pruebas del menú (`sidebar-menu.spec.ts`, `menu-layout.spec.ts`) se ajustaron al nuevo ítem. (3) Nota nueva en `docs/architecture/ddd.md`.
**Deuda técnica / límites.** Los motivos de filas omitidas y los errores de archivo vienen del servidor en español (no se traducen); el odontograma carga hasta 100 diagnósticos por pieza; si el catálogo de la pieza no se puede cargar (p. ej. sin módulo de servicios) no se ofrecen opciones ni avisos.
**UI.** Pantalla de referencia de lista: `treatment-plan-list` (breadcrumb, card, filtros, tabla, paginación); diálogo según `accounting/components/account-dialog` (NgbActiveModal); avisos con el patrón `ng-template` + `NgbModal` del odontograma; botones `btn-tbl-edit/delete`. Sin componentes nuevos en `shared/`.

### Implementación v3 (servicios y especialidades desde el CSV)
**Backend.** Fachadas nuevas `service_catalog.services.create_service` (pasa por `ServiceCatalog.create`; None si los datos no pasan las reglas o Servicios está apagado) y `personnel.services.ensure_specialties` (activas por nombre, crea las faltantes con `SaveProfile`; vacío si Personal está apagado); `active_services_by_names(..., include_inactive=True)`. Adaptadores `ServiceLookup.create` y `SpecialtyLookup`. Dominio: columnas opcionales «Especialidad odontológica», «precio_servicio» (acepta coma decimal) y «duracion» (`parse_price`, `parse_duration`, `CsvRow` ampliado). Lector: UTF-8 o, si falla, Windows-1252. `import_rows` crea los servicios faltantes (valores de la primera fila de cada uno) y las especialidades, no modifica existentes, no duplica inactivos y devuelve `services_created`/`specialties_created`; todo en la transacción de la importación.
**Frontend.** Resumen con servicios y especialidades creados, ayuda con las columnas opcionales e i18n es/en/pt.
**Cobertura.** INV-15/AC-17 → `OptionalServiceColumnsTests`, `test_dx_import_creates_missing_services_and_specialties_without_touching_existing` (CSV en Windows-1252 con «;», existente intacto, inactivo no duplicado, sin precio no se crea, repetición idempotente), `test_dx_import_creates_services_without_specialty_when_personnel_is_off`, spec del resumen. Lectura del CSV real (2): 548 válidas, 32 «S/E» omitidas, 14 servicios con especialidad, precio y duración.
**Verificación propia (no es el Quality Gate).** Backend dentistry + service_catalog + personnel + accounts: 330 OK; ruff/flake8 limpios en lo cambiado. Frontend: `ng test` 2037 OK, lint, build e `i18n:check` (2927, 0 faltantes) limpios. Sin migraciones. No verificado en navegador.
**Desviaciones.** Ninguna respecto al plan v3.

### Ajustes de UX tras pruebas del usuario (2026-12-03)
- Importación CSV: al terminar se vacía el campo de archivo y el resumen indica cómo importar otro (UI-07).
- Odontograma: con varios diagnósticos registrados, se muestran como botones para elegir con un clic (UI-08, AC-13; INV-11 sin cambios: no se precarga ninguno).
- Origen de la sugerencia: `suggest` devuelve `basis` (`diagnosis`/`condition`) y el panel de sugerencias lo muestra (INV-13 sin cambios; campo aditivo en la respuesta de sugerencias). No se persiste en el ítem: el detalle del plan sigue mostrando «Del hallazgo».
- Detalle del plan (crítica de diseño): alertas tenues, metadatos con etiquetas y fecha dd/MM/yyyy, versión «· vN», evaluación de referencia enlazada al odontograma, acciones por ítem como botones de icono `btn-tbl-*` con `aria-label`, y texto secundario `text-body-secondary`.

### Implementación v4 (diagnóstico como única fuente)
- Backend: `resolve`/`suggest`/`compute_sync` sin reglas ni alternativas; motivo `no_diagnosis_service` (desaparecen `no_default` y `service_inactive`); `TreatmentPlanService` sin `defaults`; se quitan `application/service_defaults.py`, `infrastructure/service_default_repository.py`, `api/service_default_views.py` y la ruta `service-defaults/`. Los modelos `ServiceDefault*` quedan sin uso y sin migración (ADR `diagnostico-unica-fuente`). Las pruebas de sugerencias, sincronización, ajuste, proforma y permisos (AC-02..09, AC-16) se reescribieron sobre el catálogo de diagnósticos; el campo `basis` agregado tras v3 se retira.
- Frontend: se quitan la pantalla «Servicios por condición» (componente, servicio API, modelo, ruta y botón en la lista de planes), el grupo «Alternativas» del formulario y 18 claves i18n; `ServiceRef` pasa a `models/diagnosis.ts`; nuevo motivo «El diagnóstico no tiene servicio en el catálogo».
- REV-2026-12-03-11 (espacios en la cabecera del detalle, con `&ngsp;` y spec más estricto), -12 (alertas tenues en el formulario del plan) y -13 (PLAN v4 recoge los cambios posteriores a v3) resueltos.
- Verificado por mí: backend dentistry + accounts 293 OK, `makemigrations --check` sin cambios, ruff/flake8 limpios en lo tocado; frontend 2028 OK, lint, build e `i18n:check` (2915, 0 faltantes); en el navegador, la lista de planes sin el botón y la cabecera del detalle con espacios.

**Quality Gate (subagente aislado, 2026-12-01): PASS, sin Critical/High.** Backend dentistry+accounts+sales 760 OK (PostgreSQL), `makemigrations --check` limpio, frontend 2021 OK, `ng lint`, `ng build`, `i18n:check` (2882 claves) limpios, bandit sin hallazgos. No ejecutado: cobertura con herramienta, mypy, suite completa de `backend/`; revisión visual no verificada. `npm audit` reporta 9 vulnerabilidades de dependencias de la plantilla (el diff no toca `package.json`).
Hallazgos Low abiertos: [REV-01](../reviews/REV-2026-12-01-precargar-servicios-desde-hallazgos-01.md) (revisión visual no realizada), [REV-02](../reviews/REV-2026-12-01-precargar-servicios-desde-hallazgos-02.md) (E501 heredados en `test_guards.py`).

**Quality Gate v2 (subagente aislado, 2026-12-03): FAIL.** Solo por [REV-2026-12-03-01](../reviews/REV-2026-12-03-precargar-servicios-desde-hallazgos-01.md) (High): 2 tests de `sales` con fecha fija `2026-12-01` fallan en la suite completa (2731 tests); el diff no toca `sales`. Todo lo del task pasa: dentistry/accounts/service_catalog dentro de la suite, `makemigrations --check` limpio, frontend 2037 OK (cobertura 87.6% sentencias), `npm run lint`, `build`, `i18n:check` (2925, 0 faltantes), bandit sin hallazgos, límites DDD OK, CSV real 580 filas → 548 válidas / 32 «S/E» omitidas. No realizado: mypy (sin configuración), cobertura backend con herramienta, revisión visual (REV-01 sigue abierto; sin credenciales de prueba).
Hallazgos Low: [REV-2026-12-03-02](../reviews/REV-2026-12-03-precargar-servicios-desde-hallazgos-02.md) (cobertura de estados de la lista), [REV-2026-12-03-03](../reviews/REV-2026-12-03-precargar-servicios-desde-hallazgos-03.md) (vacío sin botones), [REV-2026-12-03-04](../reviews/REV-2026-12-03-precargar-servicios-desde-hallazgos-04.md) (lecturas de servicios una a una).
**Pendiente:** decisión del usuario sobre REV-2026-12-03-01 (arreglar aparte o autorizar el merge con esas fallas).

**Quality Gate v2, re-ejecución (subagente aislado, 2026-12-03, tras mergear `origin/main` con #153): PASS, sin Critical/High.** Backend suite completa 2731 OK (PostgreSQL), `makemigrations --check` limpio, frontend 2037 OK (87.56% sentencias), `npm run lint`, `build`, `i18n:check` (2925, 0 faltantes) limpios, bandit sin hallazgos, `npm audit --omit=dev` 0 vulnerabilidades, límites DDD OK. Revisión visual hecha en navegador (1440 y 375 px, claro y oscuro). No realizado: mypy (sin configuración), cobertura backend con herramienta. Resueltos: [REV-2026-12-03-01](../reviews/REV-2026-12-03-precargar-servicios-desde-hallazgos-01.md) y REV-2026-12-01-01. Nuevos: [REV-2026-12-03-05](../reviews/REV-2026-12-03-precargar-servicios-desde-hallazgos-05.md) (Medium, lista no se apila en móvil e íconos invisibles en oscuro), [REV-2026-12-03-06](../reviews/REV-2026-12-03-precargar-servicios-desde-hallazgos-06.md) (Low, insignias). Siguen abiertos Low: REV-2026-12-01-02, [REV-2026-12-03-02](../reviews/REV-2026-12-03-precargar-servicios-desde-hallazgos-02.md), [REV-2026-12-03-03](../reviews/REV-2026-12-03-precargar-servicios-desde-hallazgos-03.md), [REV-2026-12-03-04](../reviews/REV-2026-12-03-precargar-servicios-desde-hallazgos-04.md).

Correcciones posteriores (2026-12-03, pedidas por el usuario): REV-2026-12-03-05 y -06 resueltos (estilos de tabla apilada y acciones, insignias sutiles); specs de odontología 199 OK, lint limpio; no re-verificado en navegador.

**Quality Gate v3 (subagente aislado, 2026-12-03): PASS, sin Critical/High.** Backend suite completa 2735 OK (PostgreSQL), `makemigrations --check` limpio, frontend 2037 OK (87.56% sentencias), lint, build, `i18n:check` (2927, 0 faltantes), bandit y `npm audit --omit=dev` limpios, límites DDD OK. Revisión visual en navegador (1440/390 px, claro/oscuro); REV-2026-12-03-05 y -06 confirmados resueltos. AC-17 probado también a mano (crear, reimportar sin modificar, bytes inválidos → 400). No realizado: mypy (sin configuración), cobertura backend con herramienta. Nuevos: [REV-2026-12-03-07](../reviews/REV-2026-12-03-precargar-servicios-desde-hallazgos-07.md) (Medium, especialidad > 150 → 500), [REV-2026-12-03-08](../reviews/REV-2026-12-03-precargar-servicios-desde-hallazgos-08.md) (Medium, contraste de alertas del resumen), [REV-2026-12-03-09](../reviews/REV-2026-12-03-precargar-servicios-desde-hallazgos-09.md) (Low, Out of scope del plan), [REV-2026-12-03-10](../reviews/REV-2026-12-03-precargar-servicios-desde-hallazgos-10.md) (Low, especialidades ocultas / TASK cita v2). Siguen abiertos Low: REV-2026-12-01-02, REV-2026-12-03-02, -03, -04.

Correcciones tras el Quality Gate v3 (2026-12-03, pedidas por el usuario): REV-2026-12-03-07..10 resueltos (especialidad cortada a 150 caracteres por decisión del usuario, alertas tenues, especialidades creadas visibles siempre, plan y TASK al día). Backend dentistry + personnel + service_catalog + accounts 332 OK; frontend dentistry 200 OK; lint y build limpios. No re-verificado en navegador.

**Quality Gate sobre ajustes posteriores a v3 (subagente aislado, 2026-12-03): PASS, sin Critical/High.** Backend 2737 OK en serie (en paralelo falla un test de `shared` ajeno al PR), `makemigrations --check` limpio, frontend 2039 OK (87.56 % sentencias), lint, build, `i18n:check`, bandit y `npm audit` limpios, límites DDD OK, revisión visual 1440/390 px claro/oscuro. Nuevos Low: [REV-2026-12-03-11](../reviews/REV-2026-12-03-precargar-servicios-desde-hallazgos-11.md), [-12](../reviews/REV-2026-12-03-precargar-servicios-desde-hallazgos-12.md), [-13](../reviews/REV-2026-12-03-precargar-servicios-desde-hallazgos-13.md) — resueltos en v4. Siguen abiertos Low: REV-2026-12-01-02, REV-2026-12-03-02, -03, -04.

## Publicación
PR #151 listo para aprobación humana (2026-12-03). Cambio sensible: base de datos (migraciones aditivas `dentistry/0009` y `0010`) con ADR. Nunca se mergea desde el flujo.
Estado: PUBLISH. Cambio sensible: migración `dentistry/0009` (aditiva) y cambio de regla de dominio (confirmar un plan exige evaluación de referencia; los planes ya confirmados no se alteran), respaldado por `ADR-precargar-servicios-desde-hallazgos-servicio-por-condicion-y-sugerencias`. Solo un humano aprueba el merge.
