# PLAN-2026-11-27-empacar-bolsas-de-6-venta-detalle (v5)

**Task:** TASK-empacar-bolsas-de-6-venta-detalle · **Modo:** COMPLETO · **Specification readiness:** READY
**DDRs / ADRs:** DDR-empacar-bolsas-de-6-venta-detalle-registrar-empaque · Ninguno

## Changelog
- **v2 — [Specification]** (aprobado por el usuario en el chat): se agrega la **etiqueta (sticker)** como tercer insumo del empaque. Decisiones: 1 por pack (fija), **opcional**, con control de stock, faltantes y costo igual que la bolsa. Nuevos INV-08 y AC-09; API-01/API-02 aditivos (`label_product_id`; `label_product`, `labels_quantity`, `labels_per_pack`); migración aditiva `0006_packing_label`. **[Implementation Plan]**: `Packing.create(label, label_requested)`, `pack_out` con lista de insumos (bolsa y etiqueta), `cost_packing_outputs` con la línea de etiqueta. Además, textos del diálogo más claros (ayuda bajo cada campo) y resumen con etiquetas.
- **v3 — [Specification]** (aprobado por el usuario en el chat): la bolsa es un **rollo** (15 m × 20 cm) y cada pack usa **17 cm**; deja de ser «1 unidad por pack». El producto bolsa se lleva en **metros**; la cantidad de bolsa por pack (`bag_per_pack`, decimal > 0 con hasta 4 decimales, en la unidad del producto bolsa) se **escribe en cada empaque** con **0,17 sugerido**. Bolsas descontadas = `packs × bag_per_pack` (4 decimales). Nuevo INV-09 y AC-10; INV-02 se ajusta; API-01 acepta `bag_per_pack` (opcional, por defecto 1: compatible); API-02 reemplaza `bags_per_pack` por `suggested_bag_per_pack` y agrega `bag_per_pack` por tanda; migración aditiva `0007_packing_bag_per_pack` (default 1 para empaques ya registrados). **[Implementation Plan]**: `parse_bag_per_pack`, campo en el diálogo con unidad del producto y resumen escalado.
- **v4 — [Specification]** (pedido y aprobado por el usuario en el chat; cierra REV-2026-11-28-…-01): (a) botón **«Recalcular costo»** para órdenes con lote cuyo costo (o el de algún empaque) quedó vacío; (b) columnas **Precio unitario** y **Precio parcial** por insumo con el costo de insumos sumado al pie de la tabla de ingredientes; (c) arreglo del selector de producto del formulario de recetas (`null` del typeahead dejaba el spinner colgado). Nuevos INV-10, INV-11, AC-11, AC-12, AC-13, API-03, API-04, UI-04, UI-05. **[Implementation Plan]**: `ProductionOrders.recost/can_recost`, `ProductionOrder.has_lot/record_cost`, `PackingRepository.list/save_cost`, `CostingGateway.ingredient_costs/has_average/is_active`, fachada `costing.services.get_output_costs` y parámetro `already_out` en `cost_receipt` (REV-02). Sin migraciones. Quality Gate ciclo 5: PASS condicionado → REV-01..05 resueltos en esta versión.
- **v5 — [Specification]** (pedido y aprobado por el usuario en el chat): la tabla de ingredientes de la **receta** muestra **Costo unitario** y **Costo parcial** y, al pie, **Costo de insumos** (suma). Nuevo AC-14, API-05 y UI-06; INV-12. **[Implementation Plan]**: `ingredient_cost`, `recipe_cost_lines` y `recipe_cost_total` en el dominio de la receta, `CostingGateway.average_costs`, campos aditivos `unit_cost`/`total_cost` por ingrediente y `cost_total` en `GET /api/recipes/`; `formatUnitCost` compartido. Sin migraciones.
- v1 — versión inicial.

## Objective
Permitir registrar, desde una orden Listo para empacar, tandas de packs de 6 cuñapés: descuenta cuñapés del lote y bolsas, ingresa los packs al inventario con su costo, de forma atómica e idempotente, y muestra el historial y el saldo a granel.

## Context
Fuente: tarjeta DORE-PROD-007; base `produccion` (incluye PROD-004 y PROD-005). Ver TASK.

# Specification

## Domain context
Producción (nueva entidad **Empaque**, dueña de la regla); Inventario (salidas con lote, entrada del pack); Costeo (valoración); Catálogo (productos).

## Ubiquitous language
| Término | Significado | Fuente |
|---|---|---|
| Empaque (tanda) | Registro inmutable de una transformación de N packs | Tarjeta |
| Pack | Producto del catálogo que se vende al detalle; 6 cuñapés por unidad | Tarjeta / usuario |
| Bolsa | Producto del catálogo consumido: 1 por pack | Tarjeta / usuario |
| Granel / saldo a granel | Disponible del lote de la orden en Inventario | ADR lotes |

## Current behavior
La orden `ready_to_pack` no tiene acción de empaque (`production_order.py:256-274`, `order_urls.py:6-12`).

## Expected behavior
En una orden `ready_to_pack`, «Registrar empaque» con N packs, un producto pack y un producto bolsa registra: salida de `6N` cuñapés del lote de la orden, salida de `N` bolsas (stock sin lote), entrada de `N` packs (stock sin lote, disponible para venta) y el costo. Todo o nada. Se puede repetir en varias tandas mientras haya saldo.

## Domain rules / invariantes
- INV-01 Solo se empaca una orden `ready_to_pack` (lote liberado); en otro estado, 409.
- INV-02 Conversión fija: cuñapés = 6 × packs; bolsas = 1 × packs; packs = N (entero 1…99999).
- INV-03 Pack y bolsa: productos de la empresa, activos, que controlan stock, distintos entre sí y distintos del producto a granel de la orden.
- INV-04 Si faltan cuñapés (disponible del lote) o bolsas (stock sin lote en el almacén de la orden), se rechaza listando **todos** los faltantes (producto, requerido, disponible, faltante) y no se escribe nada (ni movimientos, ni costo, ni empaque).
- INV-05 Idempotencia: `request_id` (UUID) único por orden; repetir devuelve el empaque ya registrado sin nuevos movimientos.
- INV-06 Un empaque no se edita ni se elimina (reversa fuera de alcance).
- INV-07 Costo: con Costeo activo y valorizado, costo total = 6N × promedio del cuñapé + N × promedio de la bolsa (vía `cost_outputs`); costo unitario del pack = total ÷ N (6 decimales, mitad hacia arriba), registrado con `cost_receipt`. Sin Costeo o sin costo: el pack entra sin costo y el empaque guarda `cost_total = null`.

- INV-09 Bolsa por pack: `bag_per_pack` (en la unidad del producto bolsa; p. ej. 0.17 m = 17 cm) positivo, hasta 4 decimales, máximo 9999.9999; las bolsas descontadas son `packs × bag_per_pack` redondeadas a 4 decimales y entran en faltantes (INV-04) y costo (INV-07) con esa cantidad. La unidad del producto bolsa debe admitir fracciones (lo valida Inventario). Reemplaza «1 bolsa por pack» de INV-02.
- INV-08 Etiqueta (opcional): si se elige `label_product_id`, es un producto activo que controla stock, distinto del pack, de la bolsa y del granel; se descuentan `1 × packs` etiquetas (stock sin lote, almacén de la orden), entran en el pre-chequeo de faltantes (INV-04) y en el costo (INV-07). Sin etiqueta no se descuenta nada por ese concepto.

- INV-10 Recalcular costo (`POST …/recost/`): solo con lote (`refrigerating` o `ready_to_pack`); valoriza lo consumido al **promedio vigente de hoy** (los eventos de Costeo llevan la fecha del recálculo); registra la entrada del lote en Costeo y luego costea cada empaque que no tenía costo. Es **idempotente** y no toca lo ya costeado. Si el lote no puede valorizarse (Costeo sin habilitar/adoptar o insumo sin promedio) responde 409 `cost_unavailable` y no escribe nada. Un empaque que no puede valorizarse queda sin costo, sin error. Corre en una transacción con la orden bloqueada.
- INV-11 Promedio al recalcular (REV-02): la entrada tardía del lote pondera el promedio del producto a granel con el saldo previo real: saldo actual − cantidad del lote + lo ya empacado de ese lote (`already_out`), no con el saldo posterior a los empaques.

- INV-12 Costo de receta: con Costeo habilitado y valorizado, costo unitario = promedio vigente del ingrediente (por unidad base) y parcial = cantidad × unitario (2 decimales, mitad hacia arriba) para el **rendimiento base** de la receta; si el ingrediente no tiene promedio o la unidad de la línea ya no es la del producto, ese ingrediente queda sin costo; `cost_total` es la suma solo si **todos** tienen costo (si no, `null`). Es una estimación al promedio de hoy, no un costo histórico.

## Acceptance criteria
- AC-01 Con lote liberado de 118 cuñapés y 10 bolsas, empacar 6 packs descuenta 36 del lote (restan 82) y 6 bolsas, e ingresa 6 packs; los tres movimientos referencian el empaque.
- AC-02 Faltan cuñapés o bolsas → 409 `insufficient_stock` con todos los faltantes; los saldos quedan intactos y no se crea empaque.
- AC-03 Repetir la misma solicitud (mismo `request_id`) responde 200 con el mismo empaque y no duplica movimientos ni costo.
- AC-04 Dos tandas distintas (distinto `request_id`) se registran y el detalle muestra ambas con lote de origen, cantidades, usuario, fecha y costo, más el saldo restante a granel.
- AC-05 El costo del pack incorpora cuñapés y bolsas según INV-07; sin costo disponible el empaque se registra con costo vacío.
- AC-06 Orden que no está `ready_to_pack` → 409; orden de otra empresa → 404.
- AC-07 Validación (400 por campo): `packs` no entero/≤0/fuera de rango; `request_id` ausente/no UUID; pack o bolsa inexistente/inactivo/sin stock/repetido/igual al granel.
- AC-08 Detalle de orden: acción «Registrar empaque» (solo `ready_to_pack`), diálogo con resumen y faltantes, sección «Empaques» con saldo y historial; textos en es/en/pt.
- AC-09 Con etiqueta elegida: se descuentan N etiquetas (cuarto movimiento `label`), faltan etiquetas → 409 con todos los faltantes sin escribir nada, el costo del pack las incluye, etiqueta inválida (inexistente/inactiva/sin stock/repetida/igual al granel) → 400 por campo `label_product_id`; sin etiqueta el empaque funciona como antes.
- AC-10 Con un rollo en metros y `bag_per_pack` 0.17, empacar 6 packs descuenta 1.02 m (15 → 13.98), el faltante usa la cantidad escalada y los valores no positivos, con más de 4 decimales o no numéricos → 400 en `bag_per_pack`; sin enviarlo se usa 1 por pack (compatibilidad).

- AC-11 Orden con lote sin costo, Costeo adoptado y con promedio de todos los insumos: `recost` fija el costo del lote (suma de parciales) y el de cada empaque existente; repetir no cambia nada; sin promedio de un insumo → 409 `cost_unavailable` y nada cambia; sin lote o de otra empresa → 409/404; con otro stock previo del granel el promedio resultante usa el saldo previo real (INV-11); si un empaque no se puede valorizar el lote queda costeado y ese empaque sin costo (la UI avisa en vez de mostrar éxito).
- AC-12 El detalle de la orden devuelve por insumo `unit_cost` (6 decimales) y `total_cost` (2) tal como los valorizó Costeo (nulos si no hubo costo); la tabla de ingredientes muestra **Precio unitario** y **Precio parcial** y, al pie, **Costo de insumos** = suma de parciales (= costo del lote); en celular, filas y tarjeta equivalentes.
- AC-13 El selector de producto del formulario de receta no queda en estado «cargando» al limpiar o perder el foco (el término `null` se trata como vacío).

- AC-14 `GET /api/recipes/` y su detalle devuelven `unit_cost`, `total_cost` por ingrediente y `cost_total` (nulos sin Costeo, sin promedio de algún ingrediente o con unidad distinta); la tabla del detalle de receta muestra Costo unitario, Costo parcial y al pie «Costo de insumos» con la nota de que es una estimación al promedio actual (filas y tarjetas equivalentes en celular); la lista no agrega consultas por fila.

## Edge cases / error cases
- EDGE-01 Doble clic: mismo `request_id` (AC-03).
- EDGE-02 Bolsas consumidas por otro documento entre la lectura y la escritura: Inventario revalida bajo su bloqueo y el caso de uso traduce el rechazo a 409 `insufficient_stock` con la transacción revertida.
- EDGE-03 Sin período fiscal abierto u otro `MovementConflict` de Inventario: 409 con `code` y mensaje, nada escrito.
- EDGE-04 Saldo a granel < 6: el backend rechaza con faltante; la UI deshabilita el botón.

## Authorization / permissions
Mismo requisito que el resto de Producción: usuario autenticado con empresa y módulo `production` habilitado (`required_modules`); sin permisos finos nuevos.

## API contract
- API-03 `POST /api/production-orders/<id>/recost/` (sin cuerpo) → 200 con la orden en formato de detalle; 409 `cost_unavailable` (lote no valorizable), 409 de estado (sin lote), 404 otra empresa. Idempotente.
- API-05 `GET /api/recipes/` y `GET /api/recipes/<id>/` agregan (aditivo) `ingredients[].unit_cost` (6 decimales), `ingredients[].total_cost` (2) y `cost_total` (2); todos `null` si no hay costo.
- API-04 `GET /api/production-orders/<id>/` agrega (aditivo, solo en el detalle) `can_recost` (bool) y por insumo `unit_cost`/`total_cost`.
- API-01 `POST /api/production-orders/<id>/pack/` body `{request_id, packs, pack_product_id, bag_product_id}` → 201 (nuevo) o 200 (repetido) con el empaque; 409 `insufficient_stock` (`shortages[]` como en refrigerar), 409 de estado, 409 de Inventario con `code`; 400 por campo.
- API-02 `GET /api/production-orders/<id>/` agrega (aditivo) `packing: {units_per_pack: 6, bags_per_pack: 1, bulk_available, bulk_unit_abbreviation, packings: [{id, request_id, number, packs, pack_product_id/name, bag_product_id/name, bulk_quantity, bags_quantity, lot_id, lot_code, cost_total, unit_cost, created_at, created_by}]}`; vacío fuera de `ready_to_pack`. Compatible hacia atrás.

## UI behavior
- UI-06 Detalle de receta: columnas Costo unitario y Costo parcial, pie «Costo de insumos» y nota de estimación (`text-muted small`); en celular, dos filas por ingrediente y una tarjeta final.
- UI-04 Botón secundario «Recalcular costo» (`btn-light`) en las acciones del detalle, solo si el servidor indica `can_recost`; muestra «Recalculando…» mientras corre; el 409 `cost_unavailable` se muestra traducido (es/en/pt); si tras recalcular algo sigue sin costo, aviso en vez de éxito.
- UI-05 Tabla de ingredientes con columnas Precio unitario y Precio parcial (cuando hay lote) y pie «Costo de insumos»; la repetición de la cifra con el KPI «Costo del lote» es **pedida por el usuario** (ver DDR, adenda).
- UI-01 Sección «Empaques» en el detalle (plantilla Detalle del sistema de diseño): saldo a granel, tabla de historial (apilada, con vacío «Aún no hay empaques»).
- UI-02 Diálogo `NgbModal` «Registrar empaque» (DDR): ng-select de pack y bolsa, cantidad, resumen, faltantes en lista, estados cargando/error/éxito.
- UI-03 Botón solo en `ready_to_pack`, deshabilitado con explicación si el saldo < 6.

## Non-functional requirements
Cantidades y dinero en `Decimal`; una transacción; consultas del detalle sin N+1 (productos y lote en una lectura cada uno).

## Out of scope
Reversa/anulación de empaques; estado «Empacada» al agotar el lote; configurar pack/bolsa en Ajustes o recetas; conversiones distintas de 6:1; venta de packs; reportes.

# Test Specification

## Unit tests
Dominio `Packing`: conversión (INV-02), validación de `packs` (AC-07), invariante de productos distintos (INV-03).

## Integration tests
API contra BD de prueba: `OrderPackApiTests` con lote liberado real, productos y movimientos.

## E2E
**NO** — el flujo es de un solo módulo cubierto por pruebas de API y de componentes; no justifica instalar Playwright.

## Regression tests
Suites existentes de `production`, `inventory` (filtro/etiqueta de `source_type` nuevo), `test_boundaries`, `i18n:check`.

## Acceptance criteria mapping
| AC | Verification |
|---|---|
| AC-01 | API: saldos de lote/bolsas/packs y movimientos tras 6 packs |
| AC-02 | API: faltante de cuñapés, de bolsas y de ambos; saldos y conteo de empaques intactos |
| AC-03 | API: mismo `request_id` dos veces → un solo empaque y movimientos |
| AC-04 | API: dos tandas; Karma: historial y saldo en detalle |
| AC-05 | API con Costeo adoptado (costo esperado) y sin Costeo (null) |
| AC-06 | API: orden en otro estado → 409; otra empresa → 404 |
| AC-07 | Unit (dominio) + API 400 por campo |
| AC-08 | Karma: detalle y diálogo (botón por estado, faltantes, resumen); `i18n:check` |
| AC-11 | API (`OrderRecostApiTests`): recálculo de lote y empaques, idempotencia, insumo sin promedio, estado/aislamiento, promedio con saldo previo (prueba verificada: falla sin la corrección), empaque no valorizable; Karma: botón, éxito, aviso parcial, 409 traducido |
| AC-12 | API: parciales suman el costo del lote; Karma: columnas, pie y guion sin costo; servicio: mapeo |
| AC-14 | API (`RecipeApiTests`): promedio vigente, ingrediente sin costo (total nulo), unidad distinta, sin Costeo, lista sin N+1 (también con Costeo activo, verificada por mutación); dominio (`RecipeCostDomainTests`): redondeo, unidad distinta, sin promedio, producto ausente; Karma: columnas, pie, guiones y tarjetas; servicio: mapeo |
| AC-13 | Karma (`recipe-pages.spec`): el typeahead emite `null`, la búsqueda sigue y no queda «cargando» (verificada: falla sin la corrección) |

# Implementation Plan

## Architecture considerations
Sin ADR: reutiliza puertos y fachadas existentes (`StockGateway`, `CostGateway`, `inventory.services`, `costing.services`); no hay dependencias nuevas entre módulos. Estado de la orden sin cambios (INV-01); el saldo a granel se lee de Inventario (S1) para no duplicar la verdad.

## Proposed solution
Nuevo agregado `Packing` en `production/domain/packing.py` (valida y calcula cantidades). Caso de uso `ProductionOrders.pack(...)` en `application/orders.py`, bajo `for_update` de la orden: busca por `request_id` (idempotencia); valida estado y productos; consulta disponible del lote y saldo de bolsas y arma todos los faltantes; registra con el puerto `StockGateway.pack(...)` (salida del lote con `lot_id` + salida de bolsas + entrada de packs, `source_type='production_packing'`, `source_id=<packing.id>`, `source_line` 'bulk'/'bag'/'pack'); costo vía `CostGateway` con el mismo patrón que refrigerar; guarda el empaque. Idempotencia además por constraint único `(order, request_id)`.

## Files/components affected
- Backend: `production/domain/packing.py` (nuevo), `production/application/orders.py`, `production/infrastructure/adapters.py` (`InventoryStock.pack`, `CostingGateway.cost_packing`), `production/infrastructure/django/{models,order_repository}.py`, `production/api/{order_serializers,order_views,order_urls}.py`, `inventory/domain/movement.py` (`production_packing` en `SOURCE_TYPES`).
- Migración: `production/0005_packing.py` (tabla `production_packing`), aditiva.
- Frontend: `features/production/{models/order.ts, services/orders-api.service.ts, pages/order-detail/*}`, nuevo componente de diálogo `components/pack-dialog`, i18n `es/en/pt`.
- Docs: `docs/architecture/ddd.md` solo si cambia algo (no se espera).
- v4: `production/{domain/production_order.py, application/orders.py, api/{order_views,order_urls}.py, infrastructure/{adapters.py, django/packing_repository.py}}`, `costing/{services.py, application/cost_use_cases.py}`, `features/production/{models, services, pages/order-detail, pages/recipe-form}`, i18n es/en/pt.

## Implementation steps
1. Dominio `Packing` y pruebas unitarias (INV-02, INV-03, AC-07).
2. Modelo, migración `0005` (`makemigrations`), repositorio (alta, búsqueda por `request_id`, lista por orden).
3. `SOURCE_TYPES` + puertos/adaptadores de Inventario y Costeo (INV-04, INV-07).
4. Caso de uso `pack` (INV-01, INV-04, INV-05; AC-01..03, AC-05, AC-06).
5. Serializer, vista y ruta `pack/`; campo `packing` en el detalle (API-01/02; AC-04, AC-07).
6. Pruebas de API (`OrderPackApiTests`) y de Inventario por el nuevo tipo.
7. Frontend: modelos, servicio, diálogo y sección «Empaques» (UI-01..03; AC-08); i18n es/en/pt; pruebas Karma.
8. Lint (`ruff`, `flake8`, `npm run lint`, `i18n:check`) y suites completas.

## Database / migrations
Una migración aditiva `0005` con la tabla y `UniqueConstraint(order, request_id)`; no se editan `0001`–`0004`. Rollback: revertir la migración elimina solo la tabla nueva (los movimientos de Inventario creados quedarían huérfanos de origen, por eso el despliegue debe ir antes de usar la función).

## Risks
Carrera por bolsas (EDGE-02, cubierto por la revalidación de Inventario); costo promedio mezcla lotes (aceptado por el usuario); `production_packing` en listados de movimientos de Inventario (verificar etiqueta/filtro en pruebas y frontend).

## New dependencies
Ninguna.
