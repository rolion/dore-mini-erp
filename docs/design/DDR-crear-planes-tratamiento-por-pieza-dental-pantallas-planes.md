# DDR-crear-planes-tratamiento-por-pieza-dental-pantallas-planes: Listado, formulario y detalle de planes de tratamiento

**Estado:** Propuesto
**Task relacionado:** TASK-crear-planes-tratamiento-por-pieza-dental
**Fecha:** 2026-12-01

## Contexto
El odontólogo necesita planificar por pieza y fase, ver de un vistazo qué está aceptado, qué avanzó clínicamente y qué se cobró, y registrar sesiones desde la atención. Parte de `docs/design/design-system.md` (§5) y de las pantallas de Odontología existentes.

## Pantallas/flujos afectados
1. **Listado de planes** `/pocketbiz/dentistry/treatment-plans` (menú Odontología → «Planes de tratamiento»; también enlace desde la ficha del paciente).
2. **Formulario** `treatment-plans/nuevo?patientId=…` y `treatment-plans/:id/editar` (borrador): cabecera + líneas.
3. **Detalle** `treatment-plans/:id`: cabecera con acciones, tabla agrupada por fase, versiones, proforma y sesiones.
4. **Sección «Planes de tratamiento»** en la ficha del paciente (lista corta con botón «Nuevo plan»).
5. **Panel «Tratamientos del paciente»** en el detalle de atención (solo atención en progreso): ítems elegibles con botón «Registrar sesión».

## Componentes/patrones elegidos
- **Listado:** plantilla *Lista de solo lectura con filtros* (ref. `inventory/pages/movement-list`); columnas Plan (número y versión), Paciente, Profesional, Fecha, Estado del plan (badge), Ítems (aceptados/total), botón «Nuevo plan». Variante compacta bajo `lg`. Filtros: estado, paciente, búsqueda.
- **Formulario:** plantilla *Formulario con líneas* (ref. `dental-proforma-form`): cabecera (paciente fijo, evaluación de referencia opcional —select de evaluaciones confirmadas—, profesional responsable obligatorio, fecha, notas) y líneas con servicio (ng-select del catálogo), pieza FDI (select con piezas del catálogo, vacío = servicio general), superficies (chips M/D/V/O|I/P|L, solo con pieza), fase, orden, cantidad, sesiones previstas, observaciones clínicas. En una revisión los ítems heredados se muestran bloqueados con candado y texto «Heredado de la versión N».
- **Detalle:** plantilla *Detalle de atención clínica con estados etiquetados* + *selección de líneas y decisión* (ref. `encounter-detail`, `dental-proforma-detail`). Tabla agrupada por **fase** (encabezado de fase con colspan) con columnas: Pieza, Procedimiento, Sesiones (realizadas/previstas), **Aceptación**, **Avance clínico**, **Cobro**, acciones por ítem (Completar, Cancelar, ver sesiones). Tres badges separados con el mismo contraste AA de `encounter-detail` (texto + color, nunca solo color). Bajo `lg` cada ítem es una tarjeta.
- **Acciones de cabecera:** Confirmar, Generar proforma / Ver proforma, Crear revisión, Cancelar plan, Editar (borrador). Confirmar y cancelar usan diálogo `<dialog>` (cancelar con motivo obligatorio, ref. diálogo de acción irreversible con motivo).
- **Ítem no aceptado:** al intentar registrar sesión, el diálogo/alerta muestra el motivo en lenguaje claro («Pendiente de aceptación», «Rechazado», «Aún sin proforma») y un enlace «Resolver aceptación» a la proforma (o «Generar proforma» si no existe).
- **Panel en la atención:** lista de ítems con aceptación y botón «Registrar sesión» (observación opcional); los no aceptados aparecen deshabilitados con motivo y enlace. Reutiliza badges de Agenda/estado del sistema.
- **Tokens/badges:** Aceptación → `badge` de decisión de proforma existente; Avance → planificado (gris), en curso (azul), completado (verde), cancelado (rojo claro); Cobro → «Sin movimiento» / «Con movimiento» (texto neutral).
- Sin componentes nuevos en `shared/`; el componente de tabla agrupada vive en `features/dentistry/components/`.

## Alternativas consideradas
- **Una sola columna «estado» combinada:** descartada; la tarjeta exige aceptación, avance y cobro separados.
- **Odontograma interactivo para elegir pieza:** más vistoso pero costoso y fuera de la tarjeta; select de piezas FDI reutilizando el catálogo (mejora futura).
- **Pestañas por fase:** oculta el plan completo; se agrupa en una sola tabla con encabezados de fase.

## Comportamiento por privilegio/estado
- Estados de pantalla: cargando (esqueleto/spinner), vacío («Aún no hay planes; crea el primero»), error (mensaje + reintentar sin perder datos del formulario), éxito (toast tras confirmar/guardar). Doble envío bloqueado (botón deshabilitado en curso, clave de idempotencia donde aplica). Navegación por teclado y foco gestionado en diálogos; objetivos táctiles 44 px.
- Plan `draft`: editable; `confirmed`: solo avance de ítems, proforma, revisión y cancelación; `superseded`/`cancelled`: solo lectura (con enlace a la versión vigente).
- Solo se muestran acciones permitidas por `allowed_actions` del servidor; **el frontend no es la barrera**: el backend valida acceso clínico, módulos, empresa, estado del plan, aceptación del ítem y estado de la atención.
- Módulo `services` o `dentistry` deshabilitado: la pantalla de «no habilitado» existente; sin `services` no se ofrece el formulario.

## Consecuencias
- Nueva sección del sistema de diseño: «Tabla agrupada por fase con tres estados» (se añade a `design-system.md` §5).
- Deuda visual aceptada: pieza por select (no odontograma); cobro como indicador simple hasta integrar el estado de cuenta de Cobros.
- Cambios de menú y specs de `sidebar-menu`/`menu-layout` por el nuevo subítem.
