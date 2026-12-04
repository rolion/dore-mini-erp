# TASK-ajustes-visuales-tema-oscuro-movil: borde de error y btn-link en tema oscuro, desborde horizontal en móvil

**Etapa actual:** PUBLISH
**Veredicto de complejidad:** NEEDS_PLAN
**Diseño requerido:** NO
**Rama:** `task/TASK-ajustes-visuales-tema-oscuro-movil`
**Pull Request:** https://github.com/rolion/dore-mini-erp/pull/154

## Historial de transiciones
| Fecha (UTC) | Transición | Motivo | Origen |
|---|---|---|---|
| 2026-12-04 | (nuevo) → INVESTIGATION | Task creado | delivery-start |
| 2026-12-04 | INVESTIGATION → PLANNING | Causas reproducidas en el navegador | delivery-start |
| 2026-12-04 | PLANNING → ENGINEERING | Specification READY, PR abierto | delivery-start |
| 2026-12-04 | ENGINEERING → REVIEW | Pasos 1-3 del plan implementados | delivery-build |
| 2026-12-04 | REVIEW → PUBLISH | QA Gate PASS | delivery-publish |

## Investigación

### Requerimiento
Tres detalles visuales de la plantilla Oreva, ya presentes en `main`, vistos en la revisión visual de «Nueva compra» (`/es/pocketbiz/purchases/new`) durante el PR 146:

1. Tema oscuro: `input.form-control.is-invalid` no muestra el borde rojo (queda gris `rgb(151,157,166)`).
2. Tema oscuro: «+ Agregar línea» (`btn btn-link`) casi no se ve; revisar `btn-link` en todo el tema oscuro.
3. Móvil (390 px): `document.documentElement.scrollWidth` = 841 con viewport de 390; se señaló a `UL.navbar-nav.navbar-right` (idioma y avatar).

Terminado: los tres corregidos y comprobados en móvil y escritorio, claro y oscuro, sin regresiones en lista/formulario/detalle de productos. Sin HEX sueltos.

### Hechos encontrados
Reproducido en el worktree (backend 8008, frontend 4208), tema oscuro activado desde `app-right-sidebar` (clases de `body`: `dark dark-sidebar theme-black`, `right-sidebar.component.ts:170-172`).

- **(1)** `frontend/panel_admin/src/assets/scss/skins/_dark.scss:309-313` — `.dark .form-control { border-color: #979da6 }` tiene la misma especificidad (0,2,0) que `.form-control.is-invalid` de Bootstrap y se carga después (`style.scss:130`), así que gana. Además `.dark input.form-control:focus` (`_dark.scss:741-747`, especificidad 0,3,1) tapa también el borde de error con foco. Mismo patrón en `.dark .form-select` (`_dark.scss:756-760`). Reglas que aplican al input medidas con `document.styleSheets`: `.form-control.is-invalid => var(--bs-form-invalid-border-color)`, `.dark .form-control => rgb(151,157,166)`.
- **(2)** `frontend/panel_admin/src/assets/scss/skins/_black.scss:3` y `:104-112` — el modo oscuro pone el skin `theme-black`, cuyo `$color-primary` es `#252525`; `.theme-black .btn-link { color: $color-primary }` deja el enlace gris casi negro sobre la tarjeta `$color-dark-primary` (`#16192a`, `_dark-tokens.scss:2`): contraste ≈1,1:1. Afecta a todo `btn-link` fuera de `.accordion .card-header` y `.ngb-tp-input-container`, que ya tienen regla propia en `_dark.scss:1000-1019`. Hay 38 usos de `btn-link` en plantillas de `src/app`.
- **(3)** La barra superior **no** es la causa: sin la tabla de líneas el ancho vuelve a 390. El culpable es `<th scope="col"><span class="visually-hidden">Quitar</span></th>` dentro de `.table-responsive`: `.visually-hidden` es `position: absolute`, su bloque contenedor es `.card` (la `.table-responsive` es `position: static`), así que escapa del recorte de `overflow-x: auto`, se coloca a 841 px y ensancha el *layout viewport*; la `navbar` es `position: fixed; left:0; right:0` y por eso se estira a 841 y parecía la culpable. Con `position: relative` en `.table-responsive` (probado en vivo) `scrollWidth` = `innerWidth` = 390.
- El patrón `visually-hidden` dentro de `.table-responsive` se repite en al menos 10 plantillas (contabilidad, clientes, …), así que el arreglo en `override/_table.scss` corrige todas.
- `_variable.scss` expone `color_lighten(primary, …)`, ya usado por el foco de formularios (`_mixin.scss:146-149`). Bootstrap 5.3.8 expone `--bs-form-invalid-border-color` / `--bs-form-valid-border-color`.

### Hipótesis / supuestos no confirmados
- `.invalid-feedback` en oscuro usa `--bs-form-invalid-color` (`#dc3545`) sobre `#16192a` (≈3,9:1, bajo 4,5:1 para texto pequeño). No pedido; se deja como limitación conocida.

### Módulos y dependencias relacionadas
Solo estilos globales de `frontend/panel_admin/src/assets/scss/` (`skins/_dark.scss`, `override/_table.scss`). Sin backend ni componentes.

### Comportamiento actual
Ver Hechos encontrados.

### Restricciones
Sin HEX nuevos (variables de `_variable.scss`, `_dark-tokens.scss` o variables CSS de Bootstrap). Checklist de `docs/design/design-system.md:268` (móvil ≈390 px y escritorio, claro y oscuro).

### Riesgos identificados
- `position: relative` en `.table-responsive` cambia el bloque contenedor de cualquier hijo absoluto: los desplegables dentro de tablas ya se recortaban por el `overflow`, así que no cambia lo visible; se revisa la lista de productos.
- Una regla global de `btn-link` en oscuro cambia su color en todas las pantallas (intencional).

### Veredicto de complejidad
**NEEDS_PLAN** — tres cambios de estilos globales en dos archivos SCSS, sin lógica, contrato ni datos, pero con impacto visual en todas las pantallas.

### Diseño requerido
**NO** — restituye el comportamiento esperado del sistema de diseño (borde de error rojo, enlaces legibles, sin scroll horizontal); no hay pantallas ni patrones nuevos.

## Diseño
_No aplica_

## Arquitectura
_No aplica según veredicto_

## Plan
[PLAN-2026-12-04-ajustes-visuales-tema-oscuro-movil.md](../plans/PLAN-2026-12-04-ajustes-visuales-tema-oscuro-movil.md) (v1, COMPACTO).

## Implementación
- `skins/_dark.scss` (AC-01): bajo `.dark`, bucle `@each` para `invalid`/`valid` que devuelve `border-color: var(--bs-form-<estado>-border-color)` a `.form-control`/`.form-select` con `.is-<estado>` o `:<estado>` bajo `.was-validated`, también en `:focus` (especificidad 0,4,0, supera a `.dark input.form-control:focus`).
- `skins/_dark.scss` (AC-02): `.dark .btn-link` con `variable.color_lighten(primary, 10%)` y hover/foco con `color_lighten(primary, 20%)`; se añade `@use '../variable'`. Las reglas propias de `.accordion .card-header` y `.ngb-tp-input-container` siguen ganando por especificidad.
- `override/_table.scss` (AC-03): `.table-responsive { position: relative; }`, con comentario del motivo.
- Sin HEX nuevos; sin desviaciones respecto al plan.
- Comprobación propia en el navegador del worktree (no es el Quality Gate): «Nueva compra» a 390 px oscuro: bordes inválidos `rgb(220,53,69)` con y sin foco, «+ Agregar línea» `rgb(73,149,255)` (5,82:1 sobre `rgb(22,25,42)`), `scrollWidth` 390 = viewport. En claro el enlace sigue `rgb(22,119,255)`. Lista, formulario y detalle de productos sin scroll horizontal a 390 y 1440 px, claro y oscuro. `npm run build` y `npm run lint` sin errores.
- Deuda técnica observada (fuera de alcance): `.invalid-feedback` en oscuro ≈3,9:1; `btn-link` en claro con el primario de la plantilla da ≈4,1:1 sobre blanco (preexistente, no cambia).

## Review
**PASS** (QA Gate aislado, 2026-12-04). Tests frontend `TOTAL: 2001 SUCCESS`; `npm run lint` sin avisos; `npm run build` exit 0 (solo avisos previos); `npm run i18n:check` 0 faltantes; `npm audit --omit=dev` 0 vulnerabilidades. AC-01…AC-04 medidos en el navegador a 390 y 1440 px, claro y oscuro. Backend no aplica. Hallazgo informativo Low, fuera de alcance: [REV-2026-12-04-ajustes-visuales-tema-oscuro-movil-01](../reviews/REV-2026-12-04-ajustes-visuales-tema-oscuro-movil-01.md). No verificado en pantalla: estado `.is-valid`/`.was-validated` (solo en el CSS compilado), pantallas de odontología e importación.

## Publicación
PR #154 listo para aprobación humana. Sin cambios sensibles (sin ADR, auth, base de datos ni infraestructura).
