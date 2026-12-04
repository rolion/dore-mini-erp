# PLAN-2026-12-04-adjuntar-radiografias-documentos-clinicos (v2)

**Task:** TASK-adjuntar-radiografias-documentos-clinicos · **Modo:** COMPLETO · **Specification readiness:** READY
**DDRs / ADRs:** DDR-adjuntar-radiografias-documentos-clinicos-pantallas-documentos · ADR-adjuntar-radiografias-documentos-clinicos-almacenamiento-privado-y-descarga

## Objective
Permitir que un usuario con acceso clínico adjunte radiografías y documentos (JPG, PNG, PDF ≤ 10 MB) al expediente del paciente, los consulte con filtros y en el contexto de una atención, plan o evaluación, y los reemplace conservando todas las versiones, con almacenamiento privado y descarga autorizada en cada petición.

## Context
Ver `docs/tasks/TASK-adjuntar-radiografias-documentos-clinicos.md` (Investigación y decisiones del usuario del 2026-12-04: formatos JPG/PNG/PDF, 10 MB, solo reemplazar, volumen Docker privado).

# Specification

## Domain context
Bounded context **Odontología** (`backend/modules/dentistry`). Relacionados: Clientes (paciente = cliente, por `customer_id`), Accounts solo vía `config/permissions.py`. Las referencias clínicas (atención, plan, evaluación) son del mismo módulo.

## Ubiquitous language
| Término | Significado | Fuente |
|---|---|---|
| Documento clínico | Archivo del expediente de un paciente con tipo, vínculo opcional y una o más versiones | Tarjeta PB-ODO-005 |
| Versión | Un archivo concreto con sus metadatos; la de mayor número es la vigente | Tarjeta («versiones/reemplazos referencian el archivo anterior») |
| Reemplazar | Subir una versión nueva de un documento; la anterior queda en el historial | Decisión del usuario |
| Tipo documental | `RADIOGRAPH` (Radiografía), `CLINICAL_PHOTO` (Fotografía clínica), `CONSENT` (Consentimiento), `REPORT` (Informe o estudio), `PRESCRIPTION` (Receta), `OTHER` (Otro) | Decisión de este plan (catálogo fijo) |
| Vínculo clínico | Referencia opcional a una atención (`encounter`), plan (`treatment_plan`) o evaluación (`evaluation`) del mismo paciente | Tarjeta |
| Política de archivos | Formatos admitidos y tamaño máximo | Decisión del usuario |

## Current behavior
No existe almacenamiento de archivos ni sección Documentos (`backend/config/settings/base.py`, sin `MEDIA_ROOT`/`FileField`; `patient-detail.component.html:188-198`).

## Expected behavior
- El usuario clínico abre Odontología → Paciente → Documentos, ve la galería de documentos vigentes del paciente, filtra por tipo, rango de fecha del estudio y vínculo, adjunta uno nuevo, abre su detalle con vista previa, lo descarga y lo reemplaza; el historial muestra todas las versiones.
- Desde una atención, plan o evaluación llega a los documentos ya filtrados por ese vínculo y puede adjuntar con el vínculo precargado.
- Un archivo inválido o excesivo se rechaza sin crear nada; nadie fuera de la empresa o sin acceso clínico puede listar, ver ni descargar.

## Domain rules / invariants
- **INV-01 (nueva):** formatos admitidos: JPG (`image/jpeg`, `.jpg/.jpeg`), PNG (`image/png`, `.png`) y PDF (`application/pdf`, `.pdf`). El formato se determina por la firma de bytes y debe coincidir con la extensión.
- **INV-02 (nueva):** tamaño máximo 10 MB (10 485 760 bytes) por archivo; archivo vacío no se admite.
- **INV-03 (nueva):** un documento pertenece a un único paciente y empresa; no cambia de paciente, tipo ni vínculo después de crearse.
- **INV-04 (nueva):** las versiones solo se agregan: la versión n+1 referencia a la n (`replaces`); ninguna versión se edita ni se borra; no existe borrado de documentos.
- **INV-05 (nueva):** el vínculo clínico, si existe, es una atención, plan o evaluación del mismo paciente y empresa.
- **INV-06 (nueva):** metadatos: título requerido (1–120 caracteres, recortado), tipo del catálogo, fecha del estudio requerida y no posterior a hoy (zona `TIME_ZONE`), descripción opcional ≤ 1000.
- **INV-07 (existente):** todo acceso filtra por `company_id` del usuario autenticado; endpoints clínicos exigen `CompanyClinicalPermission` y los módulos de Odontología.

## Acceptance criteria
- **AC-01** Adjuntar: con acceso clínico, `POST` de un JPG/PNG/PDF válido ≤ 10 MB con título, tipo y fecha crea el documento con versión 1 y registra autor, fecha de carga, tamaño, formato y nombre original; aparece en la galería del paciente.
- **AC-02** Recuperar: el detalle y la descarga devuelven exactamente los bytes subidos (mismo SHA-256) del paciente correcto.
- **AC-03** Rechazo sin huérfano: archivo > 10 MB, vacío, de formato no admitido o con firma que no coincide con la extensión → 400 con mensaje claro; no se crea documento ni versión y no queda archivo accesible.
- **AC-04** Aislamiento: un usuario de otra empresa recibe 404 al pedir metadatos o descarga con el id conocido; un usuario sin acceso clínico de la misma empresa recibe 403; sin autenticación, 401.
- **AC-05** Vínculo: se puede vincular a una atención, plan o evaluación del mismo paciente; uno de otro paciente u otra empresa → 400 `link` sin crear nada.
- **AC-06** Reemplazo: reemplazar crea la versión n+1 que referencia a la anterior; la anterior sigue consultable y descargable en el historial; la galería muestra la vigente.
- **AC-07** Filtros: la lista del paciente filtra por tipo, por rango de fecha del estudio (desde/hasta) y por vínculo (tipo, id concreto o «sin vínculo»), paginada.
- **AC-08** Política visible: antes de cargar, la UI muestra formatos y tamaño máximo obtenidos de `GET …/documents/policy/`; valida en cliente y muestra progreso durante la subida.
- **AC-09** Error recuperable: si la subida falla (400, 413, red), el diálogo conserva archivo y metadatos y ofrece «Reintentar»; no hay doble envío mientras sube.
- **AC-10** Vista previa: imágenes y PDF se previsualizan desde la API autenticada; si la vista previa falla, se muestra el mensaje y la descarga autorizada.
- **AC-11** Contexto: la galería y el detalle muestran quién cargó, cuándo y a qué atención/plan/evaluación pertenece; atención, plan y evaluación ofrecen «Documentos (n)» y «Adjuntar» con el vínculo precargado.
- **AC-12** Paciente archivado: se consulta y descarga, pero no se adjunta ni reemplaza (400 en API; botones deshabilitados en UI).

## Edge cases / Error cases
- **EDGE-01** Extensión en mayúsculas (`.JPG`, `.PDF`) se acepta.
- **EDGE-02** Nombre original con rutas o caracteres de control: se guarda solo el nombre base saneado (≤ 255) y no se usa como clave de almacenamiento.
- **EDGE-03** `Content-Type` enviado por el cliente se ignora; se usa el detectado.
- **EDGE-04** Falla al registrar tras escribir el archivo → se borra el archivo escrito y se responde 500 sin registro.
- **EDGE-05** Reemplazo concurrente de la misma versión: la segunda petición falla con 409 (`select_for_update` del documento + `expected_version` en el cuerpo).
- **EDGE-06** Paciente inexistente o de otra empresa → 404.
- **EDGE-07** Archivo de la versión ausente en disco (incidente operativo) → 404 `file_missing` en la descarga, sin 500.

## Authorization / permissions
Todos los endpoints: `CompanyClinicalPermission` + `required_modules = ('dentistry', 'customers', 'services')` (`REQUIRED_MODULES` de `proforma_views.py:26`). Repositorio `DjangoClinicalDocumentRepository(company_id)`; empresa de `company_id_from(request)`. Sin endpoints de borrado ni edición.

## API contract
Prefijo `/api/dentistry/`. Contrato nuevo (no rompe nada existente).
- **API-01** `GET documents/policy/` → `{formats: [{extension, content_type, preview: true}], max_bytes: 10485760}`.
- **API-02** `GET patients/<customer_id>/documents/?type=&study_from=&study_to=&link_type=encounter|treatment_plan|evaluation|none&link_id=&page=` → página (`count, next, previous, results`) de documentos con su versión vigente: `{id, doc_type, link: {type, id, label} | null, current: VersionDTO, versions_count, created_at}`. Orden: fecha del estudio desc, luego carga desc.
- **API-03** `POST patients/<customer_id>/documents/` multipart: `file`, `title`, `doc_type`, `study_date` (YYYY-MM-DD), `description?`, `link_type?`, `link_id?` → 201 con el documento. 400 por campo (`file`, `title`, `doc_type`, `study_date`, `link`, `patient` si archivado).
- **API-04** `GET documents/<document_id>/` → documento con `versions: [VersionDTO]` (desc).
- **API-05** `POST documents/<document_id>/versions/` multipart: `file`, `title`, `study_date`, `description?`, `expected_version` → 201 con el documento actualizado. 409 si `expected_version` no es la vigente.
- **API-06** `GET documents/<document_id>/versions/<version_id>/file/?disposition=inline|attachment` → bytes con las cabeceras del ADR (§7).
- **API-07** `GET patients/<customer_id>/documents/links/` → opciones de vínculo del paciente: `[{type, id, label, date}]` (atenciones, planes vigentes por número y evaluaciones confirmadas/borrador).
- **API-08** Resumen para contexto: API-02 con `link_type`+`link_id` y `page_size` devuelve `count` (usado para «Documentos (n)»).
- `VersionDTO`: `{id, version, title, study_date, description, original_filename, content_type, size_bytes, uploaded_by_name, uploaded_at, replaces_id}`.

## UI behavior
Derivado del DDR y de `design-system.md` §4-5.
- **UI-01** Ruta `patients/:id/documents` (galería con filtros, `clinicalGuard`), plantilla «Lista de solo lectura con filtros» en tarjetas; query params `type, study_from, study_to, link_type, link_id, upload=1`.
- **UI-02** Ruta `documents/:documentId` (detalle con vista previa, metadatos, historial; acciones «Descargar» y «Reemplazar»).
- **UI-03** Diálogo de carga/reemplazo (`NgbModal`, Reactive Form) con política visible, validación previa, barra de progreso, `alert-danger` + «Reintentar» conservando datos, sin doble envío.
- **UI-04** Sección resumen en `patient-detail` (últimos 4 + «Ver todos» + «Adjuntar documento»).
- **UI-05** Enlaces contextuales «Documentos (n)» y «Adjuntar» en `encounter-detail`, `treatment-plan-detail` y `odontogram` (evaluación).
- **UI-06** Estados cargando/vacío/vacío con filtros/error/éxito; paciente archivado con acciones deshabilitadas y `title`.
- **UI-07** Miniaturas y vista previa por Blob autenticado (Object URL revocado en `ngOnDestroy`); PDF en `<iframe>` **sin** `sandbox` sobre un Blob del propio origen con tipo `application/pdf` (Chrome no muestra su visor de PDF en un iframe con `sandbox`); el aislamiento lo dan la validación de firma `%PDF-` en el servidor, el visor de PDF del navegador y, en la URL directa de la API, CSP `sandbox` + `nosniff`.
- **UI-08** Textos en `assets/i18n/{es,en,pt}.json` (claves `DENTISTRY.DOCUMENTS.*`); tipos documentales traducidos.

## Non-functional requirements
- Sin dependencias nuevas.
- Descarga con `Cache-Control: private, no-store`, `nosniff` y CSP `sandbox`.
- Subidas de hasta 10 MB atraviesan nginx (`client_max_body_size 12m`).
- Archivos fuera de cualquier ruta servida por HTTP; clave sin datos del usuario.

## Out of scope
- DICOM, visor de radiografías (zoom, mediciones), miniaturas generadas en servidor.
- Borrado o anulación de documentos; edición de metadatos sin reemplazar el archivo; cambio de vínculo.
- Política configurable por empresa; cuotas de almacenamiento.
- Backup automático del volumen en el deploy (se documenta el respaldo a nivel servidor).
- Roles nuevos (recepción): la barrera es `has_clinical_access` existente.

## Open questions
Ninguna bloqueante.

# Test Specification

## Unit tests (backend, `tests/test_clinical_documents_domain.py`)
- Detección de formato por firma y concordancia con la extensión (JPG/PNG/PDF válidos; firma falsa; extensión no admitida; mayúsculas) — INV-01, EDGE-01.
- Límite de tamaño y vacío — INV-02.
- Validación de metadatos (título, tipo, fecha futura, descripción) — INV-06.
- Regla de versión: siguiente número y `replaces`; `expected_version` desfasado — INV-04, EDGE-05.
- Saneado del nombre original — EDGE-02.

## Integration tests (backend, `tests/test_clinical_documents_api.py`, `APITestCase` con `CLINICAL_FILES_ROOT` temporal vía `override_settings`)
- AC-01/AC-02: subir y descargar; SHA-256 igual; cabeceras de seguridad.
- AC-03: excesivo, vacío, formato no admitido, firma que no coincide → 400, sin filas y sin archivos en el directorio.
- AC-04: otra empresa → 404 en detalle y descarga; usuario no admin de la misma empresa → 403; anónimo → 401; módulo deshabilitado → 403 `module_disabled`.
- AC-05: vínculo válido a atención, plan y evaluación; vínculo de otro paciente → 400 `link`.
- AC-06: reemplazo crea v2 con `replaces`; v1 descargable; 409 por `expected_version`.
- AC-07: filtros por tipo, rango de fechas, vínculo concreto y `none`; paginación.
- AC-12: paciente archivado → 400 al subir y al reemplazar; lectura permitida.
- EDGE-04: el repositorio falla tras `store.save` (mock) → el archivo se borra.
- EDGE-07: archivo ausente → 404 `file_missing`.
- API-01 y API-07.

## Frontend tests (Karma, `provideTestTranslations()`)
- `clinical-documents-api.service.spec.ts`: URLs, params de filtros, multipart, `reportProgress`, Blob de descarga y lectura de error Blob.
- `document-upload-dialog.component.spec.ts`: muestra política; validación previa (formato, tamaño); deshabilita durante la subida; ante error conserva valores y ofrece «Reintentar» (AC-08, AC-09).
- `patient-documents.component.spec.ts`: filtros → query params y petición; estados vacío/vacío con filtros/error; vínculo de contexto; paciente archivado (AC-07, AC-11, AC-12).
- `clinical-document-detail.component.spec.ts`: metadatos, historial, vista previa y fallback a descarga (AC-06, AC-10).
- Ajustes en specs de `patient-detail`, `encounter-detail`, `treatment-plan-detail`, `odontogram` para los enlaces contextuales (AC-11).
- Prueba existente de paridad de claves i18n.

## E2E
**NO** — no hay infraestructura E2E en el repo (instalar Playwright sería dependencia nueva); el flujo crítico (subir/descargar/aislamiento) queda cubierto por pruebas de integración de API y de componentes, más la verificación manual en la app durante `delivery-publish`.

## Regression tests
Suites existentes de `dentistry` y del frontend `features/dentistry`; `npm run i18n:check`; `npm run build`.

## Acceptance criteria mapping
| AC | Verification |
|---|---|
| AC-01 | API integración (subir) + spec de diálogo |
| AC-02 | API integración (SHA-256 de la descarga) |
| AC-03 | Unit dominio + API integración (sin filas ni archivos) |
| AC-04 | API integración (otra empresa 404, no clínico 403, anónimo 401) |
| AC-05 | API integración (vínculos válidos e inválidos) |
| AC-06 | Unit regla de versión + API integración + spec de detalle |
| AC-07 | API integración (filtros) + spec de galería |
| AC-08 | API-01 integración + spec de diálogo |
| AC-09 | Spec de diálogo (error conserva datos, sin doble envío) |
| AC-10 | Spec de detalle (fallback) + API cabeceras inline |
| AC-11 | Specs de galería/detalle y de las pantallas contextuales |
| AC-12 | API integración + spec de galería |

# Implementation Plan

## Architecture considerations
Según ADR: dominio puro en `domain/clinical_documents.py`; casos de uso en `application/clinical_documents.py` con puertos `ClinicalDocumentRepository` y `FileStore`; infraestructura Django (`clinical_document_models.py`, `clinical_document_repository.py`, `file_store.py`); API en `api/clinical_document_views.py`. El módulo no importa infraestructura de otros módulos; la existencia/estado del paciente se consulta como ya lo hacen las vistas de proformas/planes (reutilizar la misma vía).

## Proposed solution
Agregado `ClinicalDocument` con versiones agregables, almacenamiento en `FileSystemStorage` privado detrás del puerto `FileStore`, validación de firma y tamaño antes de escribir, compensación ante fallo, descarga autorizada por API y UI Angular de galería + diálogo + detalle.

## Files/components affected
- **Backend:** `config/settings/base.py` (`CLINICAL_FILES_ROOT`), `config/settings/test.py` (directorio temporal), `.env.example` (variable opcional), `modules/dentistry/domain/clinical_documents.py`, `application/clinical_documents.py`, `infrastructure/clinical_document_models.py`, `infrastructure/clinical_document_repository.py`, `infrastructure/file_store.py`, `models.py` (import de modelos), `api/clinical_document_views.py`, `api/urls.py`, `migrations/0012_clinical_documents.py`, tests nuevos. `.gitignore`: `backend/var/`.
- **Infraestructura:** `backend/Dockerfile` (crear `/app/var/clinical-files` con dueño `app`), `compose.yaml` (volumen `clinical-files` en `backend` + `CLINICAL_FILES_ROOT`), `frontend/panel_admin/nginx.conf` (`client_max_body_size 12m`), `docs/deployment/docker.md` (nginx-proxy `vhost.d` y respaldo del volumen).
- **Frontend:** `features/dentistry/models/clinical-document.ts`, `services/clinical-documents-api.service.ts`, `components/document-upload-dialog.component.*`, `components/patient-documents-summary.component.ts`, `pages/patient-documents.component.*`, `pages/clinical-document-detail.component.*`, `dentistry.routes.ts`, `pages/patient-detail.component.html`, `pages/encounter-detail.component.*`, `pages/treatment-plan-detail.component.*`, `pages/odontogram.component.*`, `assets/i18n/{es,en,pt}.json`, specs.
- **Docs:** `docs/design/design-system.md` (§5 «Galería de documentos con filtros», incluido en este PR).

## Implementation steps
1. Dominio: política (INV-01, INV-02), detección de firma, metadatos (INV-06), regla de versión (INV-04), saneado de nombre; tests unitarios.
2. Infraestructura: modelos + migración `0012` (makemigrations), `FileStore` sobre `FileSystemStorage`, repositorio con filtros (AC-07), verificación de vínculo (INV-05), `select_for_update` (EDGE-05); settings `CLINICAL_FILES_ROOT`.
3. Aplicación: casos de uso `upload`, `replace`, `list`, `get`, `open_file`, `link_options`, `policy` con orden validar → guardar → registrar → compensar (AC-03, EDGE-04), paciente archivado (AC-12).
4. API: serializers de forma, vistas y URLs (API-01..08), cabeceras de descarga (ADR §7), lectura `MAX+1`; tests de integración AC-01..AC-07, AC-12, EDGE-04/06/07.
5. Infraestructura de despliegue: Dockerfile, compose, nginx, `docs/deployment/docker.md`, `.gitignore`.
6. Frontend: modelo y servicio con `reportProgress` y Blob; diálogo de carga/reemplazo (UI-03); galería (UI-01, UI-06, UI-07); detalle (UI-02); rutas.
7. Frontend contextual: resumen en detalle del paciente (UI-04) y enlaces en atención, plan y odontograma (UI-05).
8. i18n es/en/pt (UI-08), `design-system.md` §5, specs y verificación (`npm test`, `npm run lint`, `npm run i18n:check`, `npm run build`, `python manage.py test modules.dentistry`, `ruff`/`flake8` de lo cambiado).

## Database / migrations
Nueva `backend/modules/dentistry/migrations/0012_clinical_documents.py` (solo `CreateModel` + índices/constraints: `unique(document, version)`); reversible; sin datos que migrar.

## Risks
- `nginx-proxy` externo con límite de 1 MB hasta aplicar el `vhost.d` (operativo; documentado).
- Backup del volumen fuera del deploy (documentado como limitación).
- Permisos del volumen: un volumen nombrado existente con otro dueño impediría escribir; el `Dockerfile` crea el directorio con dueño `app` antes de montar (Docker copia el dueño al crear el volumen nuevo).

## New dependencies
Ninguna.

## Changelog
- **v2** (2026-12-04): [Specification] UI-07 cambia de `<iframe sandbox>` a `<iframe>` sin `sandbox` para la vista previa de PDF, tras aprobación explícita del usuario (REV-2026-12-04-adjuntar-radiografias-documentos-clinicos-01). DDR (pantalla 4) y ADR (§7) actualizados. Solicitado por delivery-publish.
- **v2** (2026-12-04): [Implementation Plan] API-07: planes solo vigentes (no `superseded`/`cancelled`) y evaluaciones en borrador o confirmadas, también al validar el vínculo (REV-02). Se agrega la prueba del acceso contextual del odontograma (REV-04). Solicitado por delivery-publish.
