# DDR-precargar-servicios-desde-hallazgos-configuracion-y-precarga: Configuración de servicios y precarga en el plan

**Estado:** Propuesto (§1, pantalla de configuración por condición, retirada en v4: ver `ADR-precargar-servicios-desde-hallazgos-diagnostico-unica-fuente`)
**Task relacionado:** TASK-precargar-servicios-desde-hallazgos
**Fecha:** 2026-12-01

## Contexto
El plan de tratamiento ya tiene listado, formulario y detalle (`features/dentistry/pages/treatment-plan-*`). Falta (a) configurar qué servicio corresponde a cada diagnóstico y (b) precargar ítems desde una evaluación y mantenerlos sincronizados.

## Pantallas/flujos afectados
1. **Configuración «Servicios por diagnóstico»** (nueva, `/pocketbiz/dentistry/treatment-plans/service-defaults`): tabla con una fila por condición del odontograma; columnas Condición (con su color/abreviatura), Servicio predeterminado (select con buscador, opcional) y Alternativas (multiselect). Condiciones de estado (`healthy`, `missing`) en la tabla como filas deshabilitadas con la leyenda «Sin servicio: es un estado». Botón «Guardar» con línea de estado; servicios inactivos ya asociados se muestran marcados «Inactivo» y deben cambiarse para guardar. Acceso desde un botón secundario «Servicios por diagnóstico» en el listado de planes.
2. **Formulario del plan** (existente): al elegir una evaluación aparece un panel «Sugerencias del odontograma» con la tabla de ítems propuestos (pieza, superficies, servicio, precio de catálogo) y botón «Precargar» (agrega los no presentes; repetirlo no duplica), más la lista «Hallazgos sin servicio» con «Agregar manualmente» (abre una línea con pieza y superficies ya llenas y servicio vacío). Las líneas sugeridas muestran el badge «Sugerido» y «Ajustado» si el servicio difiere del predeterminado; quitar una sugerencia pide un clic (no un diálogo) y queda anotada.
3. **Detalle/formulario de un borrador**: cuando hay una evaluación más reciente que la de referencia, banner informativo «El odontograma cambió» con botón «Revisar cambios», que abre un diálogo `<dialog>` con tres secciones (Se agregarán, Se retirarán, Requieren tu decisión con «Conservar»/«Quitar» por ítem) y «Aplicar». Sin cambios: el botón no aparece.
4. **Confirmar**: sin evaluación de referencia el botón sigue visible y, al fallar, el error aparece junto al campo «Evaluación de referencia» con foco en él.

## Componentes/patrones elegidos
- Configuración: plantilla «Formulario de configuración» de `docs/design/design-system.md` §5 (referencia `features/settings/pages/module-settings`) con tabla de la plantilla de formulario con líneas; `ng-select` ya usado en el módulo (servicio y alternativas).
- Panel de sugerencias y tabla: plantilla «Formulario con líneas y paso de resumen» y badges `col-*` del sistema; sin componentes nuevos en `shared/`.
- Diálogo de revisión: patrón `<dialog>` con acciones de Agenda/odontograma (`encounter-detail`), con confirmación explícita.
- Sin desviaciones del sistema de diseño; no se propone cambio a `design-system.md`.

## Alternativas consideradas
- Configurar dentro de «Servicios» del catálogo: mezcla catálogos y obliga a abrir el servicio; descartada.
- Precarga automática sin revisión: contradice «el odontólogo puede revisar, cambiar o quitar».
- Sincronizar sin diálogo: no permite mostrar los ajustes manuales para revisión.

## Comportamiento por privilegio/estado
- Solo administrador (acceso clínico V1): la pantalla y las acciones se ocultan o responden 403 para otros. **El backend es la autoridad**: valida condición, servicio activo de la empresa, paciente activo y estado `draft` del plan; la UI solo refleja `allowed_actions`.
- Estados de pantalla (design-system §4): cargando (esqueleto/spinner), vacío («Aún no hay sugerencias: este odontograma no tiene hallazgos con servicio»), error con reintento, éxito con línea de estado; datos conservados ante fallos; doble envío bloqueado; navegación por teclado y foco al primer campo inválido; textos en es/en/pt.

## Consecuencias
Una pantalla más de configuración por empresa. El panel de sugerencias añade densidad al formulario del plan (ya largo); se mantiene plegable. Los textos clínicos (nombres de condición) dependen del catálogo provisional.
