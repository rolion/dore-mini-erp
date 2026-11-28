# REV-2026-11-28-empacar-bolsas-de-6-venta-detalle-06: La regla de costo de la receta (INV-12) vive en la vista (`_line_cost` / `cost_total`), no en dominio o aplicación

**Status:** Resolved (pendiente de verificación en un nuevo Quality Gate)
**Severity:** Low
**Category:** ARCHITECTURE
**Related plan:** docs/plans/PLAN-2026-11-27-empacar-bolsas-de-6-venta-detalle.md (v5)
**Spec reference:** INV-12, API-05; CLAUDE.md «Los serializers validan forma y tipos» / docs/architecture/ddd.md (sin lógica de negocio en vistas); precedente REV-03 (cerrado)
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
`backend/modules/production/api/views.py` decide en `_line_cost` si un ingrediente tiene costo (promedio presente, producto existente y `product.unit_id == line.unit_id`) y en `_serialize` calcula `cost_total` solo si todas las líneas tienen costo. Solo el redondeo (`ingredient_cost`) está en el dominio. Es la misma clase de hallazgo que REV-03 (regla de negocio en la vista), pero para una regla nueva (INV-12).

## Expected behavior
La regla «ingrediente sin costo si falta promedio o la unidad ya no es la del producto; total solo si todos tienen costo» vive en `production/domain` (función pura o método de `Recipe`) o en `production/application/recipes.py`; la vista solo formatea.

## Actual behavior
La regla está en la capa API y solo se prueba de punta a punta con base de datos (no hay prueba unitaria de dominio de la regla de unidad ni del total).

## Evidence
`git diff f77f8327..HEAD -- backend/modules/production/api/views.py` (`_line_cost`, `'cost_total': ... all(costs)`); `domain/recipe.py` solo agrega `ingredient_cost`. Severidad baja: es solo lectura, sin efectos, con pruebas de API que cubren los tres casos (AC-14).
