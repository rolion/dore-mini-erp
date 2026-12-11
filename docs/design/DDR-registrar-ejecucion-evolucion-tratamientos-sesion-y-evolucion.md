# DDR-registrar-ejecucion-evolucion-tratamientos-sesion-y-evolucion: Sesión clínica en la atención y evolución cronológica

**Estado:** Propuesto
**Task relacionado:** TASK-registrar-ejecucion-evolucion-tratamientos
**Fecha:** 2026-12-04

## Contexto
El detalle de la atención (`features/dentistry/pages/encounter-detail`) tiene hoy un panel «Tratamientos del paciente» (`components/encounter-treatment-sessions`) que registra una sesión definitiva por ítem con una nota. PB-ODO-004 pide una **sesión** por atención con varias **intervenciones**, borrador, confirmación inmutable con resumen, enmiendas con motivo y una **evolución cronológica** con autor.

## Pantallas/flujos afectados
1. **Detalle de la atención** (columna clínica): el panel actual se reemplaza por el componente `encounter-treatment-session` con dos pestañas `nav-tabs` (patrón «Detalle con pestañas»): **«Sesión de hoy»** y **«Evolución»**.
2. **Ficha del paciente**: nueva tarjeta «Evolución clínica» que reutiliza el componente de evolución (`patient-evolution`), bajo «Planes de tratamiento».
3. **Detalle del plan**: el conteo de sesiones por ítem solo cuenta sesiones confirmadas (sin cambio visual) y el ítem enlaza a la evolución del paciente.

### Flujo «Sesión de hoy» (atención en progreso)
1. Lista de ítems del paciente (como hoy): descripción, pieza, plan · fase · «n de m sesiones», badge de aceptación. Los ítems no aceptados quedan con el motivo y el enlace para resolver (sin botón).
2. **«Iniciar tratamiento»** (ítem aceptado sin sesión confirmada previa) o **«Agregar a la sesión»** (ítem ya en curso) agrega una tarjeta de intervención al formulario de la sesión.
3. Formulario de sesión (Reactive Forms): fecha/hora de atención (`datetime-local`, por defecto ahora, no futura) y, por intervención: pieza (solo lectura) y superficies tratadas (casillas de las superficies válidas, precargadas con las del ítem), procedimiento realizado (precargado con el servicio), evolución/notas (`textarea`, contador desde el 80 %, máx. 2000), resultado (opcional, máx. 500) y **avance** (radio: «Continúa en otra sesión» / «Completa el tratamiento»). Botón «Quitar» por intervención.
4. **«Guardar borrador»** (`btn-light`) con línea de estado de sección («Sin cambios» · «Cambios sin guardar» · «Guardando…» · «Guardado ✓» · error con «Reintentar»), patrón «Detalle con edición por sección». **«Descartar borrador»** (`btn-outline-danger`, confirmación `Swal`).
5. **«Confirmar sesión»** (`btn-primary`) abre un `NgbModal` (`backdrop: 'static'`) de un paso con el **resumen**: paciente, cita, profesional ejecutor (el del usuario), fecha/hora y una fila por intervención (pieza, procedimiento, avance — los que completan el tratamiento resaltados con badge «Completa el tratamiento»), más `alert alert-warning` con el **aviso de registro inmutable** («Al confirmar no se puede editar; solo se podrán registrar enmiendas con motivo. No genera cobros.»). El botón queda «Confirmando…» y deshabilitado durante el envío; un error se muestra dentro del diálogo sin perder nada.
6. Tras confirmar: `alert alert-success`, la sesión se muestra en solo lectura en la pestaña y la de «Evolución» se refresca.

**Finalizar la atención** (acción existente) con una sesión en borrador: el servidor responde 409 y se muestra `alert alert-warning` «Confirma o descarta la sesión en borrador antes de finalizar» con enlace a la pestaña.

### Evolución (pestaña de la atención y tarjeta de la ficha)
Lista cronológica (más reciente primero, 10 por página) de sesiones confirmadas del paciente. Cada sesión: fecha/hora de atención, profesional ejecutor, enlace a la cita/atención («C-000123»), autor y fecha de confirmación. Debajo, sus intervenciones: ítem (descripción + pieza/superficies + enlace al plan), procedimiento, evolución, resultado, badge de avance. Si una intervención tiene enmiendas: badge «Enmendada» y `<details>` «Ver correcciones (n)» con cada enmienda: autor, fecha, motivo y **registro previo** (texto anterior tachado no; se muestra «Antes:» / «Después:» por campo cambiado). Textos largos recortados con «Mostrar texto completo».

### Enmendar
Botón «Enmendar» (`btn btn-sm btn-light`) por intervención en la evolución, solo si `can_write`. Abre el patrón «Diálogo de acción irreversible con motivo»: campos editables precargados con el contenido vigente (superficies, procedimiento, evolución, resultado), motivo obligatorio (máx. 500, contador), `alert alert-info` («El registro original se conserva; la enmienda queda con tu nombre y fecha. No cambia el avance ni genera cobros.»), `btn btn-warning` «Registrar enmienda» deshabilitado hasta que haya motivo y algún cambio.

## Componentes/patrones elegidos
- Atención: «Detalle de atención clínica…» + «Detalle con pestañas» (nav-tabs) + «Detalle con edición por sección y línea de estado» para el borrador + diálogo de confirmación de un paso (como la decisión de proforma) + «Diálogo de acción irreversible con motivo» para enmendar.
- Evolución: «Detalle con historial embebido» (lista apilada paginada, `<details>` para el histórico, recorte de textos).
- Badges con texto: avance «Continúa» (`bg-primary-subtle text-primary-emphasis`) / «Completa el tratamiento» (`bg-success-subtle text-success-emphasis`); «Borrador» (`bg-warning-subtle text-warning-emphasis`); «Enmendada» (`bg-secondary-subtle text-secondary-emphasis`).
- Sin componentes nuevos en `shared/`; todo en `features/dentistry/components/`.

## Alternativas consideradas
- **Pantalla propia para la sesión** (ruta nueva): más espacio, pero saca al odontólogo de la atención y duplica el resumen del paciente. Descartada: la tarjeta ubica el flujo en la atención.
- **Mantener «Registrar sesión» por ítem** (un envío por ítem): no permite borrador ni resumen de varias piezas. Descartada.
- **Evolución solo en la ficha**: la tarjeta la pide como pestaña de la atención; se pone en ambos lugares con el mismo componente.

## Comportamiento por privilegio/estado
- `can_write` (servidor): usuario con acceso clínico vinculado a un profesional activo con especialidad. Sin él, la pestaña muestra la sesión y la evolución en solo lectura y un `alert alert-info` tenue con el motivo («Solo un profesional con especialidad vinculado a tu usuario puede registrar sesiones»); los botones Iniciar/Guardar/Confirmar/Enmendar no se muestran.
- Atención finalizada o cancelada: sesión en solo lectura (si había borrador en una atención cancelada, se muestra «Borrador no confirmado» sin acciones); la evolución sigue permitiendo enmiendas.
- Usuarios sin acceso clínico no ven la atención ni la evolución (rutas con `clinicalGuard`; API 403).
- **El frontend no es la barrera:** el backend valida permiso, empresa, paciente, estado de la atención, elegibilidad de cada ítem y unicidad en cada guardado, confirmación y enmienda.
- Estados: cargando (`role="status"`), vacío («Aún no hay sesiones confirmadas»; «No hay tratamientos aceptados para iniciar» con enlace al plan), error con «Reintentar», éxito con `alert-success`.

## Consecuencias
- El panel actual `encounter-treatment-sessions` se sustituye; sus claves i18n que no se reutilicen se retiran.
- Se añade a `design-system.md` §5 el patrón «Sesión clínica con borrador, confirmación inmutable y enmiendas» (referencia: el nuevo componente).
- Sin revisión visual automática; se hará en navegador durante la publicación si hay datos.
