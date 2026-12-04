# REV-2026-12-04-ajustes-visuales-tema-oscuro-movil-01: contraste bajo de `.invalid-feedback` en tema oscuro

**Status:** Open
**Severity:** Low
**Category:** SPECIFICATION
**Related plan:** docs/plans/PLAN-2026-12-04-ajustes-visuales-tema-oscuro-movil.md (v1)
**Spec reference:** Out of scope («color del texto `.invalid-feedback` en oscuro»)
**Plan mode:** COMPACTO
**Suggested owner:** delivery-start (task aparte, si se quiere atender)

## Description
El texto de error de campo (`.invalid-feedback`) usa `--bs-form-invalid-color` sobre la tarjeta oscura. Observación informativa, no bloquea: está fuera de alcance de forma explícita y ya ocurría en `main`.

## Expected behavior
Texto de error con contraste de al menos 4,5:1 en tema oscuro.

## Actual behavior
`#dc3545` sobre `#16192a`: unos 3,9:1.

## Evidence
Informe del QA Gate (2026-12-04): en la captura de escritorio oscuro de «Nueva compra» el texto rojo se ve tenue. También figura en «Deuda técnica observada» del TASK.
