# TASK-adjuntar-radiografias-documentos-clinicos: Adjuntar radiografías y documentos clínicos al expediente

**Etapa actual:** REVIEW
**Veredicto de complejidad:** NEEDS_ARCHITECTURE
**Diseño requerido:** SI
**Rama:** task/TASK-adjuntar-radiografias-documentos-clinicos
**Pull Request:** https://github.com/rolion/dore-mini-erp/pull/157
**Fuente:** https://trello.com/c/1IzyLbOK/12-pb-odo-005-adjuntar-radiograf%C3%ADas-y-documentos-cl%C3%ADnicos

## Historial de transiciones
| Fecha (UTC) | Transición | Motivo | Origen |
|---|---|---|---|
| 2026-12-04 | (nuevo) → INVESTIGATION | Task creado desde la tarjeta PB-ODO-005 | delivery-start |
| 2026-12-04 | INVESTIGATION → DESIGN | Diseño requerido: pantallas nuevas (documentos del paciente, carga, detalle) | delivery-start |
| 2026-12-04 | DESIGN → ARCHITECTURE | NEEDS_ARCHITECTURE: primer almacenamiento de archivos del sistema (infraestructura, volumen, descarga autorizada) | delivery-start |
| 2026-12-04 | ARCHITECTURE → PLANNING | ADR y DDR escritos | delivery-start |
| 2026-12-04 | PLANNING → ENGINEERING | Plan v1 COMPLETO, READY; PR abierto | delivery-start |
| 2026-12-04 | ENGINEERING → REVIEW | Implementación completa (backend, despliegue, frontend, pruebas) | delivery-build |
| 2026-12-04 | REVIEW → PLANNING | Quality Gate 1 FAIL: REV-01 (SPECIFICATION, UI-07) y REV-02…05 (IMPLEMENTATION); revisión visual pendiente | delivery-publish |
| 2026-12-04 | PLANNING → ENGINEERING | Plan v2: UI-07 aprobado por el usuario (REV-01); DDR, ADR y design-system alineados (REV-03) | delivery-start |
| 2026-12-04 | ENGINEERING → REVIEW | REV-02, REV-04 y REV-05 corregidos con pruebas | delivery-build |
| 2026-12-04 | REVIEW → ENGINEERING | Quality Gate 2 FAIL: REV-06 (Medium), REV-07/08 (Low); revisión visual no verificada de forma independiente | delivery-publish |
| 2026-12-04 | ENGINEERING → REVIEW | REV-06, REV-07 y REV-08 corregidos | delivery-build |

## Investigación

### Requerimiento
Origen: tarjeta de Trello PB-ODO-005 «Adjuntar radiografías y documentos clínicos» (lista «In Progress», tablero «PocketBiz — Odontología y Servicios», orden 12 de 16, prioridad P2, dependencia obligatoria PB-ODO-001). Resumen fiel (insumo, no Specification aprobada):

- **Historia:** como odontólogo autorizado, adjuntar radiografías y documentos al expediente para consultarlos en el contexto correcto.
- **Menú y vistas:** Odontología → Paciente → Documentos; acceso contextual desde evaluación, plan o sesión. Listado/galería, carga y detalle; filtros por tipo, fecha y vínculo clínico.
- **Campos:** paciente obligatorio; archivo, nombre/título, tipo documental, fecha del estudio, descripción opcional, vínculo clínico opcional; autor, fecha de carga, tamaño y formato. Versiones/reemplazos referencian el archivo anterior.
- **Acciones y validaciones:** subir, visualizar y descargar con permiso clínico. Validar formato/tamaño en servidor según límites configurados y visibles; rechazar contenido no permitido sin crear adjunto huérfano. Verificar que la referencia clínica sea del mismo paciente/empresa. Almacenamiento privado y autorización en cada descarga; sin URL pública permanente. Reemplazar conserva historia. No prometer DICOM ni borrado irreversible.
- **Interfaz:** antes de cargar indicar formatos/límite y progreso; los errores conservan metadatos y permiten reintentar. Si el formato no admite vista previa, ofrecer descarga autorizada con mensaje. Mostrar quién cargó y a qué atención pertenece.
- **Aceptación funcional:** adjuntar y recuperar el documento del paciente correcto; un usuario de recepción u otra empresa no puede descargarlo ni con el enlace conocido. Un archivo excesivo/no permitido no queda disponible; el reemplazo preserva trazabilidad.
- **Límites:** un consultorio por empresa; sin Sucursales. Reglas transversales: módulos habilitados, empresa de sesión, permisos en interfaz y API; estados carga/vacío/error/éxito; impedir doble envío; teclado; el backend es la autoridad.

**Aclaraciones del usuario (2026-12-04, decisiones de negocio que la tarjeta dejaba abiertas):**
1. Formatos admitidos: **JPG, PNG y PDF** (todos con vista previa en navegador).
2. Tamaño máximo por archivo: **10 MB**.
3. Retención: **solo reemplazar**; nunca se borra ni se anula; el reemplazo crea una versión nueva y la anterior queda consultable y descargable en el historial.
4. Almacén en producción: **volumen Docker privado** (fuera de nginx; descarga solo vía API con permiso), sin dependencias nuevas.

### Hechos encontrados
- `backend/config/settings/base.py:1-110` — no hay `MEDIA_ROOT`, `MEDIA_URL`, `STORAGES` ni `FileField` en ningún módulo: el sistema no guarda archivos de usuario hoy.
- `backend/modules/data_import/api/views.py:98-103` — único precedente de subida: `request.FILES.get('file')` y `upload.read(LIMITE + 1)` para rechazar el exceso; el contenido se procesa y no se guarda como archivo.
- `compose.yaml:20-21` — el backend solo monta el volumen `django-static`; `compose.yaml:62` lo sirve nginx del frontend en `/static/`. No hay volumen de archivos privados.
- `frontend/panel_admin/nginx.conf:18-27` — `/api` se reenvía al backend; no fija `client_max_body_size` (por defecto 1 MB en nginx). El proxy externo `nginx-proxy` (red `proxy`, `compose.yaml:55-58`) está fuera del repositorio y también aplica su propio límite.
- `scripts/deploy/remote-deploy.sh:58-70` — el deploy hace `pg_dump` de la base (rotación `KEEP_BACKUPS`); no respalda volúmenes.
- `backend/Dockerfile:10-13` — el contenedor corre como usuario `app` (uid 10001); solo `/app/staticfiles` es escribible.
- `backend/requirements/*.txt` — no incluyen Pillow ni python-magic.
- `backend/config/permissions.py:41-44` — `CompanyClinicalPermission` = permiso de empresa + módulos + `has_clinical_access`.
- `backend/modules/accounts/api/permissions.py:6-8` — `has_clinical_access`: hoy solo el rol `admin`. `backend/modules/accounts/models.py:46-47` — `UserRole` solo tiene `ADMIN`: no existe un rol «recepción».
- `backend/modules/dentistry/api/proforma_views.py:26` — `REQUIRED_MODULES = ('dentistry', 'customers', 'services')`, reutilizado por las vistas clínicas (`diagnosis_views.py:17`).
- `backend/modules/dentistry/api/urls.py:23-75` — rutas `patients/<customer_id>/…`, `evaluations/<id>/`, `encounters/<id>/`, `treatment-plans/<id>/` (las tres referencias clínicas posibles).
- `backend/modules/dentistry/infrastructure/evaluation_models.py:8-21`, `encounter_models.py:6-10`, `treatment_plan_models.py:8-14` — evaluación, atención y plan guardan `company_id` y `customer_id` (paciente = cliente, sin FK entre módulos): permiten verificar «mismo paciente y empresa».
- `backend/modules/dentistry/migrations/0011_remove_service_defaults.py` — última migración del módulo.
- `frontend/panel_admin/src/app/features/dentistry/dentistry.routes.ts:30-49` — rutas clínicas con `clinicalGuard`; `patients/:id` es el detalle del paciente.
- `frontend/panel_admin/src/app/features/dentistry/pages/patient-detail.component.html:188-198` — el detalle apila secciones por componente (`app-patient-encounters`, `app-patient-treatment-plans`, `app-patient-proformas`).
- `frontend/panel_admin/src/app/shared/services/document-report-api.service.ts:45-54` — patrón de descarga con `responseType: 'blob'` y lectura del error como Blob.
- `docs/design/design-system.md:186-196` — plantillas «Detalle con edición por sección» y «Detalle de atención clínica» (referencias `patient-detail`, `encounter-detail`); `:168` «Lista de solo lectura con filtros».

### Hipótesis / supuestos no confirmados
- «Usuario de recepción» de la tarjeta = cualquier usuario sin acceso clínico. Como hoy solo existe el rol `admin`, la barrera es `has_clinical_access`; se prueba con un usuario no admin de la misma empresa y con un admin de otra empresa.
- El `nginx-proxy` de producción necesita un `client_max_body_size` ≥ 11 MB para el host (archivo `vhost.d` en el servidor, fuera del repo). Paso operativo documentado, no verificable desde el repo.

### Módulos y dependencias relacionadas
- `dentistry` (bounded context Odontología): dueño del documento clínico; referencias opcionales a sus propios agregados (evaluación, plan, atención).
- `customers`: el paciente es un cliente (`customer_id`); se valida su existencia con la misma vía que ya usan las vistas de pacientes.
- `accounts` vía `config/permissions.py` (sin import directo desde el módulo).
- Infraestructura: settings, `compose.yaml`, `Dockerfile`, `nginx.conf`, documentación de despliegue.

### Implementaciones similares existentes
- Subida acotada: `data_import/api/views.py:98-103`.
- Descarga de Blob en Angular: `shared/services/document-report-api.service.ts:45-54`.
- Versionado con referencia al anterior: evaluaciones (`evaluation_models.py:18`, `amends`) y planes (`treatment_plan_models.py:32`, número + versión).

### Comportamiento actual
No hay forma de adjuntar archivos a un paciente; la sección Documentos no existe.

### Restricciones
- Aislamiento por `company_id`; empresa desde el usuario autenticado.
- El dominio no importa Django; sin FK entre módulos.
- Avisar antes de instalar dependencias (no se necesitan: firma de bytes JPG/PNG/PDF se valida sin librerías).
- Nunca editar migraciones aplicadas (nueva `0012`).
- Sin texto visible hardcodeado (i18n es/en/pt).

### Riesgos identificados
- Límite de cuerpo en nginx (frontend y proxy externo) rechaza la subida con 413 antes de llegar a Django.
- Archivo escrito en disco y fallo al guardar el registro → archivo huérfano invisible (se compensa borrándolo).
- Contenido malicioso servido en línea (p. ej. PDF con scripts, HTML disfrazado): se mitiga validando firma, sirviendo con `Content-Type` fijo, `nosniff` y `Content-Security-Policy: sandbox`.
- Backups: el `pg_dump` del deploy no cubre los archivos; el volumen debe incluirse en el respaldo del servidor.

### Veredicto de complejidad
**NEEDS_ARCHITECTURE** — Es el primer almacenamiento de archivos del sistema: infraestructura nueva (volumen, permisos del contenedor, límites de nginx), un modelo de autorización de descarga sin URL pública y una migración; además, contrato API multipart nuevo.

### Diseño requerido
**SI** — Pantallas nuevas (documentos del paciente con galería y filtros, diálogo de carga con progreso, detalle con vista previa e historial de versiones) y accesos contextuales desde atención, plan y evaluación.

## Diseño
DDR: `docs/design/DDR-adjuntar-radiografias-documentos-clinicos-pantallas-documentos.md`. Página «Documentos del paciente» (lista con filtros en tarjetas tipo galería), diálogo de carga/reemplazo con formatos y límite visibles, barra de progreso y reintento sin perder metadatos; página de detalle con vista previa autorizada (imagen o PDF), metadatos (autor, fecha de carga, vínculo) e historial de versiones; enlaces contextuales desde detalle del paciente, atención, plan y odontograma.

## Arquitectura
ADR: `docs/adr/ADR-adjuntar-radiografias-documentos-clinicos-almacenamiento-privado-y-descarga.md`. Archivos en un `FileSystemStorage` privado (`CLINICAL_FILES_ROOT`, volumen Docker `clinical-files`), nunca servido por nginx; descarga solo por API con `CompanyClinicalPermission`, filtrado por `company_id`; validación de firma de bytes y tamaño antes de escribir; escritura y registro con compensación; versiones solo hacia adelante.

## Plan
`docs/plans/PLAN-2026-12-04-adjuntar-radiografias-documentos-clinicos.md` (v2, COMPLETO, READY; v2 aprueba UI-07, ver Changelog).

## Implementación
**Fecha:** 2026-12-04 · **Etapa:** ENGINEERING → REVIEW (delivery-build)

### Resumen
- **Dominio** (`backend/modules/dentistry/domain/clinical_documents.py`): política (JPG/PNG/PDF por firma de bytes + extensión, 10 MB), metadatos, clasificación (tipo y vínculo) y regla de versión con conflicto — INV-01, INV-02, INV-04, INV-06, EDGE-01/02/03/05.
- **Infraestructura**: modelos `ClinicalDocumentModel` / `ClinicalDocumentVersionModel` y migración `0012_clinical_documents` (solo `CreateModel`); `FileSystemFileStore` sobre `CLINICAL_FILES_ROOT` (sin URL, nunca sobrescribe); `DjangoClinicalDocumentRepository(company_id)` con filtros, verificación de vínculo (mismo paciente y empresa) y etiquetas de vínculo por lote — INV-03, INV-05, INV-07, AC-07.
- **Aplicación** (`application/clinical_documents.py`): validar → guardar archivo → registrar, con borrado compensatorio si el registro falla; paciente archivado bloquea la escritura — AC-03, AC-12, EDGE-04.
- **API** (`api/clinical_document_views.py`, API-01…08): `CompanyClinicalPermission` + módulos de Odontología; lectura de `MAX+1` bytes; descarga con `Content-Type` guardado, `nosniff`, CSP `sandbox`, `Cache-Control: private, no-store` — AC-01…AC-07, EDGE-06/07.
- **Despliegue**: volumen `clinical-files` solo en `backend` (`compose.yaml`), directorio con dueño `app` en el `Dockerfile`, `client_max_body_size 12m` para `/api` en `nginx.conf`, guía de `nginx-proxy` (`vhost.d`) y respaldo del volumen en `docs/deployment/docker.md`; `CLINICAL_FILES_ROOT` en settings, `.env.example` y `.gitignore` (`backend/var/`).
- **Frontend** (`features/dentistry`): modelo y `ClinicalDocumentsApiService` (progreso de subida, Blob autenticado, errores traducidos); `DocumentUploadDialogComponent` (UI-03, AC-08, AC-09); `PatientDocumentsComponent` en `patients/:id/documents` (UI-01, UI-06, AC-07, AC-11, AC-12); `ClinicalDocumentDetailComponent` en `documents/:documentId` (UI-02, UI-07, AC-06, AC-10); `DocumentThumbnailComponent`; `PatientDocumentsSummaryComponent` en el detalle del paciente (UI-04); `ContextDocumentsLinkComponent` en atención, plan y odontograma (UI-05); claves `DENTISTRY.DOCUMENTS.*` en es/en/pt (UI-08).
- **Pruebas**: backend 11 de dominio + 19 de API (suite `modules.dentistry`: 247 OK); frontend specs de servicio, diálogo, galería, detalle y enlace contextual; specs existentes de `patient-detail`, `encounter-detail` y `treatment-plan-detail` usan un stub del servicio de documentos (`testing/clinical-documents.ts`). Verificación propia, no Quality Gate.

### Pantallas de referencia y componentes
Galería: plantilla «Lista de solo lectura con filtros» (`movement-list`/`treatment-plan-list`: breadcrumb, `.card`, fila de filtros, paginación anterior/siguiente). Detalle: plantilla Detalle (`dl` en columna derecha) como `treatment-plan-detail`. Diálogo: `NgbModal` como `diagnosis-dialog`. Resumen: tarjeta como `patient-treatment-plans`. Nuevo patrón documentado en `design-system.md` §5 («Galería de documentos con filtros»).

### Desviaciones respecto al plan (detalle de implementación)
1. **Campos desnormalizados** `current_version` y `current_study_date` en el documento: permiten ordenar/filtrar por fecha del estudio vigente y bloquear el reemplazo (`select_for_update`) sin subconsultas. Se actualizan solo al agregar una versión.
2. **Vista previa de PDF** en `<iframe>` **sin** atributo `sandbox`: Chrome no muestra su visor de PDF dentro de un iframe con `sandbox` (la vista previa quedaba en blanco). El contenido es un Blob del propio origen pedido por la API autenticada; la URL directa del archivo mantiene CSP `sandbox` + `nosniff`.
3. **Éxito** como `alert-success` con `role="status"` en la pantalla (el módulo Odontología no usa toasts) en lugar de toast.
4. **Tipo documental** con badge `bg-info-subtle text-info-emphasis border` (texto) en lugar de `app-status-badge`, cuyo ícono denota estado y no categoría.
5. Íconos Font Awesome (`far fa-file-pdf`, `far fa-image`), que es el set del proyecto; se corrigió la referencia en el DDR y en `design-system.md`.
6. Paciente archivado: 400 con campo `patient` (AC-12), en vez del 409 `invalid_state` que usan planes y proformas; la UI lo traduce a «perfil archivado».
7. **Vínculo a una atención** en el detalle del documento: enlaza a la galería filtrada por esa atención, no a la pantalla de la atención, porque esa ruta es por cita (`appointments/:appointmentId`) y el documento solo guarda el `encounter_id`. Planes y evaluaciones sí enlazan a su pantalla.
8. **«Adjuntar» contextual** (REV-06, Gate 2): en planes solo con estado borrador o confirmado (los que API-07 acepta como vínculo); en atenciones, además, solo con el paciente activo. El detalle del plan no carga el paciente: si está archivado, «Adjuntar» lleva a la galería, que muestra la nota de perfil archivado.

### Deuda técnica / pendientes operativos
- Respaldo del volumen `clinical-files` fuera del deploy (documentado; ADR §rollback).
- `client_max_body_size` del `nginx-proxy` externo debe ajustarse en el servidor antes del primer uso.
- No se verificó en la app levantada (queda para delivery-publish).

### Revisión visual (2026-12-04, autorizada por el usuario)
Empresa odontológica de prueba en la base local del worktree (`localhost:4210` / `127.0.0.1:8010`), un paciente con 2 PNG y un PDF reemplazado (v2). Revisado en móvil (375 px) y escritorio (1440 px), tema claro y oscuro: galería, diálogo de carga, detalle con vista previa PDF (iframe sin sandbox) y de imagen, historial de versiones. Corregido en esta revisión:
- Historial de versiones: tabla apilada en móvil (`inventory-table`, design-system §5) en lugar de scroll horizontal.
- Tema oscuro: `bg-body-tertiary` no se adapta a `body.dark`; la miniatura y el marco de la vista previa usan `dark-tokens` con `:host-context(.dark)`.
- Nota de entorno: el `migrate` del setup del worktree corrió antes de existir `0012`; se aplicó con `migrate dentistry`.

## Review
**Quality Gate 1 (2026-12-04, subagente qa-gate): FAIL**

- Ejecutado: backend `manage.py test` 2766 OK; `makemigrations --check` sin cambios; frontend `ng test` 2075/2075 (cobertura global 87.7 % statements); ruff/flake8 de lo cambiado, `npm run lint`, `npm run i18n:check`, build, bandit y `npm audit` sin hallazgos. mypy no configurado en el repo. E2E no aplica (plan).
- No realizado: **revisión visual en la app** (requiere iniciar sesión en la app local; el gate no ingresa credenciales sin pedido del usuario).
- Hallazgos:
  - REV-2026-12-04-adjuntar-radiografias-documentos-clinicos-01 — Medium, SPECIFICATION: vista previa de PDF sin `sandbox` (UI-07) sin aprobación.
  - REV-…-02 — Low, IMPLEMENTATION: API-07 lista planes/evaluaciones no vigentes.
  - REV-…-03 — Low, IMPLEMENTATION: design-system §5 y DDR desalineados con lo implementado.
  - REV-…-04 — Low, IMPLEMENTATION: falta prueba del acceso contextual en el odontograma.
  - REV-…-05 — Low, IMPLEMENTATION: `settings/test.py` deja un directorio temporal por ejecución.
- Triage: REV-01 vuelve a `delivery-start` (cambio de Specification, requiere aprobación del usuario); REV-02…05 a `delivery-build`.

## Publicación
_Pendiente_
