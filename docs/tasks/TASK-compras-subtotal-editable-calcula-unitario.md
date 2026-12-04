# TASK-compras-subtotal-editable-calcula-unitario: Subtotal editable en compras que calcula el precio unitario

**Etapa actual:** PUBLISH
**Veredicto de complejidad:** NEEDS_PLAN
**Diseño requerido:** NO
**Rama:** task/TASK-compras-subtotal-editable-calcula-unitario
**Pull Request:** https://github.com/rolion/dore-mini-erp/pull/146

## Historial de transiciones
| Fecha (UTC) | Transición | Motivo | Origen |
|---|---|---|---|
| 2026-11-28 | (nuevo) → INVESTIGATION | Task creado | delivery-start |
| 2026-11-28 | INVESTIGATION → PLANNING | NEEDS_PLAN; sin diseño nuevo; decisión de redondeo resuelta por el usuario (4 decimales) | delivery-start |
| 2026-11-28 | PLANNING → ENGINEERING | Specification READY; PLAN v1 | delivery-start |
| 2026-11-28 | ENGINEERING → REVIEW | Implementación y pruebas escritas | delivery-build |
| 2026-11-28 | REVIEW → PUBLISH | Quality Gate ciclo 1: PASS condicionado (sin PostgreSQL ni revisión visual; REV-01 Medium y REV-02 Low abiertos) | delivery-publish |
| 2026-12-01 | PUBLISH → ENGINEERING → REVIEW | Merge con `main`; corrección de REV-01 por petición del usuario; se repite el Quality Gate | delivery-build |
| 2026-12-01 | REVIEW → PUBLISH | Quality Gate ciclo 2: PASS (REV-01 cerrado; REV-02 Low y REV-03 Low abiertos) | delivery-publish |
| 2026-12-03 | PUBLISH → ENGINEERING → REVIEW | Merge con `main`; corrección de REV-02 y REV-03 por petición del usuario; se repite el Quality Gate | delivery-build |
| 2026-12-03 | REVIEW → PUBLISH | Quality Gate ciclo 3: PASS (REV-01..03 cerrados; REV-04 Low SPECIFICATION abierto) | delivery-publish |
| 2026-12-03 | PUBLISH → PLANNING → ENGINEERING → REVIEW | REV-04: el usuario aprueba vaciar el campo calculado con cantidad inválida; PLAN v2 ([Specification] AC-05) e implementación; se repite el Quality Gate | delivery-start / delivery-build |
| 2026-12-03 | REVIEW → PUBLISH | Quality Gate ciclo 4: PASS (REV-01..04 cerrados; REV-05 Low abierto) | delivery-publish |
| 2026-12-03 | PUBLISH → ENGINEERING → REVIEW | Corrección de REV-05 por petición del usuario (tope por línea, sin control del total); se repite el Quality Gate | delivery-build |
| 2026-12-03 | REVIEW → PUBLISH | Quality Gate ciclo 5: PASS (REV-01..05 cerrados; REV-06 Low abierto) | delivery-publish |
| 2026-12-03 | PUBLISH → ENGINEERING → REVIEW | Corrección de REV-06 por petición del usuario; se repite el Quality Gate | delivery-build |
| 2026-12-03 | REVIEW → PUBLISH | Quality Gate ciclo 6: PASS (REV-01..06 cerrados; sin hallazgos nuevos) | delivery-publish |

## Investigación

### Requerimiento
En Compras → Nueva compra, la columna «Subtotal» de cada línea es solo lectura. Muchas veces se compra por cantidad y solo se conoce el precio final (5 kg de azúcar, Bs 80) y hay que calcular a mano el unitario. El subtotal debe poder escribirse:
- cantidad + subtotal → calcula precio unitario;
- cantidad + precio unitario → calcula subtotal;
- solo cantidad → no actualiza nada.

Aclaración del usuario (pregunta de redondeo): **guardar más decimales** en el precio unitario para que el subtotal escrito se conserve exacto (p. ej. 3 kg por Bs 100 → 33.3333).

### Hechos encontrados
- `frontend/panel_admin/src/app/features/purchases/pages/purchase-form/purchase-form.component.html:140` — el subtotal es texto (`subtotal(line) | money`), no un input.
- `purchase-form.component.ts:76-80,181-192` — cada línea tiene solo `product`, `quantity`, `unitPrice`; `:213-216` subtotal informativo.
- `purchase-form.component.ts:286-296` — el payload a la API envía `quantity` y `unitPrice`; el subtotal nunca se envía.
- `services/purchase-amounts.ts:7-9,26-33,58-60` — `PRICE_SCALE = 2`; subtotal = cantidad × precio redondeado a centavos con `bigint`; `isValidPrice` admite hasta 2 decimales.
- `backend/modules/purchases/domain/purchase.py:99-112` — `validate_unit_price` usa `parse_money` (2 decimales, rechaza más: `:40` mensaje «máximo 2 decimales»); `compute_subtotal` = cantidad × precio redondeado a 2 decimales (ROUND_HALF_UP).
- `backend/modules/purchases/infrastructure/django/models.py:78` — `unit_price` `DecimalField(max_digits=12, decimal_places=2)`; última migración `0011_backfill_purchase_numbers.py`.
- `backend/modules/purchases/api/purchase_serializers.py:45-46,83` — `money()` formatea con 2 decimales y se usa para `unit_price` en la respuesta.
- `backend/modules/purchases/application/receipt_commands.py:130-136` — al recibir, el precio unitario de la compra pasa como `unit_costs` a inventario/costing; `costing` ya guarda `unit_cost` con 6 decimales (`costing/infrastructure/django/models.py:30`) y promedia con `UNIT_COST_STEP` (`costing/domain/cost.py:32`). Un unitario de 4 decimales es compatible.
- El subtotal y total se derivan siempre en el servidor (`purchase.py:142,260`); el contrato API no lleva subtotal de entrada.

### Hipótesis / supuestos no confirmados
- H-01 Se escoge **4 decimales** para el precio unitario (suficiente para 3 kg por Bs 100 → 33.3333; el error de subtotal es ≤ cantidad × 0.00005 y se redondea al centavo).
- H-02 Cuando los tres campos tienen valor, el último campo editado entre precio y subtotal es el «ancla»: al cambiar la cantidad se recalcula el otro (por defecto el ancla es el precio unitario).
- H-03 Con precios de 4 decimales y cantidades muy grandes, el subtotal que ve la persona puede diferir en algún centavo del recalculado por el servidor; tras guardar manda el valor del servidor.

### Módulos y dependencias relacionadas
`purchases` (dominio, API, migración, frontend). `costing`/`inventory` solo leen el precio unitario (sin cambios).

### Implementaciones similares existentes
Cálculo con `bigint` en `purchase-amounts.ts`; formularios con líneas en `features/inventory/pages/stock-opening`.

### Comportamiento actual
Subtotal informativo derivado de cantidad × unitario; unitario solo con 2 decimales.

### Restricciones
Dinero en `Decimal`/`bigint`, nunca `float`; no editar migraciones aplicadas (nueva migración); i18n es/en/pt con las mismas claves.

### Riesgos identificados
- Ampliar `unit_price` afecta compras ya guardadas (se conservan; 2 decimales caben en 4) y la salida de API (`unit_price` pasará a 4 decimales: cambio de formato, ver PLAN).
- Cualquier lector del unitario que asuma 2 decimales (frontend de detalle/recepciones) → verificar.

### Veredicto de complejidad
**NEEDS_PLAN** — cambio acotado a un bounded context sin decisión arquitectónica nueva, aunque toca un cálculo de dinero, una migración de ampliación de columna y el contrato de formato de `unit_price`.

### Diseño requerido
**NO** — no hay pantallas nuevas: el subtotal de la fila existente pasa a ser un campo de entrada con el mismo estilo que cantidad y precio.

## Diseño
No aplica.

## Arquitectura
No aplica según veredicto.

## Plan
docs/plans/PLAN-2026-11-28-compras-subtotal-editable-calcula-unitario.md (v2, COMPLETO)

## Implementación
- **Backend (AC-06, INV-01, API-01/02):** `validate_unit_price` propio con hasta 4 decimales (`purchase.py`), `unit_price` `decimal(14,4)` + migración `0012_unit_price_four_decimals` (escrita a mano: el worktree no tiene `.env`; `makemigrations --check` confirma que coincide con los modelos), salida de `unit_price` con 4 decimales en el serializer. `shared/domain/money.py` no se toca.
- **Frontend (AC-01..05, 07, INV-03, UI-01/02):** `purchase-amounts.ts` (`PRICE_SCALE=4`, `unitPriceFromSubtotal`, `isValidSubtotal`); control `subtotal` por línea con ancla (último campo editado) en `purchase-form.component.ts`; la celda Subtotal pasa a input con error en línea; claves i18n es/en/pt; el subtotal no se envía a la API.
- **Desviación del plan:** se añadió `trimUnitPrice` en `purchases-api.service.ts` para mostrar `10.00` en vez de `10.0000` en detalle y edición (API-02); no cambia el contrato.
- **Pruebas:** dominio y API (pytest/Django) y frontend (266 specs de purchases OK, `npm run lint` y `i18n:check` OK). Las pruebas de API de purchases requieren PostgreSQL, que no hay en este entorno: **no se ejecutaron** localmente; solo las de dominio y `makemigrations --check`.
- **Deuda / pendiente:** correr `python manage.py test modules.purchases` con PostgreSQL en el Quality Gate. Pantalla de referencia: la misma del formulario existente («Formulario con líneas»); sin componentes compartidos nuevos.

## Review
**PASS condicionado.** Frontend: 266 specs de purchases, `npm run lint`, `i18n:check` y `npm run build` OK. Backend: 27 tests de dominio y `makemigrations --check` OK; ruff/flake8 sin avisos nuevos. **No realizado:** pruebas de API de purchases (sin PostgreSQL ni Docker), `npm audit`, revisión visual.
- REV-2026-11-28-compras-subtotal-editable-calcula-unitario-01 (Medium, IMPLEMENTATION): resultado fuera de rango no se marca inválido; el precio conserva el valor anterior.
- REV-2026-11-28-compras-subtotal-editable-calcula-unitario-02 (Low, IMPLEMENTATION): con precio inválido el subtotal conserva el valor previo en vez de vaciarse.
Ninguno es Critical/High; quedan abiertos como limitaciones conocidas.

**Ciclo 2 (2026-12-01): PASS.** Tras fusionar `main` y corregir REV-01 (`deriveUnitPrice`): `modules.purchases` 434 OK con PostgreSQL; frontend purchases 267 OK; lint, `i18n:check`, build, `makemigrations --check` y bandit OK; ruff/flake8 sin avisos nuevos. Suite completa de backend: 2660 tests con 45 errores de infraestructura (TransactionTestCase/concurrencia en `receivables` y `sales`) causados por un `worktree.sh setup` del propio revisor que corrió a la vez y contaminó la BD de pruebas; re-ejecutados solos, `receivables` (73) y `sales` (485) pasan, y en el ciclo 1 la suite completa dio 2638 OK. `npm audit`: 8 vulnerabilidades preexistentes (el diff no toca dependencias). Prueba manual en la app real en escritorio claro: correcta, incluido REV-01. **No verificado:** móvil (≈390 px), tema oscuro, suite completa de frontend.
- REV-01 cerrado.
- REV-02 (Low) sigue abierto a propósito.
- REV-2026-12-01-compras-subtotal-editable-calcula-unitario-03 (Low, nuevo): tras un overflow, si la entrada pasa a inválida se muestra un mensaje de overflow obsoleto; cosmético, el guardado sigue bloqueado.

**Ciclo 3 (2026-12-03): PASS.** Con `main` fusionada y la corrección de REV-02/REV-03: backend `modules.purchases` 434 OK y **suite completa 2692 OK** (PostgreSQL, en serie, tras `worktree.sh setup`); `makemigrations --check`, ruff/flake8 (sin avisos nuevos) y bandit OK. Frontend purchases 269 OK; lint, `i18n:check` y build OK. `npm audit`: 9 vulnerabilidades preexistentes (el diff no toca dependencias). **No verificado:** revisión visual en navegador (móvil y tema oscuro; requiere sesión en la app local) y suite completa de frontend.
- REV-01, REV-02 y REV-03 cerrados.
- REV-2026-12-03-compras-subtotal-editable-calcula-unitario-04 (Low, SPECIFICATION, nuevo): con la cantidad inválida, el campo calculado conserva el importe anterior; decidir si se vacía o se documenta (requiere aprobación del usuario).

**Ciclo 4 (2026-12-03): PASS** sobre PLAN v2. Backend `modules.purchases` 434 OK (PostgreSQL) y `makemigrations --check` OK (el backend no cambió; la suite completa dio 2692 OK en el ciclo 3); ruff/flake8 sin avisos nuevos; bandit OK. Frontend purchases 272 OK; lint, `i18n:check` y build OK. `npm audit`: 9 vulnerabilidades preexistentes. **No verificado:** revisión visual en navegador (móvil y tema oscuro) y suite completa de frontend.
- REV-01..REV-04 cerrados.
- REV-2026-12-03-compras-subtotal-editable-calcula-unitario-05 (Low, nuevo): un subtotal calculado desde el precio que supera el máximo no se marca inválido en el formulario; el servidor lo rechaza con 400 y ya ocurría en `main`.

**Ciclo 5 (2026-12-03): PASS.** Tras REV-05 (tope por línea): backend `modules.purchases` 434 OK (PostgreSQL) y `makemigrations --check` OK (backend sin cambios; suite completa 2692 OK en el ciclo 3); ruff/flake8 sin avisos nuevos; bandit OK. Frontend purchases 276 OK; lint, `i18n:check` (paridad es/en/pt) y build OK; frontera 9999999999.99/10000000000.00 comprobada contra `Decimal` del servidor. `npm audit`: 9 vulnerabilidades preexistentes. **No verificado:** revisión visual en navegador y suites completas de frontend.
- REV-01..REV-05 cerrados.
- REV-2026-12-03-compras-subtotal-editable-calcula-unitario-06 (Low, nuevo): un subtotal escrito en el máximo con cantidades ≥ 100 puede dar un precio cuyo subtotal recalculado por el servidor lo supera; el servidor responde 400. Nota: el precio escrito no tiene tope en el frontend (ya ocurría en `main`).

**Ciclo 6 (2026-12-03): PASS, sin hallazgos nuevos.** Tras REV-06: backend `modules.purchases` 434 OK (PostgreSQL) y `makemigrations --check` OK (backend sin cambios; suite completa 2692 OK en el ciclo 3); ruff/flake8 sin avisos nuevos; bandit OK. Frontend purchases 277 OK; lint, `i18n:check` y build OK. Barrido independiente de 2 708 865 combinaciones cantidad/subtotal contra `Decimal` con la regla del servidor: 0 casos aceptados por el formulario y rechazados por el servidor, y 0 al revés. `npm audit`: 9 vulnerabilidades preexistentes. **No verificado:** revisión visual en navegador (móvil y tema oscuro) y suites completas de frontend.
- REV-01..REV-06 cerrados.
- Observación sin REV: en el caso de REV-06 se reutiliza el aviso «El precio calculado excede el máximo permitido», aunque lo que excede es el subtotal recalculado; el guardado queda bloqueado igual.

**Revisión visual (2026-12-03, a petición del usuario):** app del worktree (backend 127.0.0.1:8003, frontend 4203) con un usuario de prueba creado solo en la base local del worktree; formulario «Nueva compra» con una línea derivando el precio (3 × Bs 100 → 33.3333) y otra con el subtotal fuera de rango (2 × 9999999999.99).
- **Móvil 390 px, claro y oscuro:** correcto. La tabla de líneas se desplaza en horizontal dentro de `.table-responsive` (patrón existente); el input Subtotal mantiene ancho, alineación a la derecha, aviso de error en rojo legible y el botón Guardar deshabilitado.
- **Escritorio (≈1024 px), oscuro:** correcto; los tres campos de la línea comparten estilo y el aviso se lee.
- **Preexistente, no atribuible a este cambio:** en móvil la barra superior de la plantilla desborda el ancho de página (841 px en 390); en tema oscuro el borde rojo de `.is-invalid` no se aplica a ningún input (también le pasa a Cantidad) y el enlace «+ Agregar línea» tiene poco contraste.

## Publicación
PR #146 listo para aprobación humana (no se mergea). Tarea con migración de base de datos (ampliar `unit_price` a 4 decimales); no hay ADR.
