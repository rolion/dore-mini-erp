# PLAN-2026-11-28-compras-subtotal-editable-calcula-unitario (v2)

**Task:** TASK-compras-subtotal-editable-calcula-unitario · **Modo:** COMPLETO · **Specification readiness:** READY
**DDRs / ADRs:** Ninguno

## Objective
Permitir escribir el subtotal de cada línea de compra y que el precio unitario se calcule solo (y a la inversa), guardando el precio unitario con hasta 4 decimales para conservar el subtotal escrito.

## Context
Ver TASK. Eje COMPLETO activo: cálculo de dinero y migración sobre datos existentes.

# Specification

## Domain context
Bounded context `purchases`. `costing`/`inventory` consumen el precio unitario al recibir (sin cambios).

## Ubiquitous language
| Término | Significado | Fuente |
|---|---|---|
| Precio unitario | Precio por unidad base; ahora hasta 4 decimales | `purchase.py:99` |
| Subtotal | cantidad × precio unitario, redondeado a 2 decimales (ROUND_HALF_UP) | `purchase.py:111` |
| Ancla | Último campo editado entre precio y subtotal | H-02 |

## Current behavior
Subtotal solo lectura (`purchase-form.component.html:140`); unitario máx. 2 decimales (`purchase.py:99-108`, `models.py:78`).

## Expected behavior
El subtotal de la línea es un campo editable. La interfaz mantiene coherentes precio y subtotal según qué dato se tiene; el servidor sigue recibiendo solo cantidad y precio unitario y recalculando el subtotal.

## Domain rules / invariants
- INV-01 (nueva) Precio unitario: ≥ 0, hasta 4 decimales, mismo máximo de parte entera que hoy (10 dígitos: `max_digits` 12 → 14 al pasar a 4 decimales; ver Database).
- INV-02 (existente) Subtotal = cantidad × precio, redondeado a 2 decimales ROUND_HALF_UP; total = suma de subtotales.
- INV-03 (nueva, frontend) Precio unitario derivado = subtotal ÷ cantidad, redondeado a 4 decimales ROUND_HALF_UP, con aritmética entera (`bigint`), nunca `number`.

## Acceptance criteria
- AC-01 Cantidad válida (>0) y subtotal escrito → el precio unitario se calcula (5 kg, Bs 80 → 16.0000; 3 kg, Bs 100 → 33.3333) y el subtotal escrito se conserva tras guardar (3 × 33.3333 = 99.9999 → 100.00).
- AC-02 Cantidad válida y precio unitario escrito → el subtotal se calcula (como hoy).
- AC-03 Solo cantidad (sin precio ni subtotal) → ningún campo se rellena.
- AC-04 Con los tres valores, al cambiar la cantidad se recalcula el campo que **no** fue el último editado (ancla): si se escribió el subtotal, se recalcula el unitario; si el precio, el subtotal.
- AC-05 (v2) Cuando el campo calculado no se puede calcular, queda **vacío** (nunca conserva un importe anterior): si el campo escrito (precio o subtotal) está vacío o es inválido, o si la cantidad está vacía, es 0 o es inválida (incluida una fracción en una unidad que no admite fracciones). El campo que la persona escribió se conserva tal cual.
- AC-06 El backend acepta `unit_price` con hasta 4 decimales y rechaza 5 o más con mensaje claro; responde `unit_price` con 4 decimales; compras antiguas conservan su valor.
- AC-07 El total del formulario sigue siendo la suma de subtotales calculados con cantidad × unitario.

## Edge cases / Error cases
- Cantidad 0 o inválida con subtotal escrito: no se divide; el subtotal permanece como se escribió, el precio unitario queda vacío y la línea queda inválida (v2).
- Cantidad 0 o inválida con precio escrito: el precio permanece, el subtotal queda vacío (v2).
- Subtotal 0 → unitario 0.0000 (válido, precio ≥ 0).
- Subtotal con más de 2 decimales: inválido (error en el campo).
- Resultado fuera de rango (> límite): el campo calculado se marca inválido.
- Cantidades que no admiten fracciones siguen validándose como hoy.

## Authorization / permissions
Sin cambios.

## API contract
- API-01 `unit_price` de entrada: hasta 4 decimales (antes 2). Compatible hacia atrás para clientes que envían 2.
- API-02 `unit_price` de salida: 4 decimales (antes 2) — **cambio de formato**; `subtotal`, `total` y demás importes siguen en 2. El frontend de compras es el único consumidor conocido; se verifica en detalle/recepciones.

## UI behavior
- UI-01 La celda Subtotal pasa a input de texto decimal (mismo estilo y validación en línea que cantidad y precio), con `aria-label` por línea y clave i18n en es/en/pt.
- UI-02 La edición de precio, subtotal y cantidad actualiza el campo derivado sin disparar bucles de actualización.
- UI-03 El pie «El total se calcula con las líneas» se mantiene.

## Non-functional requirements
Sin `float`. Sin suscripciones colgadas.

## Out of scope
Recepciones, pagos y reportes; cambio de precisión de cantidad; impuestos/descuentos; guardar el subtotal escrito como dato propio.

## Open questions
Ninguna bloqueante.

# Test Specification

## Unit tests
Backend: `validate_unit_price` (4 decimales ok, 5 rechaza, negativo, muy grande); `compute_subtotal` con 33.3333 × 3 = 100.00.
Frontend: funciones puras en `purchase-amounts.ts` (derivar unitario, derivar subtotal, redondeo y límites).

## Integration tests
Backend API: crear/editar compra con `unit_price` 33.3333; respuesta con 4 decimales; 5 decimales → 400; migración conserva datos.
Frontend componente (`purchase-form.component.spec.ts`): escribir subtotal calcula precio; escribir precio calcula subtotal; solo cantidad no rellena; ancla al cambiar cantidad; vaciado; payload enviado.

## E2E
NO — flujo de un formulario cubierto por pruebas de componente y de API.

## Regression tests
Suites de purchases (backend y frontend) y `npm run i18n:check`.

## Acceptance criteria mapping
| AC | Verification |
|---|---|
| AC-01 | unit `purchase-amounts` + componente + API |
| AC-02 | componente (existente adaptado) |
| AC-03 | componente |
| AC-04 | componente |
| AC-05 | unit `purchase-amounts` + componente |
| AC-06 | unit dominio + API |
| AC-07 | componente (total) |

# Implementation Plan

## Architecture considerations
Sin ADR: ampliación de precisión de un campo dentro del mismo bounded context. `costing` ya admite 6 decimales.

## Proposed solution
Backend: validar el precio unitario de compra con una regla propia de 4 decimales (sin tocar `shared/domain/money.py`, que sigue en 2 para el resto). Frontend: tercera `FormControl` `subtotal` por línea más lógica pura de derivación en `purchase-amounts.ts`; el subtotal no se envía a la API.

## Files/components affected
- Backend: `purchases/domain/purchase.py`, `purchases/api/purchase_serializers.py` (formato de `unit_price`), `purchases/infrastructure/django/models.py`, nueva migración `0012_*`, tests de purchases.
- Frontend: `purchase-amounts.ts` (+ spec), `purchase-form.component.{ts,html,spec.ts}`, `assets/i18n/{es,en,pt}.json`, fixtures.
- Docs: TASK, este plan.

## Implementation steps
1. Backend: `validate_unit_price` con tope de 4 decimales y mensaje propio; `model.unit_price` a `decimal_places=4` y `max_digits=14`; migración `AlterField`; serializer con 4 decimales para `unit_price` (AC-06, INV-01).
2. Backend: tests de dominio y API (AC-06, AC-01).
3. Frontend: en `purchase-amounts.ts`, `PRICE_SCALE = 4`; funciones `unitPriceFromSubtotal` y `isValidSubtotal` (2 decimales) (INV-03, AC-01, AC-05); tests.
4. Frontend: control `subtotal` por línea, ancla por línea, suscripciones a cambios de cantidad/precio/subtotal sin bucles (`emitEvent: false`), llenado al editar una compra (subtotal calculado con la regla vigente) (AC-02..05, UI-01/02).
5. Plantilla: subtotal como input con error en línea; claves i18n es/en/pt (UI-01).
6. Verificar detalle/recepciones por formato de `unit_price` (API-02); `npm run i18n:check`, `npm test`, `python manage.py test modules.purchases`, ruff/flake8 en lo cambiado.

## Database / migrations
Nueva migración `0012` (`AlterField` de `unit_price` de `decimal(12,2)` a `decimal(14,4)`); ampliar no pierde datos. Rollback: revertir la migración falla si ya existen precios con más de 2 decimales; mitigación: redondear a 2 decimales antes de revertir (documentado en la migración).

## Risks
- API-02 cambia el formato de salida de `unit_price`.
- Diferencia de centavos en cantidades muy grandes (H-03).
- Tests existentes que asumen 2 decimales en `unit_price` (≈35 referencias en tests de purchases).

## New dependencies
Ninguna.

## Changelog
- **v2** (2026-12-03): [Specification] AC-05 y edge cases cambiados tras aprobación explícita del usuario en el chat («Sí, vaciarlo», respuesta a REV-2026-12-03-…-04): el campo calculado queda vacío cuando la cantidad está vacía, es 0 o es inválida (también fracciones en unidades enteras), y cuando el campo escrito es inválido (ya aplicado al precio en REV-02; ahora también al subtotal, mismo criterio). Antes v1 decía «unitario sin cambio» y conservaba el importe previo. [Implementation Plan] `watchLine` usa la validez del control de cantidad (que considera la unidad del producto) en vez de recalcular solo cuando el resultado no es nulo.
