# PLAN-2026-12-04-ajustes-visuales-tema-oscuro-movil (v1)

**Task:** TASK-ajustes-visuales-tema-oscuro-movil · **Modo:** COMPACTO · **Specification readiness:** READY
**DDRs / ADRs:** Ninguno

## Objective
Corregir tres defectos globales de la plantilla: borde de error invisible y `btn-link` ilegible en tema oscuro, y desborde horizontal en móvil causado por textos `visually-hidden` dentro de `.table-responsive`.

# Specification
- **Expected behavior:**
  - En tema oscuro, un campo `.form-control`/`.form-select` inválido (`.is-invalid` o `:invalid` bajo `.was-validated`) muestra el mismo borde de error que en claro, también con foco; lo mismo para el estado válido.
  - En tema oscuro, todo `btn-link` sin regla propia se lee sobre la tarjeta oscura con contraste ≥ 4,5:1, en reposo, hover y foco.
  - A 390 px ninguna pantalla con tabla en `.table-responsive` genera scroll horizontal de página por elementos `position: absolute` dentro de la tabla.
- **Acceptance criteria:**
  - AC-01: en «Nueva compra», tema oscuro, Cantidad/Subtotal inválidos muestran borde `--bs-form-invalid-border-color` (con y sin foco).
  - AC-02: en tema oscuro, «+ Agregar línea» tiene contraste ≥ 4,5:1 sobre `$color-dark-primary`; en claro no cambia.
  - AC-03: en «Nueva compra» a 390 px, `document.documentElement.scrollWidth` = 390 y la barra superior entra en el ancho.
  - AC-04: lista, formulario y detalle de productos sin cambios visibles en claro/oscuro, móvil/escritorio.
- **Edge/error cases:** el skin de color del panel (`theme-*`) sigue aplicando a `btn-link` en tema claro.
- **Out of scope:** color del texto `.invalid-feedback` en oscuro; `btn-link` dentro de `.accordion .card-header` y `.ngb-tp-input-container` (ya tienen regla propia); limpiar HEX existentes de `_dark.scss`.

# Test Specification
Estilos globales sin lógica: verificación en el navegador del worktree (medición con `getComputedStyle` y `scrollWidth`, y capturas) para AC-01…AC-04, más `npm run build` y `npm run lint`. Sin pruebas unitarias (Karma no evalúa la hoja global). **E2E: NO** — no hay flujo nuevo.

# Implementation Plan
- **Files affected:** frontend `src/assets/scss/skins/_dark.scss`, `src/assets/scss/override/_table.scss`.
- **Steps:**
  1. `_dark.scss`: `@use '../variable'`; bajo `.dark`, devolver el borde de validación a `.form-control` y `.form-select` (`.is-invalid`, `.was-validated :invalid`, y su `:focus`) con `var(--bs-form-invalid-border-color)`, y lo análogo para el estado válido (AC-01).
  2. `_dark.scss`: `.dark .btn-link` con `variable.color_lighten(primary, 10%)` y hover/foco `variable.color_lighten(primary, 20%)` (AC-02).
  3. `override/_table.scss`: `.table-responsive { position: relative; }` con comentario del motivo (AC-03).
  4. Verificar AC-01…AC-04 en el navegador y correr build y lint.
- **Risks:** ver TASK (bloque contenedor de hijos absolutos en tablas).
