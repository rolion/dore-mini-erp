# DDR-precargar-servicios-desde-hallazgos-catalogo-de-diagnosticos: Sección «Diagnóstico» y verificación del diagnóstico en el odontograma

**Estado:** Propuesto (§3, renombre de «Servicios por condición», sin efecto desde v4: la pantalla se retira)
**Task relacionado:** TASK-precargar-servicios-desde-hallazgos
**Fecha:** 2026-12-03

## Contexto
El usuario pide (2026-12-03) una sección «Diagnóstico» en Odontología para registrar diagnósticos posibles por pieza, condición y superficies con un servicio asociado; que el odontograma precargue el diagnóstico al elegir pieza y superficies; y que, al agregar un hallazgo, se ofrezca registrar o actualizar el diagnóstico en el catálogo cuando no exista. Complementa el DDR `configuracion-y-precarga` (servicios por condición y precarga del plan), que no se reemplaza.

## Pantallas/flujos afectados
1. **Diagnóstico** (nueva, `/pocketbiz/dentistry/diagnoses`, entrada de menú «Diagnóstico» en Odontología, después de «Planes de tratamiento»).
   - Lista paginada con filtros por pieza y condición y búsqueda por texto; columnas Pieza · Condición (insignia) · Superficies · Diagnóstico · Servicio (o «Sin servicio»; «(inactivo)» si aplica) · Acciones (Editar, Eliminar).
   - «Nuevo diagnóstico» y «Editar» abren el mismo `<dialog>`: Pieza (select FDI), Condición (select del catálogo), Superficies (checkboxes válidas para la pieza; deshabilitadas si la condición es de pieza completa), Diagnóstico (texto, obligatorio), Servicio (ng-select del catálogo activo, opcional).
   - «Eliminar» pide confirmación (no afecta hallazgos ya registrados: guardan el texto).
   - «Importar CSV» abre un `<dialog>` con selector de archivo y, al terminar, un resumen: creados, ya existentes, filas omitidas con motivo y nombres de servicio no encontrados.
2. **Odontograma → panel de la pieza → formulario de hallazgo** (existente).
   - Al cambiar pieza, condición o superficies se recalculan las opciones del catálogo para esa combinación exacta. Una sola opción: se precarga en «Diagnóstico» si el campo está vacío o conserva la última precarga. Varias: el campo muestra la lista para elegir (lista de sugerencias del campo de texto) y no se precarga. Ninguna: el campo queda libre.
   - Al pulsar «Agregar hallazgo» con diagnóstico escrito que no está en el catálogo para esa combinación:
     - **Sin diagnósticos para la combinación** → diálogo «Diagnóstico no registrado»: «¿Deseas agregarlo a la tabla de diagnósticos?» con «Agregar a la tabla» y «Solo agregar el hallazgo».
     - **Con diagnósticos para la combinación pero otro texto** → diálogo «¿Actualizar la tabla de diagnósticos?» con las mismas dos salidas.
     - «Agregar a la tabla»/«Actualizar» abre el diálogo de diagnóstico (mismo del punto 1) con pieza, condición y superficies fijas (solo lectura), el diagnóstico escrito y el servicio. En la actualización se elige además «Agregar como otra opción» (por defecto) o «Reemplazar a…» una de las opciones existentes (conserva o cambia su servicio).
     - En todos los casos el hallazgo se agrega al odontograma; si el guardado en la tabla falla, el error se muestra en el diálogo y el hallazgo no se pierde.
   - Sin diagnóstico escrito no hay verificación.
3. **Servicios por condición**: la pantalla del DDR anterior se renombra «Servicios por condición» (antes «Servicios por diagnóstico») para no confundirla con la nueva sección; se explica que es el respaldo cuando el diagnóstico no tiene servicio.

## Componentes/patrones elegidos
- Sección «Diagnóstico»: plantilla «Lista» (`features/products/pages/product-list`) con filtros, más el `<dialog>` de alta/edición de «Configuración con listados en pestañas y diálogo» (`inventory-configuration`) y el patrón de diálogo nativo ya usado en `treatment-plan-detail`. `ng-select` para el servicio (`[items]` estable).
- Importación: `<dialog>` con `input type="file"` y resumen en lista; sin componente nuevo en `shared/`.
- Odontograma: el campo «Diagnóstico» pasa de `textarea` a `input type="text"` con `datalist` (opciones del catálogo) manteniendo el límite de 500; los diálogos usan `NgbModal` como los diálogos existentes del odontograma (confirmar, corregir, descartar).
- Insignia de condición con la misma regla de color de «Servicios por condición».

## Alternativas consideradas
- Precargar siempre el primer diagnóstico cuando hay varios (descartada por el usuario: «Lista para elegir»).
- Bloquear el hallazgo hasta registrar el diagnóstico (descartada: la tabla es una ayuda, el registro clínico no depende de ella).
- Pantalla separada de importación (descartada: un diálogo en la propia sección basta).

## Comportamiento por privilegio/estado
- Acceso clínico V1 (`CompanyClinicalPermission`) y módulos `dentistry`, `customers`, `services`, como el resto de Odontología; el backend valida pieza, condición, superficies, servicio activo de la empresa y unicidad, y filtra por empresa. El frontend no es la barrera.
- Odontograma de solo lectura (evaluación confirmada o perfil archivado): no hay formulario de hallazgo ni diálogos.
- Estados: cargando, vacío («Aún no hay diagnósticos registrados» con «Nuevo diagnóstico» e «Importar CSV»), error con «Reintentar», éxito; doble envío bloqueado en diálogos e importación.

## Consecuencias
- El campo «Diagnóstico» del hallazgo pasa a una línea (antes `textarea` de 2 filas); el límite de 500 no cambia.
- Sin cambios a `docs/design/design-system.md`: se reutilizan plantillas existentes.
