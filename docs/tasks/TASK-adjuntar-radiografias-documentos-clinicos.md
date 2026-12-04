# TASK-adjuntar-radiografias-documentos-clinicos: Adjuntar radiografías y documentos clínicos al expediente

**Etapa actual:** ENGINEERING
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
`docs/plans/PLAN-2026-12-04-adjuntar-radiografias-documentos-clinicos.md` (v1, COMPLETO, READY).

## Implementación
_Pendiente_

## Review
_Pendiente_

## Publicación
_Pendiente_
