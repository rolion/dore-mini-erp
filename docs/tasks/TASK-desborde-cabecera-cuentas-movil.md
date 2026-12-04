# TASK-desborde-cabecera-cuentas-movil: desborde horizontal de la cabecera de Cuentas en móvil

**Etapa actual:** PUBLISH
**Veredicto de complejidad:** TRIVIAL_FIX
**Diseño requerido:** NO
**Rama:** `task/TASK-desborde-cabecera-cuentas-movil`
**Pull Request:** https://github.com/rolion/dore-mini-erp/pull/155

## Historial de transiciones
| Fecha (UTC) | Transición | Motivo | Origen |
|---|---|---|---|
| 2026-12-04 | (nuevo) → INVESTIGATION | Task creado | delivery-start |
| 2026-12-04 | INVESTIGATION → ENGINEERING | TRIVIAL_FIX: ajuste de estilos en un archivo, sin lógica | delivery-start |
| 2026-12-04 | ENGINEERING → REVIEW | Ajuste implementado y medido en navegador | delivery-build |
| 2026-12-04 | REVIEW → PUBLISH | Quality Gate PASS sin hallazgos | delivery-publish |

## Investigación

### Requerimiento
En `/es/pocketbiz/accounting/accounts` a 390 px de ancho, `document.documentElement.scrollWidth` da 401: 11 px de scroll horizontal, igual en `main`. Detectado en las pruebas visuales del PR #154 (TASK-ajustes-visuales-tema-oscuro-movil), independiente de la tabla. Terminado: `scrollWidth` = 390 a 390 px en las pantallas afectadas, tema claro y oscuro, sin cambios a 1440 px; estilos de la plantilla y `docs/design/design-system.md`, sin HEX sueltos.

### Hechos encontrados
- `frontend/panel_admin/src/app/features/accounting/components/accounts-tab/accounts-tab.component.html:7-24` — `div.header-buttons-left` contiene un `div.d-flex.align-items-center.gap-2.ms-3` (sin wrap) con dos `select.w-auto` (clasificación, estado) y el botón «Nueva cuenta».
- `frontend/panel_admin/src/assets/scss/override/_table.scss:252-256` — `.ngxTableHeader` de la plantilla: `display: flex`, alto fijo 70 px.
- `frontend/panel_admin/src/app/features/inventory/components/_inventory-table.scss:47-56` — ya existe un ajuste móvil compartido (`max-width: 767.98px`): la cabecera hace `flex-wrap: wrap` y `height: auto`. Lo usan, entre otras, `accounts-tab`, `classifications-tab` y pantallas de inventario, agenda y odontología.
- Medición a 390 px (worktree, empresa nueva de tipo compraventa): en `accounts` la cabecera pasa a segunda línea, pero `header-buttons-left` (ítem flex con `min-width: auto`) mide lo que su contenido sin wrap: L40–R401 → `scrollWidth` 401. Con «Todas las clasificaciones» en español es el select más ancho; en inglés llega a R343 y en portugués a R386 (dentro del viewport, pero sobre el padding de la tarjeta, cuyo contenido termina en 350).
- Resto de contabilidad a 390 px, `scrollWidth` = 390: `settings` (2 pestañas), `settings/legacy` (4 pestañas, incluida Clasificaciones con filtros), `journal`, `journal/new`, `balances`, `cash-flow`, `income-expense`, `balance-sheet`, `entries`, `regularization`.

### Hipótesis / supuestos no confirmados
- Otras pantallas con `header-buttons-left` y varios filtros fuera de contabilidad podrían desbordar con textos más largos u otros datos; el arreglo en el estilo compartido las cubre igual.

### Módulos y dependencias relacionadas
Solo frontend: estilo compartido `_inventory-table.scss`.

### Comportamiento actual
La fila de filtros y botón no se parte; empuja el documento 11 px a la derecha.

### Restricciones
Sin HEX; solo layout. Escritorio sin cambios (todo dentro de la media query móvil existente).

### Riesgos identificados
El ajuste toca un estilo compartido: en móvil, cualquier cabecera cuya fila de filtros no quepa pasa a dos líneas en vez de desbordar. Donde cabe, no cambia nada.

### Veredicto de complejidad
**TRIVIAL_FIX** — tres declaraciones CSS dentro de la media query móvil ya existente, sin lógica, contrato ni datos.

### Diseño requerido
**NO** — ajuste cosmético de layout responsive siguiendo el patrón ya existente (la cabecera ya hace wrap en móvil).

## Diseño
_No aplica_

## Arquitectura
_No aplica según veredicto_

## Plan
TRIVIAL_FIX: en `_inventory-table.scss`, dentro de `@media (max-width: 767.98px)`, limitar `.ngxTableHeader .header-buttons-left` a `max-width: 100%` / `min-width: 0` y dejar que su fila `.d-flex` haga `flex-wrap: wrap`. Verificación: `scrollWidth` = 390 a 390 px en `accounts` (es/en/pt, claro y oscuro) y en el resto de contabilidad; 1440 px sin cambios en la cabecera.

## Implementación
- `frontend/panel_admin/src/app/features/inventory/components/_inventory-table.scss`: dentro de la media query móvil existente (`max-width: 767.98px`), `.ngxTableHeader .header-buttons-left` con `max-width: 100%` y `min-width: 0`, y su fila `> .d-flex` con `flex-wrap: wrap`. Sin colores ni tamaños nuevos; escritorio no cambia (la regla no aplica ≥ 768 px).
- Sin pruebas nuevas: es layout puro y Karma no mide `scrollWidth` con el CSS global de la plantilla; se verificó en el navegador (ver abajo).
- Medición propia (worktree, empresa compraventa nueva), `scrollWidth` a 390 px, tema claro y oscuro (`body.dark`): `accounts` en es/en/pt = 390 (antes es = 401); `settings` (2 pestañas), `settings/legacy` (4 pestañas), `journal`, `journal/new`, `balances`, `cash-flow`, `income-expense`, `balance-sheet`, `entries`, `regularization` = 390. A 1440 px, la geometría de la cabecera de `accounts` (cabecera, título, filtros, botón) es idéntica antes y después.
- En móvil, la fila de Cuentas queda en dos líneas: «Todas las clasificaciones» arriba; estado y «Nueva cuenta» debajo.
- Desviaciones: ninguna. Fuera de alcance: con el menú lateral abierto en un viewport intermedio (~508 px) el contenido principal se estrecha y un select ancho puede salirse de la tarjeta; es comportamiento de la plantilla con el menú abierto, no de esta cabecera.

## Review
**PASS** (subagente `qa-gate`, 2026-12-04). Sin hallazgos, por eso no hay REV.
- Frontend: `npm test` `TOTAL: 2023 SUCCESS`; `npm run lint` `All files pass linting.`; `npm run build` OK.
- Backend, ruff, flake8 y bandit no aplican: no hay `.py` en el diff.
- `npm audit`: 9 vulnerabilidades anteriores al cambio; el diff no toca `package*.json`.
- Visual a 390 px, claro y oscuro: `scrollWidth` 390 en accounts es/en/pt, settings/legacy e inventory/stock. Prueba causal: al anular la regla nueva vuelve a 401.
- A 1440 px la regla no aplica: la cabecera sigue en una fila de 70 px.
- Observación preexistente, fuera de alcance: en el select «Todas las clasificaciones» el texto llega hasta la flecha (`w-auto` y `padding-right` de la plantilla). Pasa también en escritorio.

## Publicación
PR https://github.com/rolion/dore-mini-erp/pull/155 listo para aprobación humana; no se mergea desde el flujo. Sin cambios sensibles (ni auth, ni base de datos, ni infraestructura).
