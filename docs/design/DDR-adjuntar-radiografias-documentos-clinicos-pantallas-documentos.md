# DDR-adjuntar-radiografias-documentos-clinicos-pantallas-documentos: Pantallas de documentos clínicos del paciente

**Estado:** Propuesto
**Task relacionado:** TASK-adjuntar-radiografias-documentos-clinicos
**Fecha:** 2026-12-04

## Contexto
PB-ODO-005 pide adjuntar radiografías y documentos (JPG, PNG, PDF; máx. 10 MB) al expediente del paciente, consultarlos con filtros y en el contexto de una evaluación, plan o atención, y reemplazarlos conservando el historial. No existe ninguna pantalla de archivos en el producto.

## Pantallas/flujos afectados
1. **Detalle del paciente** (`/pocketbiz/dentistry/patients/:id`): nueva sección «Documentos» (componente `app-patient-documents-summary`) entre «Atenciones» y «Planes»: últimos 4 documentos vigentes en miniatura/ícono, total y botones «Ver todos» y «Adjuntar documento».
2. **Documentos del paciente** (`/pocketbiz/dentistry/patients/:id/documents`, nueva): lista en tarjetas (galería) con filtros y botón «Adjuntar documento». Acepta `?link_type=&link_id=` para abrir ya filtrada por vínculo (acceso contextual).
3. **Diálogo de carga / reemplazo** (`app-document-upload-dialog`, modal): mismo diálogo para subir uno nuevo o reemplazar (en reemplazo, el vínculo no se cambia y el formulario arranca con los metadatos de la versión vigente).
4. **Detalle del documento** (`/pocketbiz/dentistry/documents/:documentId`, nueva): vista previa, metadatos, descarga, «Reemplazar» e historial de versiones.
5. **Accesos contextuales:** en detalle de atención (`encounter-detail`), detalle de plan (`treatment-plan-detail`) y odontograma/evaluación (`odontogram`), un enlace «Documentos (n)» que abre la pantalla 2 filtrada por ese vínculo, y «Adjuntar» que abre la misma pantalla con el diálogo abierto y el vínculo precargado.

## Componentes/patrones elegidos
- **Pantalla 2:** plantilla «Lista de solo lectura con filtros» (`design-system.md` §5, referencia `movement-list`) con la variante de cuadrícula responsive de Bootstrap (`row row-cols-1 row-cols-sm-2 row-cols-lg-4 g-3`) de `.card`: miniatura (imagen) o ícono de PDF (`far fa-file-pdf`), título, badge del tipo con texto (`badge bg-info-subtle text-info-emphasis border`; `app-status-badge` no se usa porque su ícono denota estado, no categoría), fecha del estudio, vínculo («Atención 12/11/2026», «Plan PT-0004 v2», «Evaluación #3» o «Sin vínculo») y «Cargado por … el …». Se elige galería y no `ngx-datatable` porque la tarjeta pide «listado/galería» y la miniatura es el dato principal de una radiografía; desde `< sm` se ve una tarjeta por fila (sin scroll horizontal).
  - Filtros en una fila de `form-select`/`input type="date"` como en `movement-list`: **Tipo** (todos + catálogo), **Fecha del estudio desde / hasta**, **Vínculo** (todos, sin vínculo, atención, plan, evaluación; si llega por contexto, muestra el vínculo concreto con «Quitar filtro»). Paginación externa como en las listas (`Page`).
  - Las miniaturas se cargan por la API autenticada (Blob → `URL.createObjectURL`, revocadas al destruir); nunca un `src` a URL pública.
- **Diálogo 3:** `NgbModal` como los diálogos existentes (`diagnosis-dialog`). Reactive Form: archivo (input `file` con `accept=".jpg,.jpeg,.png,.pdf"`), título (requerido, 120), tipo (requerido), fecha del estudio (requerida, no futura), descripción (opcional, 1000, contador desde el 80 %), vínculo (opcional: `select` nativo con `optgroup` por atenciones, planes y evaluaciones del paciente; la lista es corta y no necesita búsqueda). Sobre el campo de archivo, texto fijo «Formatos: JPG, PNG o PDF · Máximo 10 MB» (los valores vienen de `GET …/documents/policy/`, no hardcodeados). Validación previa en cliente de extensión y tamaño (comodidad; el servidor decide). Durante la subida: `progress` de Bootstrap con porcentaje (`HttpClient` `reportProgress`) y botón deshabilitado (sin doble envío). Error: `alert alert-danger` con el mensaje del servidor y «Reintentar»; el formulario y el archivo elegido se conservan.
- **Pantalla 4:** plantilla «Detalle» (§5, referencia `product-detail`) en dos columnas desde `lg`: a la izquierda la vista previa (imagen `img-fluid` o PDF en `<iframe>` sin `sandbox` desde un Object URL: Chrome no muestra su visor de PDF en un iframe con `sandbox`; aprobado por el usuario el 2026-12-04, REV-01); a la derecha una `.card` de metadatos (`dl`): tipo, fecha del estudio, descripción («Sin descripción» si vacía), vínculo con enlace a la atención/plan/evaluación, formato, tamaño, «Cargado por» y «Fecha de carga», «Versión n de m». Acciones en la cabecera: «Descargar» (`btn-light`) y «Reemplazar» (`btn-primary`). Debajo, `.card` «Historial de versiones» con una tabla simple (versión, archivo, tamaño, cargado por, fecha) y «Ver»/«Descargar» por fila; la versión vigente con badge «Vigente».
- Si el navegador no puede mostrar la vista previa (error al cargar), `alert alert-info` «No se puede mostrar la vista previa de este archivo» con botón «Descargar».

## Alternativas consideradas
- **Pestaña dentro del detalle del paciente** en lugar de página propia: el detalle ya es largo y una galería con filtros y paginación lo saturaría; la tarjeta nombra «Paciente → Documentos» como vista. Se deja un resumen en el detalle y la página propia.
- **Tabla `ngx-datatable`**: consistente con otras listas, pero pierde la miniatura, que es lo que identifica una radiografía.
- **Vista previa en un modal** en lugar de página de detalle: impide enlazar un documento desde el contexto y mostrar el historial con holgura.

## Comportamiento por privilegio/estado
- Todas las rutas usan `clinicalGuard`; sin acceso clínico se redirige a `dentistry/access-denied`, como el resto de Odontología. **El frontend no es la barrera:** el backend exige `CompanyClinicalPermission` y filtra por `company_id` en listar, ver metadatos, descargar y subir; un enlace conocido de otra empresa o de un usuario sin acceso clínico responde 404/403.
- Paciente archivado: se puede consultar y descargar; «Adjuntar» y «Reemplazar» se muestran deshabilitados con `title` (mismo criterio que planes y proformas).
- Estados: cargando (spinner como en las listas; miniaturas con `placeholder-glow`), vacío («Este paciente aún no tiene documentos» + «Adjuntar documento»; con filtros: «Ningún documento coincide con los filtros» + «Limpiar filtros»), error de carga (`alert-danger` con «Reintentar»), éxito al subir (`alert alert-success` con `role="status"` «Documento … adjuntado», como el resto de Odontología, que no usa toasts, y la lista se refresca; al reemplazar, el detalle pasa a la nueva versión).
- Teclado: tarjetas de la galería son enlaces (`a.card` con foco visible); el diálogo atrapa el foco y devuelve el foco al botón que lo abrió.

## Consecuencias
- Introduce un patrón nuevo reutilizable: **galería de documentos con miniaturas autenticadas**. Se propone en `design-system.md` §5 como «Galería de documentos con filtros (referencia `features/dentistry/pages/patient-documents`)».
- Sin deuda visual aceptada: todas las piezas usan clases y componentes existentes.
