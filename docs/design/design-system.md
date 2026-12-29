# Sistema de diseño PocketBiz

Fuente de verdad del lenguaje visual de `frontend/panel_admin/`. Lo leen `delivery-start` (al decidir pantallas), `delivery-build` (al implementarlas) y `delivery-publish` (al verificar consistencia). Los tokens del repositorio mandan: este documento los describe, no los redefine.

**Origen:** extraído del código el 2026-10-27 (`src/assets/scss/_variable.scss`, `skins/_white.scss`, `src/index.html`, `src/app/shared/`, y las pantallas de `features/products|customers|sales|expenses|reporting`) y de `DDR-pocketbiz-branding-logos-marca-y-color.md`. Si el código y este documento difieren, el código manda: corrige el documento en el mismo PR.

## 1. Reglas de oro

1. **Reutiliza antes de crear.** Usa un componente de `shared/` o de la plantilla Oreva (`frontend/panel_admin_doc/`). Una pantalla nueva copia la estructura de una existente (sección 5).
2. **Nada de colores, fuentes ni tamaños sueltos.** No escribas HEX en componentes. Usa clases de la plantilla (`btn-primary`, `col-green`, `text-danger`) o variables de `_variable.scss`.
3. **El color nunca va solo.** Estados llevan texto (y, si ya existe, icono). Los botones de solo icono llevan `title` y `aria-label`.
4. **Textos por clave de traducción** (español, inglés y portugués; el español es la referencia y el idioma por defecto). Nunca texto visible hardcodeado: ver `DDR-habilitar-idiomas-es-en-pt-selector-de-idioma.md`. Moneda "Bs" y fechas `dd/MM/yyyy HH:mm` en los tres idiomas.
5. **Un solo patrón por tipo de pantalla**: lista, formulario, detalle, dashboard/reporte.
6. Una desviación de este documento se justifica en el DDR de la tarea o en el PR.

## 2. Tokens

### Color

| Token | Valor | Uso |
|---|---|---|
| `primary` | `#1677FF` | Botón principal, enlaces, acción "ver", elementos activos. Fuente única: `$colors.primary` en `_variable.scss` y `$color-primary` en `skins/_white.scss` |
| `success` | `#54ca68` | Estados positivos (`col-green`) |
| `warning` | `#ffa426` | Alertas y pendientes (`col-orange`) |
| `danger` | `#fc544b` | Errores, estados negativos (`col-red`, `text-danger`) |
| `info` | `#3abaf4` | Información (`col-cyan`) |
| `secondary` / `muted` | `#6c757d` / `#98a6ad` | Texto secundario |
| `dark` | `#191d21` | Fondo del tema oscuro y del sidebar oscuro |
| `body` | `#f6f6f6` | Fondo de página |
| `white` | `#ffffff` | Tarjetas |
| Menú activo (light) | `#125AC4` | Solo ítem seleccionado del menú lateral, texto blanco |

Acciones de tabla (`shared/styles/_table-actions.scss`): ver = `#1677ff`, editar = `#ffc107`, desactivar/activar = `#dc3545`.

Contraste: `#1677FF` sobre blanco da ≈3,9:1. Úsalo en botones con texto blanco, enlaces y texto grande; no para párrafos largos.

### Tipografía

- Fuente: **Inter** 400/500/600/700, cargada en `index.html` (Google Fonts), respaldo `sans-serif`.
- Escala: la de Bootstrap 5 de la plantilla. Títulos de tarjeta con `<h4>`, título de página con `<h5 class="page-title">` en el breadcrumb, énfasis con `fw-bold`.

### Espaciado, forma y densidad

- Grilla Bootstrap 5; breakpoints `sm 576`, `md 768`, `lg 992`, `xl 1200`.
- Espaciado con utilidades Bootstrap/plantilla (`m-4`, `ms-2`, `p-10`, `gap-2`). No uses `px` sueltos para separar bloques.
- Tarjetas (`.card`) como contenedor de todo contenido principal.
- Tema claro por defecto. Existen tema oscuro y skins alternativos en el panel de configuración; las pantallas deben verse bien en claro y oscuro, y no dependen de skins.

### Marca

- Logo principal `assets/images/main-logo.png` (login, sidebar expandido); logo reducido `simple-logo.png` (sidebar contraído); favicon `pocketbiz.ico`; título de pestaña "PocketBiz".
- Avatar de usuario: iniciales, componente `app-user-avatar` (`shared/components/user-avatar`). No se guardan fotos.

## 3. Componentes reutilizables

| Necesidad | Usa | Dónde |
|---|---|---|
| Avatar con iniciales | `app-user-avatar` (`size`: `sm` o `xl`) | `shared/components/user-avatar` |
| Selector de idioma (Spa / En / Pr) | `app-language-selector` (header, landing y autenticación) | `shared/components/language-selector` (nuevo en TASK-habilitar-idiomas-es-en-pt) |
| Mostrar dinero | pipe `money` (`"70.00"` → `Bs 70.00`, vacío → `—`); no convierte ni redondea | `shared/pipes/money.pipe.ts` |
| Usos de un producto (Vendible / Comprable / Insumo / Sin usos) | `app-product-uses` (`[product]`: `canSell`, `canBuy`, `category`); «Insumo» se deriva de la categoría materia prima, empaque o intermedio, es solo visual | `shared/components/product-uses` (nuevo en TASK-mejorar-ux-catalogo-productos-servicios; Inventario conserva su marcado propio) |
| Canal de venta | modelo compartido | `shared/models/sales-channel.ts` |
| Paginación | modelo `Page` | `shared/models/page.ts` |
| Botones de acción en tabla | clases `btn btn-tbl-edit btn-tbl-view\|update\|toggle h-auto` | `shared/styles/_table-actions.scss` |
| Estado de pedido / de pago | `app-order-status-badge`, `app-payment-status-badge` | `features/sales/components/` |
| Estado con icono + fondo tintado (decisión de proforma, aceptación, cobro) | `app-status-badge` (`tone`: `success\|warning\|danger\|info\|muted`, `label`) | `shared/components/status-badge` (nuevo en TASK-simplificar-flujo-proforma-cobro) |
| Cobro de una proforma en un solo paso | `app-payment-dialog` (`kind`, `number`; `open()`; salida `paid`) y `app-collection-panel` (cobro en contexto de una proforma: estado, diálogo y comprobante) | `shared/components/payment-dialog`, `shared/components/collection-panel` |
| Aviso de configuración contable incompleta (409 `posting_configuration_missing`): lista lo que falta y enlaza a «Asientos automáticos» | `app-posting-issues-alert` (`issues`, `settingsLink`, `titleKey`, `linkKey`; salida `navigate`; la usan Cobros y Ventas) | `shared/components/posting-issues-alert` (nuevo en TASK-contabilizar-servicios-cobros-odontologicos) |
| Marcar un tratamiento aceptado como prestado (irreversible, con fecha) | `app-service-dialog` (`kind`, `number`; `open(line)`; salida `rendered`) | `shared/components/service-dialog` (nuevo en TASK-contabilizar-servicios-cobros-odontologicos) |
| Tabla | `ngx-datatable` con clase `material`, paginación externa | plantilla |
| Selector con búsqueda | `ng-select` | plantilla |

Si un componente se necesita en un segundo módulo, muévelo a `shared/` en lugar de copiarlo.

### Badges de estado

Formato único: `<div class="badge-outline col-<color>">Texto</div>`.

| Estado | Color |
|---|---|
| Activo / Entregado / Pagado | `col-green` |
| Inactivo / Cancelado | `col-red` |
| Pedido nuevo | `col-blue` |
| En preparación / Pago pendiente | `col-orange` |
| Listo | `col-indigo` |
| Pago parcial | `col-cyan` |
| Reembolsado | `col-purple` |

**`app-status-badge`** (clases Bootstrap 5.3 `bg-*-subtle text-*-emphasis`, sin HEX): muestra siempre icono + texto, con pares de color de contraste AA en tema claro y oscuro. Lo usan las decisiones de proforma (Sin decidir / Aceptada / Rechazada), la aceptación de la proforma y el estado de cobro (Por cobrar / Parcial / Pagado). El resto de pantallas conserva `badge-outline col-*` y migra a este componente cuando se toque.

### Botones

| Tipo | Clase | Ejemplo |
|---|---|---|
| Acción principal (una por pantalla) | `btn btn-primary` | Guardar, Editar |
| Alta rápida en cabecera de lista | `btn btn-icon icon-left btn-primary rounded-button` con icono `add` | Nuevo producto |
| Acción secundaria/cancelar | `btn btn-light` | Cancelar, Volver |
| Acción de estado (activar/desactivar) | `btn btn-warning` | Desactivar |

Al guardar se deshabilita el botón (`[disabled]="form.invalid || saving || loading"`).

## 4. Estados que toda pantalla debe cubrir

| Estado | Tratamiento |
|---|---|
| Cargando | `loadingIndicator` en tablas; texto "Cargando…" en detalle |
| Vacío | Mensaje en español en `[messages]` de la tabla; nunca una tabla en blanco sin explicación |
| Error de validación | `<small class="form-text text-danger">` bajo el campo, con el mensaje del servidor si existe |
| Error de servidor | Mensaje visible, nunca solo en consola |
| Éxito | Confirmación visible o navegación a la pantalla de detalle/lista |
| Sin permiso | El frontend no es la barrera de seguridad: el backend responde 403 y la UI lo muestra |

## 5. Plantillas de pantalla

Todas empiezan con `<section class="main-content">` y un breadcrumb: título (`h5.page-title`), icono de inicio hacia `/dashboard/main`, módulo y pantalla.

### Lista (referencia: `features/products/pages/product-list`)
- Una `.card` con cabecera: título `<h2><strong>`, buscador (`search-field`, con `label` y `aria-label`), filtro de estado (`form-select`, por defecto **Activos**) y botón "+".
- `ngx-datatable` con columnas: nombre (enlace en negrita al detalle), datos, **Estado** (badge) y **Acciones** (ver, editar, activar/desactivar).
- Paginación externa (servidor), sin ordenamiento en cliente.

### Formulario (referencia: `product-form`)
- `.card` con `card-header` (`h4`) y `card-body`; `form.register-form m-4` con Reactive Forms.
- Campos en `.form-group col-md-*` con `label` asociado; obligatorios marcados con `<span class="text-danger">*</span>`.
- Pie: `Guardar` (primario) y `Cancelar` (`btn-light ms-2`), que vuelve al detalle (edición) o a la lista (alta).
- Los errores del servidor se muestran por campo.

### Detalle (referencia: `product-detail`)
- `.card` con `h4` = nombre del registro; datos en `<dl class="row m-4">` con `dt.col-sm-3` / `dd.col-sm-9`.
- Estado como badge; fechas `dd/MM/yyyy HH:mm`; texto de relleno "Sin …" cuando no hay dato.
- Acciones bajo los datos: Editar (primario), Activar/Desactivar (`btn-warning`), Volver (`btn-light`).

### Dashboard y reportes (referencia: `features/reporting`)
- Selector de periodo arriba (`app-period-selector`), tarjetas de cifras con `app-report-card` y listas/tablas debajo; los textos de apoyo van en `<small class="text-muted">` y los vacíos dicen «Sin registros»
- Fuente deshabilitada: la tarjeta conserva su título y dice **«No disponible: módulo deshabilitado»** (nunca 0 ni error). Fuente activa sin datos: totales y conteos en 0; listas, desgloses, rankings y promedios dicen **«Sin registros»** (DDR-reportes-adaptar-modulos-activos-estados-de-fuente).
- Etiquetas de negocio exactas: **"Ganancia estimada"** (nunca "utilidad" o "ganancia real").
- **Reportes con fuentes distintas (TASK-rediseno-visual-pantalla-reportes):** contenedor `max-width: 80rem` centrado; una sección por fuente con `h2.h5` y chip informativo (`badge rounded-pill bg-primary-subtle|bg-secondary-subtle`), KPIs grandes arriba (`display-6`) y operativos más pequeños (`h4`), tarjetas de igual altura (`col d-flex` + `app-report-card.d-flex.w-100`). Criterios largos y tablas secundarias van en `<details class="reports-details">` cerrado («¿Cómo se calcula?», «Ver por cuenta»); auxiliares con `text-body-secondary`. Avisos cerrables con `btn-close` + `aria-label` que reaparecen al cambiar de periodo; un importe negativo se marca con `text-danger` y una etiqueta de texto. Ver `DDR-rediseno-visual-pantalla-reportes-jerarquia-analitica`.

### Formulario de configuración con pestañas (referencia: `features/settings/pages/module-settings`)
- `.card` con `card-header` (`h4` «Configuración de <módulo>») y pestañas «General» / «Historial de cambios» (`nav nav-tabs`, `role="tablist"`).
- General: una fila por ajuste con `label`, control, descripción del efecto (`small.text-muted`), «Valor predeterminado» con «Restablecer» y error junto al campo (`small.text-danger`). Pie: «Guardar cambios» (primario) y «Cancelar cambios» (`btn-light`), ambos deshabilitados sin cambios; aviso de salida con `unsavedChangesGuard` + `beforeunload`.
- Historial (`app-settings-history`): filtros Desde/Hasta/Ajuste, tabla apilada en móvil, paginación `ngb-pagination`; vacío «Sin cambios registrados.».

### Configuración con listados en pestañas y diálogo (referencia: `features/inventory/pages/inventory-configuration`)
- `.card` con `h4` y `nav-tabs` (`role="tablist"`); cada pestaña es un listado con buscador por nombre, filtro de estado (por defecto **Activos/Activas**) y botón «+», en tabla Bootstrap simple apilada en móvil (`inventory/components/_inventory-table.scss`).
- Alta/edición en diálogo (`NgbModal`, patrón de `category-dialog`); sin eliminar: los registros usados se desactivan. Los bloqueos del servidor (409) se muestran en `alert alert-warning` sobre la tabla con el motivo, y un registro bloqueado deshabilita sus campos con `small.text-muted` que explica por qué.

### Sección condicionada por módulo en un formulario (referencia: `product-form`, bloque «Inventario»)
- `h5` de sección, interruptor `form-check form-switch` y selector dependiente (`form-select`) que aparece solo si el interruptor está activo. Todo el bloque se renderiza únicamente si el módulo está habilitado (`ModulesService.enabledKeys$`); lista y detalle añaden columnas/filas solo en ese caso. Un 409 de regla de negocio se muestra con `alert alert-warning` sin perder lo escrito.

### Formulario con líneas y paso de resumen (referencia: `features/inventory/pages/stock-opening`)
- Cabecera de campos + tabla de líneas (selector sin repetir elementos ya elegidos, datos de solo lectura derivados, campo numérico, quitar) y «+ Agregar línea». Una línea con problema de negocio se marca con `table-warning` y se explica en un `alert alert-warning`; mientras exista, no se avanza.
- «Revisar resumen» cambia, en la misma ruta, a un `card` con `dl.row` y tabla de solo lectura; «Confirmar» (primario) y «Volver a editar» (`btn-light`). Confirmar se deshabilita y muestra «Registrando…» mientras envía; el formulario genera una clave de idempotencia al abrirse y la reutiliza en cada reintento. Cancelar vuelve a la lista sin escribir y con cambios pendientes usa `unsavedChangesGuard`.

#### Variante con cantidades acotadas por un pendiente (referencia: `features/purchases/pages/reception-form`)
- Tabla con todas las líneas del documento de origen: producto de solo lectura, cantidades de contexto (comprada, recibida, pendiente) y un único campo editable; el campo se valida contra el pendiente y se deshabilita si no queda nada, con «Recibir todo lo pendiente» sobre la tabla. Las líneas vacías o en cero se omiten; se exige al menos una positiva. Un selector de cabecera (p. ej. almacén) se muestra solo si el módulo opcional está habilitado y alguna línea lo necesita. Mantiene el paso de resumen (confirmar mueve existencias) y la clave de idempotencia generada al abrir.

#### Variante de un solo paso con totales calculados (referencias: `features/purchases/pages/purchase-form` y `features/sales/pages/order-create`)
- Misma plantilla, sin «Revisar resumen» cuando guardar no es irreversible (un borrador): cabecera + tabla de líneas con «+ Agregar línea», subtotal por línea y fila **Total** de solo lectura (`MoneyPipe`) bajo la tabla. Los importes que se muestran mientras se escribe se calculan en una función pura de aritmética entera que replica la regla del servidor; tras guardar manda el servidor.
- **Pedido nuevo (`order-create`, DDR-pedido-pantalla-unica-creacion-formulario-unico):** el borrador vive en el navegador y nada se guarda hasta el botón primario («Iniciar preparación»), que crea el documento completo. Cabecera de dos columnas, bloque «Detalle del pedido» con selector + cantidad + «Agregar» (un producto ya listado suma cantidad), tabla de líneas, y totales a la derecha (Subtotal, Descuento con ayuda del tope configurado, Total) sobre el botón. Un 409 de stock marca las filas con `table-warning` y lo explica en `alert-warning` sin borrar lo escrito.
- Los errores de una línea (`small.text-danger` bajo su campo, fila `table-warning` si vienen del servidor) se muestran junto a la línea y nunca borran lo escrito. Si falta un dato maestro (p. ej. proveedores), el selector ofrece «Crear …» en un diálogo (`NgbModal`) en vez de salir de la pantalla. Salir con cambios usa `unsavedChangesGuard`.

### Variante compacta de lista (< `lg`, 992 px; referencia: `features/inventory/pages/stock-list`)
- **Excepción — Productos (`features/products/pages/product-list`):** el corte es **957 px** (`max-width: 956.98px`), no 992: bajo 957 px tarjetas y filtros plegables; desde 957 px tabla (Nombre, Categoría, Usos, Precio, Estado, Unidad base si Inventario, Acciones) con filtros siempre visibles (TASK-productos-tabla-desde-957px). **Servicios (`features/services/pages/service-list`) sigue la misma excepción:** bajo 957 px tarjetas y botón «Filtros» plegable; desde 957 px tabla (Nombre, Precio, Duración, Estado, Especialidad, Acciones) con filtros siempre visibles y «Aplicar» disponible.
- «Registrar apertura» (acción primaria) arriba, a ancho completo. Debajo, un botón «Filtros» (con contador de filtros activos y `aria-expanded`) que abre/cierra el panel (`NgbCollapse`); el panel empieza cerrado y trae «Aplicar» (consulta y repliega) y «Limpiar filtros». En escritorio los filtros se ven siempre y se aplican al instante.
- La tabla pasa a tarjetas (`ul` > `li.card`, rejilla de 1 columna en móvil y varias en tablet): cabecera con el nombre (enlace al detalle) y los botones de acción; cuerpo `dl` con pares etiqueta/valor, y la existencia resaltada. Botones de al menos 44 px de alto.

### Lista de solo lectura con filtros (referencia: `features/inventory/pages/movement-list`)
- Misma estructura que Lista, sin botón «+» ni acciones Editar/Eliminar (registros inmutables): breadcrumb, `.card`, formulario de filtros en fila (`label` + `input type=date`/`form-select`, «Limpiar filtros»), `ngx-datatable` con paginación del servidor. Las cantidades de entrada y salida van en columnas separadas, alineadas a la derecha, con «—» en la que no aplica y la unidad en su propia columna. Error de servidor en `alert alert-danger` con «Reintentar». El enlace a un documento de otro módulo solo se muestra si el servidor indica que ese módulo está habilitado y existe su pantalla. El detalle sigue la plantilla Detalle (`dl`) y enlaza registros relacionados (contramovimientos). Si la lista tiene filtros que la persona quiere conservar al entrar a un detalle, se guardan en un servicio en memoria (`StockFiltersState`, referencia: `stock-list`) y se restauran al volver. Los usos de un producto se muestran como badges con texto («Comprable» azul, «Vendible» verde, «Sin usos» gris) y la categoría sin asignar como «Sin clasificar» gris. **Variante compacta (< 992 px):** los filtros van en un panel que se abre con el botón «Filtros» (icono de embudo, contador de filtros activos y chips cuando está cerrado) y se aplican con «Aplicar filtros» (cierra el panel y lleva el foco al resumen «Mostrando n–m de N»; en escritorio siguen aplicándose solos); la tabla pasa a tarjetas planas, una columna y dos desde 576 px, paginadas con `ngb-pagination`. La vista se elige con `CompactViewportService` y `@if` (no se oculta `ngx-datatable` con CSS). Referencia: `features/inventory/pages/movement-list` (cabecera con la referencia —«Sin referencia» si falta— y botones circulares de 44 px para ver el detalle y abrir el documento de origen; cuerpo `dl` con origen, fecha y hora, producto, almacén, tipo, entrada y salida; la unidad va junto a la cantidad y el «—» de la que no aplica se atenúa).

#### Variante con seguimiento de estados y alta rápida (referencia: `features/purchases/pages/purchase-list`)
- Lista con filtros que conserva el botón «+» (el documento se crea desde la lista), un buscador por referencia y varias columnas de estado en badges de texto (documental, recepción, pago) más una columna de saldo; los estados que no aplican al documento (borrador, cancelado) muestran «—». Los filtros viven en la URL. **Bajo `lg` (992 px)** los filtros se pliegan tras un botón «Filtros» (con contador de filtros activos, `aria-expanded`/`aria-controls`) y «Aplicar filtros» consulta y los pliega (un rango de fechas inválido los mantiene abiertos); la tabla se sustituye por **tarjetas** (`article` con cabecera Referencia + acciones ver/editar de 44 px y `dl` con Fecha, Proveedor, Total, Recepción, Estado, Pago y Saldo, «—» donde no aplica) y `ngb-pagination` bajo ellas. Desde `lg` se mantiene la tabla y los filtros siempre visibles con aplicación automática. Desviación de «tabla apilada en móvil» justificada por la cantidad de columnas de estado (TASK compras responsive). **Vacío con filtros aplicados:** muestra cada filtro activo como badge, «Limpiar filtros» y el acceso al alta; sin filtros, solo el mensaje de «aún no hay…».
- **Variante compacta con período (referencia: `features/expenses/pages/expense-list`):** bajo `lg` el botón «Registrar gasto» (texto visible) va arriba, y los tres botones de período pasan a un `select` («Personalizado» como valor neutro) que es el primer filtro del panel plegable y precarga Desde/Hasta sin consultar; editar una fecha devuelve el `select` a «Personalizado». «Aplicar filtros» consulta, pliega y enfoca «Mostrando n–m de N»; el total vigente queda fuera del panel. Tarjetas con descripción y fecha, acciones de 44 px y `dl` (Categoría, Método de pago, Proveedor, Monto resaltado, Estado en badge con texto: Vigente verde, Anulado gris). No muestra «Contabilizado» (DDR gastos-lista-responsive).

### Catálogo: Productos y Servicios (referencia: `features/products`, `features/services`)
- **Lista:** plantilla Lista; columnas Nombre, Categoría, **Usos** (`app-product-uses`), Precio (`money`, a la derecha), Estado y, con Inventario, Unidad base; los inactivos se atenúan (`text-muted`) además de su badge. Servicios: mismas acciones de tabla (`@use table-actions`, iconos `fas`), buscador con icono y precio a la derecha.
- **Detalle:** plantilla Detalle con badge de estado (y chips de usos en Productos) en la cabecera, una fila de cifras (`small.text-muted` + `h5`: Precio, Categoría/Unidad base en Productos; Precio base, Duración, Especialidad en Servicios), `dl` solo con lo secundario y las fechas al pie en `small.text-muted` («Creado … · Última actualización …»). No se muestran bloques de receta hasta que exista Producción.
- **Formulario de producto:** sección «Usos del producto» con Categoría, «Se puede vender» (con su precio debajo), «Se puede comprar» y la línea «Se mostrará como:» con `app-product-uses` en vivo.

### Detalle de documento en curso con acciones en la cabecera (referencia: `features/sales/pages/order-detail`, estados IN_PREPARATION, READY y DELIVERED; DDR-pedido-pantalla-unica-creacion-detalle-pedido-en-curso)
- Cabecera: título con código, badge de estado y badge de cobro; a la derecha el botón primario del siguiente paso, «Registrar pago» (outline, solo si el servidor lo permite), «Cancelar» (outline-danger) y «Volver». Datos en `dl.row` de cuatro columnas (etiqueta/valor × 2), tabla de líneas de solo lectura, importes a la derecha (Subtotal, Descuento, Total) y detalle de pagos. Registrar un pago abre un modal (`NgbModal`) con errores por campo, clave de idempotencia por intento y cierre que devuelve el documento actualizado.

### Detalle con etapas y cifras clave (referencia: `features/production/pages/order-detail`; DDR-consultar-ordenes-seguimiento-estado-detalle-orden-rediseno)
- Para documentos que avanzan por etapas con un lote o saldo que seguir. Cabecera: `h4` con el número, `app-status-badge` (Borrador gris, En preparación ámbar, En refrigeración azul, Listo para empacar verde) y debajo «receta · producto · almacén»; acciones del estado bajo la cabecera y, si la primaria está deshabilitada, su motivo en texto legible enlazado con `aria-describedby`. **Línea de etapas:** `ol` de cuatro pasos (hecho con check, actual con `aria-current="step"`, pendiente atenuado) con la fecha de cada etapa alcanzada; 2 columnas en móvil y 4 desde 576 px. **Cifras clave:** tarjetas (1 columna en móvil, 2 en tablet, en fila desde 1200 px) y la que responde la pregunta principal («Disponible para empaque») con borde de énfasis. Después, dos tarjetas («Datos de la orden» y «Lote y refrigeración», esta con barra de progreso `role="progressbar"` hacia el mínimo) y la tabla de líneas con columna «Diferencia» (aritmética entera) o tarjetas bajo 957 px. Sin datos repetidos entre bloques. Un solo consumidor hoy: si otro módulo lo necesita, mover la línea de etapas a `shared/`.
- **Acción secundaria bloqueada con tooltip** (referencia: «Recalcular costo»; TASK-tooltip-recalcular-costo-deshabilitado): cuando una acción secundaria (`btn-light`) no se puede usar por una configuración pendiente, se muestra deshabilitada en vez de ocultarse y explica qué habilitar con `NgbTooltip` (`triggers="hover focus"`, `container="body"`: un clic o toque enfoca el contenedor y lo abre; no se agrega `click`, porque alternaría y cerraría el tooltip recién abierto por el foco). Como un `button` deshabilitado no recibe hover ni foco, el tooltip va en un `span` contenedor que es el control accesible: `tabindex="0"`, `role="button"`, `aria-disabled="true"` y `aria-label` = «acción. motivo»; el `button` interno queda `disabled`, `tabindex="-1"` y `aria-hidden="true"`. El texto sale de un motivo que da el servidor, con uno genérico para motivos desconocidos. Para la acción **primaria** se mantiene el motivo en texto visible con `aria-describedby`.

### Detalle con historial embebido (referencia: `features/inventory/pages/stock-detail`)
- Plantilla Detalle (`.card`, `h4` = nombre, `dl.row`) más acciones bajo los datos (la principal en `btn-primary`, una acción condicionada por regla de negocio que, si no aplica, se oculta y se explica con `small.text-muted`) y una sección `h5` con el historial: tabla Bootstrap apilada (`_inventory-table.scss`), 10 filas por página con `ngb-pagination`, vacío con mensaje (nunca error), y enlace «Ver detalle» a cada registro. Un saldo negativo se marca con texto («Negativo», `badge-outline col-red`) además del color `text-danger`.

### Detalle con edición por sección y línea de estado (referencia: `features/dentistry/pages/patient-detail`)
- Plantilla Detalle con varias `.card`, cada una editable por separado: encabezado con `h4`, etiqueta «Editando» (`badge bg-primary-subtle`) y botón «Editar» (`btn btn-sm btn-light`); al editar, pie con «Guardar …» (`btn-primary`) y «Cancelar» (`btn-light`). Cada sección tiene su propia **línea de estado** (`small`, `role="status" aria-live="polite"`): «Sin cambios» · «Cambios sin guardar» · «Guardando…» · «Guardado ✓» · «No se pudo guardar. Tus cambios siguen aquí.» con «Reintentar» (`text-danger`). Los resultados de guardado no usan banners globales, para que un guardado parcial se vea en cada sección. Foco: al abrir, al primer campo; al guardar o cancelar, de vuelta al botón «Editar». Errores de campo con `aria-invalid="true"` y `role="alert"`, y el primer campo inválido recibe el foco. Un campo de texto largo muestra contador «n / máx» desde el 80 % del límite. Un dato clínico vacío se muestra «Sin registrar» en texto neutro (nunca como ausencia declarada).
- Registro histórico (auditoría) en `<details>` con `nav-tabs` por origen y textos largos recortados con «Mostrar texto completo». Archivar/reactivar usan un diálogo `Swal` con `btn-warning` (sin colores HEX) que explica el efecto; el perfil archivado muestra un `alert-secondary` de solo lectura con la acción de reactivar y botones «Editar» deshabilitados con `title`.

### Detalle de atención clínica con alerta y estados etiquetados (referencia: `features/dentistry/pages/encounter-detail`; DDR-gestionar-atencion-odontologica-desde-citas-listado-y-detalle-de-atencion, revisión v2)
- Encabezado con el nombre de la persona y **dos badges con etiqueta** («Cita: …», «Atención: …») en `bg-{tono}-subtle text-{tono}-emphasis` (tonos: warning, primary, success, danger, secondary; contraste AA en claro y oscuro; siempre con texto). Mapeo en `features/dentistry/models/encounter.ts` (`appointmentTone`, `encounterTone`).
- **Franja de alerta clínica:** `alert alert-warning` con `role="note"` bajo el encabezado que repite los datos que no se deben pasar por alto (alergias, antecedentes médicos, medicación) en una línea «Etiqueta: valor»; se oculta si no hay datos.
- Cuerpo en dos columnas desde `lg` (trabajo clínico a la izquierda, resumen a la derecha; en móvil el resumen va primero). La acción principal del estado (p. ej. «Finalizar») junto al campo que la precede; la acción destructiva, separada a la derecha y `btn-outline-danger`. Acciones con el contenido centrado (`inline-flex`, también en enlaces `a.btn`) y `min-block-size: 44px` solo en pantallas táctiles (`@media (pointer: coarse)`); con mouse miden lo mismo que los botones de las listas. Cuando una acción aún no procede, se muestra deshabilitada con el motivo en `alert alert-info` y `aria-describedby`.
- Datos clínicos vacíos: «Sin registrar» (nunca «Sin dato»); si el dato se registra en otra pantalla, enlace «Registrar». En solo lectura los campos de texto se muestran como párrafo con vacío explícito («Sin observaciones»), no como un campo deshabilitado.

### Detalle con pestañas y acciones de ciclo de vida (referencia: `features/purchases/pages/purchase-detail`)
- Plantilla Detalle con `nav-tabs` de Bootstrap simple bajo el `card-header` (pestaña «Resumen» y, más adelante, las de documentos relacionados) y badge de estado junto al título (`col-orange` borrador, `col-green` confirmada, `col-red` cancelada, siempre con texto). Las acciones salen de `allowed_actions` del servidor; una acción que aún no existe se muestra deshabilitada con `small.text-muted`. Confirmar y Cancelar abren diálogos `NgbModal` (`backdrop: 'static'`): el de confirmar resume el documento y avisa del bloqueo; el de cancelar mantiene el botón `btn-danger` deshabilitado hasta que el motivo recortado no esté vacío (máx. 500). Sin componente compartido nuevo. Las pestañas de documentos relacionados (p. ej. «Recepciones») muestran primero el avance (tabla de solo lectura con Comprada/Recibida/Pendiente) y después la tabla apilada de documentos con referencia enlazada, fecha, badge de estado con texto y usuario; el vacío se explica y la acción de alta sale de `allowed_actions`.
- **Pestaña con resumen y alta por diálogo** (referencia: `features/purchases/components/purchase-payments-tab`): una pestaña de documentos hijos puede abrir el alta en un `NgbModal` (`backdrop: 'static'`) en lugar de una pantalla; el diálogo hace él mismo la llamada, muestra el dato de contexto que limita el alta (p. ej. el saldo), conserva lo escrito y no se cierra ante un error del servidor, y reutiliza una clave de idempotencia generada al abrir. Al terminar, la pestaña se recarga y el detalle relee el documento (las acciones salen de `allowed_actions`).

### Detalle con selección de líneas y registro de decisión (referencia: `features/quotations/pages/proforma-detail`, `features/dentistry/pages/dental-proforma-detail`)
- **Actualización (TASK-simplificar-flujo-proforma-cobro):** «Aceptar todo» abre el diálogo con todas las líneas sin decidir; el diálogo de decisión es de **un solo paso** (frase de resumen + lista + campos + un «Confirmar» con el aviso de irreversibilidad), con *quién acepta* precargado (responsable si el paciente es menor), *Referencia/evidencia* plegada en «Más datos» y *Motivo* solo al rechazar o rectificar. Tras aceptar, si hay saldo y Cobros está habilitado, el mensaje de éxito ofrece **«Cobrar ahora (Bs X)»** / «Más tarde». El `dl` de totales añade **Cobrado** y **Saldo por cobrar** (con Cobros habilitado). Cobro: `app-payment-dialog` (saldo, atajos Total / 50 % / Otro, reparto automático en orden con «Se aplicará a…», «Distribuir por tratamiento» plegado, una confirmación). Ficha del paciente: columnas Aceptado · Cobrado · Saldo y «Cobrar» por fila.
- Plantilla Detalle con tabla de líneas que ofrece casillas (solo para líneas pendientes y si el servidor permite la acción, con `aria-label` por fila) y una columna **Decisión** con badge de texto (Pendiente gris, Aceptada verde, Rechazada rojo) y fecha. Los importes propuesto, aceptado y pendiente se muestran separados en un `dl`, nunca mezclados con el saldo financiero.
- «Registrar decisión» abre un `NgbModal` (`backdrop: 'static'`) en dos pasos: datos (aceptan/rechazan, nombre, medio, referencia, motivo) y **resumen** con exactamente las líneas elegidas y su importe; la clave de idempotencia se genera al abrir y se reutiliza en cada reintento. Rectificar usa el diálogo de acción irreversible con motivo. Componentes compartidos en `shared/components/proforma-decisions/` (`decision-dialog`, `rectify-dialog`, `decision-history`).
- Historial embebido (tabla apilada, 10 por página) y versiones anteriores en solo lectura con `alert alert-info`. Vista imprimible (`…/imprimir`) sin menú, con `@media print` y solo los campos que el servidor declara comerciales.

#### Variante con totales por moneda (referencia: `features/accounting/pages/entry-list`)
- Lista de solo lectura con filtros en la URL y, sobre la tabla, un recuadro «Totales del filtro» con **una fila por moneda** (moneda, importe, N.º de entradas y desglose Productos/Servicios): los totales son de todo el conjunto filtrado, nunca de la página, y no se suman monedas distintas (el pipe `money` solo sirve para BOB; otras monedas se muestran como «70.00 USD» con `formatAmount`). Bajo el título, periodo consultado y cobertura del libro en `small.text-muted`; un `alert alert-info` fijo aclara que son cobros recibidos, no saldo ni utilidad. El enlace al documento de origen solo se ofrece si el servidor declara `source.available`.

#### Variante de operación con previsualización obligatoria (referencia: `features/accounting/pages/regularization`)
- Una sola pantalla con `.card` de configuración (periodo y reglas de mapeo en filas `select`/`date`, sin valores por defecto) y, tras «Previsualizar», una segunda `.card` «Resumen» con un `alert alert-info` («no se ha escrito nada») que lleva un **titular de resultado** en negrita (pagos revisados y cuántos se crearían, ya existen, tienen otra cuenta o requieren revisión); bajo ella, una **lista de alcance** en `small.text-muted` (periodo revisado o «sin filtro», una línea por regla aplicada y los métodos sin regla, cuyos pagos quedan pendientes: la regla elige cuenta, no filtra); luego la tabla por origen × cuenta × moneda con columna «Qué pasa» en `app-status-badge` (verde solo lo que se crea; el resto no se toca) y nota «cada fila agrupa pagos; importes = entradas registradas, no saldo», datos ausentes y casos a revisar. «Aplicar» (`btn btn-warning`) solo se habilita si hay algo que crear y el formulario no cambió desde la previsualización (`alert-warning` pide volver a previsualizar); confirma en un diálogo estático (patrón de acción irreversible) y el resultado reemplaza el aviso por `alert alert-success` con enlace al libro. 409 «en curso» en `alert-warning`.

#### Panel de cuentas por evento con vista previa Debe/Haber (referencia: `features/accounting/components/posting-config-panel`)
- Componente compartido `app-posting-config-panel` (`@Input() module`) que se monta en la configuración de cada módulo que contabiliza (CONT-12): pestaña «Asientos automáticos» de `module-settings` en Ventas, Compras e Inventario y la página `/expenses/settings` en Gastos. Arriba, un aviso de estado (`alert-info` tenue si Contabilidad está deshabilitada, `alert-warning` con la lista de faltantes si está habilitada y falta configurar, `alert-success` tenue si está completa) y la nota fija «los cambios aplican solo a operaciones nuevas».
- Secciones en tablas Bootstrap simples (`inventory-table`), una fila por rol / método de pago / categoría de gasto: `label` + `select` nativo con las cuentas activas en BOB de la clasificación requerida (pista bajo el campo), «Guardar» por fila y estado de la fila («Guardando…», «Guardado ✓», error del servidor bajo el campo con `role="alert"`). Un rol compartido con otro módulo lo dice con `small.text-body-secondary`; sin cuentas elegibles, el selector se explica y enlaza a Cuentas.
- «Asientos previstos»: una `card` por evento con tabla Debe/Haber; la cuenta se recalcula al elegir (antes de guardar), «Sin configurar» y «ya no es válida» en `text-warning-emphasis` (siempre con texto) y «Según el método de pago / la categoría» en `text-body-secondary` cuando la cuenta depende de la operación.

- **Alerta tenue (patrón admitido):** para alertas informativas con texto que hay que leer, `alert alert-info bg-info-subtle text-info-emphasis border-info-subtle` (mismo par de colores que `app-status-badge`, contraste AA). El `alert-info` de la plantilla (texto blanco sobre azul claro, ~2,2:1) no cumple AA y las demás pantallas deben migrar al estilo tenue cuando se toquen. Fechas de tablas con `date: 'dd/MM/yyyy'`.

### Tabla agrupada por fase con tres estados separados (referencia: `features/dentistry/pages/treatment-plan-detail`; DDR-crear-planes-tratamiento-por-pieza-dental-pantallas-planes)
- Una sola tabla con un encabezado por grupo (fase) y columnas independientes para estados de naturaleza distinta (aceptación comercial, avance clínico, cobro): cada uno con su propio badge de texto + color (nunca solo color), sin mezclarlos en una columna «estado». Bajo `lg`, cada fila pasa a tarjeta con los tres estados visibles.
- Cuando una acción no procede por un estado ajeno (p. ej. ítem sin aceptar), el botón queda deshabilitado con el motivo en texto y un enlace para resolverlo, en lugar de ocultarse.

### Autenticación (referencia: `signin`, `signup`)
- Tarjeta centrada y angosta (≈480–520 px) con `main-logo.png` y `alt="PocketBiz"`; sin imagen lateral en login.
- Campos de contraseña: `<app-password-toggle [target]="input">` (`shared/components/password-toggle`) dentro del `form-group position-relative`, con el input `psr-password`; inicia oculto con ojo tachado (`eye-off`) y alterna a `eye`.

### Diálogo de acción irreversible con motivo (referencia: `features/inventory/components/movement-reverse-dialog`, `features/purchases/components/receipt-revert-dialog`)
- Acción destructiva de un documento (revertir un movimiento o una recepción) desde su detalle: botón `btn btn-warning` bajo los datos, visible solo si el servidor lo permite (`reversal.allowed` / `can_revert`); si el documento está confirmado pero no es revertible por su origen, se oculta y se explica con `small.text-muted` con el mensaje del servidor. Nunca se ofrece una segunda reversión.
- Diálogo `NgbModal` (`backdrop: 'static'`) como el de cancelar compra: `dl` o tabla con lo que se revierte (todas las líneas del documento, sin reversión parcial), `alert alert-info` con el efecto y lo que **no** hace (p. ej. no devuelve pagos), motivo obligatorio (`textarea`, contador, `maxlength`), `btn btn-danger` deshabilitado hasta que el motivo recortado no esté vacío («Revirtiendo…» al enviar) y «Volver» `btn-light`. Los errores del servidor (400 del motivo bajo el campo; 409 de stock con producto y saldo en `app-insufficient-stock-alert` o `alert alert-warning` con todas las líneas) quedan dentro del diálogo sin perder el motivo escrito.
- Al terminar se recarga el detalle con `alert alert-success` y un bloque «Reversión» (`h5` + `dl`) con contramovimiento enlazado, usuario, fecha y motivo; el estado se muestra con badge «Revertido»/«Revertida» y texto.

## 6. Menú y layout

- Catálogo → Servicios (`/pocketbiz/catalog/services`, `/new`, `/:id`, `/:id/edit`): módulo opcional `services`, plantillas Lista/Formulario/Detalle de productos. Precio con `money`, duración con «min», código siempre en mayúsculas. Especialidad opcional desde Personal cuando está habilitado; sin él, selector deshabilitado y explicación visible, sin bloquear el guardado. Ver `DDR-administrar-catalogo-servicios-pantallas`.
- Odontología → Pacientes (`/pocketbiz/dentistry/patients`, PB-ODO-001): lista, alta por selección de cliente existente y ficha `/:id` con Perfil (administrativo) / Antecedentes (clínico e historial). Reutiliza Lista, Formulario, Detalle y detalle con pestañas de §5. Acceso clínico comprobado en backend, admin autorizado en v1; no mostrar pestañas de capacidades futuras. Vacíos clínicos: «No informado», sin presumir ausencia. Véase `DDR-perfil-odontologico-pacientes-ficha-y-listado.md`.
- Odontología → Pacientes → Odontograma (`/pocketbiz/dentistry/patients/:id/odontogram`, PB-ODO-002): botón «Odontograma» en la cabecera de la ficha. Patrón **Odontograma**: SVG propio sin dependencia, cada pieza FDI es un `button` (`aria-pressed`, `aria-label` con pieza y hallazgos, flechas dentro de la arcada), color siempre con abreviatura y leyenda textual, «Sin evaluar» en gris punteado, temporal (T) y permanente (P) distinguibles en mixta, y **tabla equivalente obligatoria**. Selector de versión, badge Borrador/Confirmada con texto, acciones desde `allowed_actions`, diálogos de confirmar y corregir con motivo. Véase `DDR-registrar-diagnostico-odontograma-inicial-pantalla-odontograma.md`.

- Contabilidad (`adminOnly`, módulo `accounting`) tiene cinco submenús; el último en llegar es el submenú **Flujo de dinero** (`/pocketbiz/accounting/cash-flow`, CONT-14: resumen en `card`, tabla por cuenta seleccionable y «Lista de solo lectura con filtros» de movimientos con enlace al asiento; se abre desde «Ver por cuenta» de la tarjeta de Reportes con `date_from`/`date_to`; ver `DDR-consultar-flujo-dinero-contabilidad-pagina-flujo-de-dinero`) a los cuatro existentes: **Cuentas** (`/pocketbiz/accounting/accounts`, sin `moduleGuard`; lista de cuentas de «Configuración con listados en pestañas y diálogo»), **Movimientos** (`/accounting/journal`, `/new` y `/:id`, CONT-11: «Lista de solo lectura con filtros», formulario «de un solo paso con totales calculados» y detalle con «Diálogo de acción irreversible con motivo»; ver `DDR-asientos-manuales-navegacion-contable-pantallas`), **Saldos** (`/accounting/balances`, «Próximamente» hasta CONT-04/05) y **Configuración** (`/accounting/settings`: pestañas Clasificaciones contables y Períodos fiscales, sin `moduleGuard`). Métodos de pago, Egresos, Corte y cobertura y las clasificaciones de ingreso/egreso viven en `/accounting/settings/legacy` (enlace «Otras configuraciones»); «Entradas» (`/accounting/entries`, PB-ACC-002, ver `DDR-libro-entradas-filtros-totales-pantallas-entradas`) y «Regularizar pagos históricos» (`/accounting/regularization`, PB-ACC-004, variante «de operación con previsualización obligatoria») siguen disponibles hasta CONT-12/13: Entradas se enlaza desde Movimientos y Regularizar desde Configuración.
- Gastos (`/expenses`, `/expenses/categories`) suma «Configuración» (`/pocketbiz/expenses/settings`, CONT-12): una sola `card` con el panel «de cuentas por evento». Ventas, Compras e Inventario muestran el mismo panel en la pestaña «Asientos automáticos» de su «Configuración» (`module-settings`). Ver `DDR-configurar-asientos-automaticos-modulo-panel-cuentas-por-evento`.
- Submenú de Ventas: «Pedidos» (`/sales/orders`), «Importar ventas» (`/pocketbiz/sales/import`, `adminOnly`, módulo `sales`; asistente de 4 pasos «de operación con previsualización obligatoria», con historial en `/import/history` y detalle `/import/history/:id`; ver `DDR-cargar-ventas-desde-archivo-asistente-de-importacion`) y «Configuración» (`/sales/settings`).
- Submenú de Compras: «Inicio» (`/purchases`, «Próximamente»), «Proveedores» (`/purchases/suppliers`, lista, `/new`, `/:id/edit` y detalle `/:id`, PB-COM-001; plantillas Lista, Formulario y Detalle de clientes, con «Ver compras» hacia `/purchases?supplierId=<id>`) y «Configuración» (`/purchases/settings`). Ver `DDR-gestionar-proveedores-pantallas-proveedores`.
- Producción (módulo `production`) → Recetas (`/pocketbiz/production/recipes`, `/new`, `/:id`, `/:id/edit`, DORE-PROD-001): plantillas Lista, Formulario con líneas de un solo paso (producto resultante, rendimiento con su unidad base de solo lectura, ingredientes con unidad derivada del producto) y Detalle con tabla de ingredientes; aviso `alert-warning` si un producto de la receta está inactivo. Ver `DDR-gestionar-recetas-produccion-pantallas-recetas`.
- Submenú de Inventario: «Inicio», «Almacenes y unidades» (`/inventory/configuration`), «Existencias» (`/inventory/stock`, con detalle `/inventory/stock/:productId/:warehouseId`, PB-INV-005), «Movimientos» (`/inventory/movements`, solo lectura, PB-INV-004), «Ajustes de existencias» (`/inventory/adjustments`, lista, `/new` y detalle de solo lectura, PB-INV-006) y «Ajustes» (`/inventory/settings`, PB-CFG-001). El formulario de ajuste sigue el patrón «formulario con revisión y confirmación de envío único» con la variante de reconfirmación: si el saldo cambió (409 `balance_changed`) vuelve al resumen con el saldo nuevo y la acción de confirmar queda explícita.

- Sidebar: logo según estado (expandido/contraído), avatar con iniciales, nombre y apellido, nombre de la empresa. Ítems principales: Dashboard, Catálogo (Producto), Cliente, Pedidos, Gastos (Gastos, Categorías), Reportes (textos en `assets/i18n/es.json`).
- Header: solo el menú de usuario (nombre, empresa y cerrar sesión). Sin búsqueda, mensajes ni notificaciones.
- El menú es dinámico: cada ítem de `assets/data/routes.json` puede llevar `module` y solo se muestra si la empresa tiene ese módulo habilitado (Dashboard y Reportes → `reporting`). Ventas, Compras e Inventario son submenús con su «Configuración» (`/sales/settings`, `/purchases/settings`, `/inventory/settings`). Al final hay «Configuración › Módulos» (`/settings/modules`, con pestañas General e Historial, pantalla de lista con tabla Bootstrap simple y diálogo de confirmación) y, si están habilitados, «Compras» e «Inventario» (pantalla «Próximamente»).
- **Orden del menú por tipo de empresa** (`DDR-menu-por-tipo-de-empresa-selector-y-menu`): cada ítem de primer nivel de `routes.json` lleva un `id` y `layout/sidebar/menu-layout.ts` (`arrangeRoutes`, aplicado después del filtro por módulos y rol) lo ordena según `user.company.type`: Compraventa (Inicio, Catálogo, Clientes, Ventas, Compras, Inventario, Contabilidad, Gastos, Reportes), Servicios (Inicio, Catálogo, Clientes, Cotizaciones, Cobros, Agenda, Personal, Contabilidad, Gastos, Reportes) y Odontología (como Servicios, con Odontología en lugar de Cotizaciones, que pasa a ser su subítem «Presupuestos» tras «Pacientes»; si Odontología no está habilitada, Cotizaciones queda como ítem propio). Lo que el diseño no nombra va antes de Ajustes, que siempre es el último. Con tipo `general`, ausente o desconocido el orden es el de `routes.json`. El signup suma el campo `Tipo de empresa` (`form-select` obligatorio con ayuda variable) tras el nombre de la empresa.
- Un módulo deshabilitado (URL guardada o 403 `module_disabled` de la API) lleva a `/module-disabled`: pantalla simple «Módulo no habilitado» con «Volver al inicio» (DDR-bloquear-api-modulos-deshabilitados-pantalla-no-habilitado).
- Rutas por módulo: `catalog/products`, `customers`, `sales/orders`, `expenses`, `reports`; cada una con `''`, `new`, `:id`, `:id/edit`.

## 7. Accesibilidad mínima

- Todo `input` con `label` (`for`/`id`) o `aria-label`.
- Botones de solo icono: `title` y `aria-label`.
- Iconos decorativos: `aria-hidden="true"`.
- Foco visible; navegación por teclado en formularios y diálogos.
- Contraste mínimo 4,5:1 para texto normal; ver nota del primario en la sección 2.

## 8. Checklist para `delivery-publish`

Una pantalla nueva o modificada pasa si:

- [ ] Sigue la plantilla de su tipo (sección 5): breadcrumb, `.card`, mismos bloques y orden.
- [ ] No introduce HEX, fuentes ni tamaños propios; usa clases/variables existentes.
- [ ] Usa `money`, `app-user-avatar`, badges y botones de tabla compartidos en lugar de copias.
- [ ] Cubre los estados de la sección 4.
- [ ] Cumple la accesibilidad mínima (sección 7).
- [ ] Se ve bien en móvil (≈390 px) y en escritorio (≈1440 px), en tema claro y oscuro.
- [ ] Textos en español, moneda "Bs", fechas `dd/MM/yyyy HH:mm`.

## 9. Bloque para prompts de Stitch (flujo UX/UI opcional)

> Panel administrativo de pequeño negocio, marca PocketBiz. Color primario #1677FF, éxito #54ca68, advertencia #ffa426, peligro #fc544b, fondo #f6f6f6, tarjetas blancas, tema oscuro con fondo #191d21. Tipografía Inter. Bootstrap 5, tarjetas con título, tablas con badges de estado outline, botones de acción circulares en tabla (ver azul, editar amarillo, desactivar rojo). Textos en español, moneda Bs. Escritorio 1440 px y móvil 390 px.

## 10. Deuda visual conocida

- La plantilla conserva pantallas demo (calendario, tablas avanzadas, etc.) con la marca y el estilo originales; no son parte del producto.
- Los skins alternativos del panel de configuración conservan sus propios colores y pueden alejarse de la paleta de marca.
- Hay textos de la plantilla Oreva sin traducir fuera de las pantallas del producto (por ejemplo "Welcome to Oreva" en el header).
- `features/agenda` (`agenda.component.scss`, `pages/appointment-detail.component.scss`) repite tres HEX del tema oscuro (`#16192a`, `#96a2b4`, `#fff`) para sus `<dialog>` nativos, con comentario a `skins/_dark.scss`; importar ese archivo emitiría sus reglas globales en cada componente. Pendiente: extraer las variables a un parcial compartido.
- Algunos HEX de las acciones de tabla están escritos a mano en `_table-actions.scss`; deberían apuntar a variables.
