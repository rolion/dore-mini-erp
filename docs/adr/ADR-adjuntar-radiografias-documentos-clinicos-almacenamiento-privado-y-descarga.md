# ADR-adjuntar-radiografias-documentos-clinicos-almacenamiento-privado-y-descarga: Almacenamiento privado de documentos clínicos y descarga autorizada

**Estado:** Propuesto
**Task relacionado:** TASK-adjuntar-radiografias-documentos-clinicos
**Fecha:** 2026-12-04

## Contexto
PB-ODO-005 introduce el primer archivo de usuario del sistema: radiografías y documentos clínicos (JPG, PNG, PDF; máx. 10 MB; decisión del usuario 2026-12-04). Requisitos: almacenamiento privado, autorización en cada descarga, sin URL pública permanente, aislamiento por empresa, sin adjunto huérfano ante un rechazo, reemplazo que conserva la historia y nunca borrado. Hoy no hay `MEDIA_ROOT` ni `FileField` (`backend/config/settings/base.py`), el backend solo monta `django-static` (`compose.yaml:20-21`), el contenedor corre como uid 10001 con solo `/app/staticfiles` escribible (`backend/Dockerfile:10-13`) y el deploy respalda solo la base (`scripts/deploy/remote-deploy.sh:58-70`). El usuario eligió un volumen Docker privado (sin S3 ni dependencias nuevas).

## Decisión
1. **Dónde vive:** módulo `dentistry` (bounded context Odontología), agregado nuevo `ClinicalDocument` con sus versiones. Dominio puro (`domain/clinical_documents.py`): política (formatos, tamaño), validación de metadatos, regla de versión; sin Django.
2. **Modelo de datos** (migración `0012_clinical_documents`):
   - `ClinicalDocumentModel`: `id` UUID, `company_id`, `customer_id` (paciente), `doc_type`, `link_type` (`encounter|treatment_plan|evaluation|null`), `link_id` UUID nulo, `created_at`. Índice `(company_id, customer_id, created_at)`.
   - `ClinicalDocumentVersionModel`: `id` UUID, `document` FK (PROTECT), `company_id`, `version` (1, 2, …; único por documento), `replaces` FK a la versión anterior (nula en v1), `title`, `study_date`, `description`, `original_filename`, `content_type` (`image/jpeg|image/png|application/pdf`), `size_bytes`, `sha256`, `storage_key`, `uploaded_by_id`, `uploaded_by_name` (instantánea, como en otros registros del módulo), `uploaded_at`.
   - La versión vigente es la de mayor `version`. Las versiones nunca se editan ni se borran (no hay endpoint de borrado ni de edición).
3. **Almacenamiento:** `FileSystemStorage(location=settings.CLINICAL_FILES_ROOT)` envuelto en un adaptador `infrastructure/file_store.py` (puerto `FileStore`: `save(key, bytes)`, `open(key)`, `delete(key)`). `CLINICAL_FILES_ROOT` sale de env (por defecto `BASE_DIR / 'var' / 'clinical-files'` en local; `test` usa un directorio temporal). La clave es `<company_id>/<document_id>/<version_id>` sin extensión ni nombre original: no adivinable ni ejecutable. **No se define `MEDIA_URL`** ni ruta estática: el directorio no es accesible por HTTP.
   - Producción: volumen Docker nombrado `clinical-files` montado en `/app/var/clinical-files` solo en el servicio `backend` (no en `frontend` ni `import-worker`); `Dockerfile` crea el directorio con dueño `app`; `CLINICAL_FILES_ROOT=/app/var/clinical-files` en `compose.yaml`.
4. **Validación antes de escribir:** el endpoint lee como máximo `MAX + 1` bytes (patrón de `data_import/api/views.py:101`); rechaza con 400 si excede, si está vacío o si la **firma de bytes** no corresponde a JPEG (`FF D8 FF`), PNG (`89 50 4E 47 0D 0A 1A 0A`) o PDF (`%PDF-`) y además concuerda con la extensión. El `content_type` guardado lo fija el servidor a partir de la firma, nunca el que envía el cliente. Política expuesta en `GET /api/dentistry/documents/policy/` (formatos y `max_bytes`) para que la UI la muestre sin hardcodear.
5. **Sin huérfanos:** orden en el caso de uso: validar metadatos y vínculo → validar archivo → `store.save` → registrar en `transaction.atomic()`; si el registro falla, `store.delete(key)` (compensación) y se relanza el error. Un rechazo nunca deja registro; un fallo a mitad deja como mucho un archivo sin registro, que no es alcanzable por ningún endpoint.
6. **Vínculo clínico:** al crear, si llega `link_type/link_id`, el repositorio verifica que la atención, plan o evaluación exista con el mismo `company_id` y `customer_id`; si no, 400 `link` («El vínculo no pertenece a este paciente»). Es lectura dentro del propio módulo (sin cruzar contextos).
7. **Descarga autorizada:** `GET /api/dentistry/documents/<id>/versions/<version_id>/file/?disposition=inline|attachment` con `CompanyClinicalPermission`, búsqueda filtrada por `company_id` (otra empresa → 404) y `FileResponse` con: `Content-Type` guardado, `Content-Disposition` con el nombre original saneado, `X-Content-Type-Options: nosniff`, `Content-Security-Policy: sandbox; default-src 'none'; img-src 'self'; style-src 'unsafe-inline'`, `Cache-Control: private, no-store`. La SPA la consume con el token (Blob → Object URL); no se emiten enlaces firmados ni URLs públicas.
8. **Límites de transporte:** `frontend/panel_admin/nginx.conf` fija `client_max_body_size 12m` en `location ~ ^/(api|admin)`; `docs/deployment/docker.md` documenta el ajuste equivalente del `nginx-proxy` externo (`vhost.d/<host>` con `client_max_body_size 12m`). Django: `DATA_UPLOAD_MAX_MEMORY_SIZE` no aplica a archivos; se mantienen los defaults (archivos > 2,5 MB van a temporal).
9. **Permiso:** `CompanyClinicalPermission` + `required_modules = REQUIRED_MODULES` de Odontología, como el resto de vistas clínicas. No se crea un permiso nuevo.

## Alternativas consideradas
- **S3/almacenamiento de objetos** (django-storages + boto3): mejor para escalar y respaldar, pero agrega dependencias, credenciales y costo; descartada por el usuario. El puerto `FileStore` permite cambiar a S3 después sin tocar dominio ni API.
- **Guardar el archivo en PostgreSQL (`bytea`)**: queda dentro del `pg_dump` del deploy (backup gratis), pero infla la base y cada backup/restauración del deploy en hasta 10 MB por archivo; con radiografías el crecimiento es rápido. Descartada.
- **Servir por nginx con `X-Accel-Redirect`**: más eficiente, pero exige montar el volumen en el contenedor del frontend y configurar una ubicación interna; innecesario con archivos ≤ 10 MB y poco tráfico. Se puede adoptar después sin cambiar el contrato.
- **Pillow para validar/regenerar imágenes**: verificación más profunda y miniaturas, pero es una dependencia nueva; la firma de bytes + CSP `sandbox` + `nosniff` cubre el riesgo del MVP. Las miniaturas se muestran escalando la imagen original en el navegador.

## Estrategia de rollback / mitigación
- **Código:** revertir la imagen del backend no toca los archivos (el volumen es independiente) ni los datos ajenos; la migración `0012` solo crea tablas nuevas y es reversible (`migrate dentistry 0011` las elimina; los archivos del volumen quedan intactos para una reaplicación).
- **Datos:** los archivos son de solo-agregar (nunca se sobrescriben ni se borran por la app), por lo que un deploy no puede corromperlos. El `pg_dump` del deploy sigue respaldando los metadatos.
- **Backup de archivos:** el volumen `clinical-files` **no** entra en el backup por deploy (crecería sin límite con la rotación `KEEP_BACKUPS`); se documenta en `docs/deployment/docker.md` como respaldo obligatorio a nivel servidor (p. ej. `docker run --rm -v pocketbiz_clinical-files:/data -v $PWD/backups:/b alpine tar czf /b/clinical-files-<fecha>.tgz -C /data .`). Queda como limitación conocida del PR.
- **Límite de nginx-proxy no ajustado:** la subida > 1 MB responde 413; la UI muestra el error con «Reintentar» sin perder el formulario; se corrige con el `vhost.d` documentado sin redeploy de la app.

## Consecuencias
- Primer patrón de archivos privados del sistema; futuros adjuntos (p. ej. comprobantes) reutilizan `FileStore` y la descarga autorizada.
- La política (formatos/tamaño) es constante de dominio en esta versión; hacerla configurable por empresa sería otra historia.
- Operación: un volumen más que respaldar y un ajuste en `nginx-proxy` antes del primer uso en producción.
