---
name: delivery-publish
description: Tercera y última etapa del flujo de entrega del monorepo (`backend/` Django/DRF + `frontend/panel_admin/` Angular). Actúa como Quality Gate independiente del trabajo de un task: hace el code review contra la Specification y el plan, ejecuta de verdad pruebas, lint, build y chequeos de seguridad, verifica la consistencia visual con docs/design/design-system.md, y emite PASS o FAIL con triage. Con PASS verifica que no haya secretos ni archivos fuera de alcance, completa la descripción del PR (resumen, cambios, evidencia de tests, limitaciones) y lo deja listo para aprobación humana; nunca hace merge. Con FAIL devuelve el task a la etapa que corresponde (delivery-build o delivery-start). Se invoca tras delivery-build o con /delivery-publish TASK-<slug>.
argument-hint: "TASK-<slug>"
---

# Delivery Publish

Etapas REVIEW y PUBLISH. Quien revisa no es quien implementó: el Quality Gate corre en el subagente `qa-gate` (`.claude/agents/qa-gate.md`), con contexto limpio y sin herramientas de edición; esta skill solo orquesta, registra los hallazgos, actualiza el PR y publica.

Plantillas (TASK, PR): `.claude/skills/delivery-start/references/plantillas.md`.

## Flujo

### 1. Verificar la entrada
Lee `docs/tasks/TASK-<slug>.md`. Debe estar en etapa `REVIEW` (o `PUBLISH` si es una re-publicación tras PASS). Si no, detente y dilo.

### 2. Quality Gate en el subagente `qa-gate`
Lanza el subagente `qa-gate` (`.claude/agents/qa-gate.md`) con un prompt corto: `TASK-<slug>`, la rama del PR y la base (`origin/main`). Los criterios de revisión viven en ese archivo: **no los resumas ni los reescribas en el prompt**, y no le pases contexto de esta conversación (qué se implementó, qué se probó, qué crees que está bien). El subagente no escribe archivos: devuelve un informe con verificaciones, evidencia literal, hallazgos y veredicto.

Si el tipo `qa-gate` no está disponible, lanza un agente `general-purpose` indicándole que lea `.claude/agents/qa-gate.md` y siga ese archivo como sus instrucciones. Si no hay subagentes, hazlo tú siguiendo ese archivo y deja constancia de que el aislamiento es procedimental.

No cambies el veredicto del informe. Si el informe da `PASS` pero una verificación aplicable figura sin evidencia o como «no realizada» sin motivo válido, trátalo como `FAIL` y vuelve a lanzar el gate o detente y repórtalo.

### 3. Registrar el resultado
Por cada hallazgo del informe, crea el archivo de review con los campos que trae:

Un archivo `docs/reviews/REV-<fecha>-<task-slug>-<seq>.md` por hallazgo (seq de 2 dígitos; calcula el siguiente listando solo `REV-<fecha>-<task-slug>-*.md`):

```markdown
# REV-<fecha>-<task-slug>-<seq>: <título corto>

**Status:** Open
**Severity:** <Critical | High | Medium | Low>
**Category:** <IMPLEMENTATION | SPECIFICATION | PLAN | ARCHITECTURE | DESIGN>
**Related plan:** docs/plans/PLAN-<fecha>-<slug>.md (v<N>)
**Spec reference:** <AC-xx / INV-xx / ... o cita corta, o "N/A">
**Plan mode:** <COMPACTO | COMPLETO>
**Suggested owner:** <delivery-build | delivery-start>

## Description
## Expected behavior
## Actual behavior
## Evidence
Salida real del comando, sin resumir de forma que se pierda la traza.
```

Actualiza en el PR (`gh pr edit`) `## Testing` (salida real de cada verificación) y `## Review` (resultado, enlaces a cada REV, evidencia técnica). Actualiza el TASK: `## Review`, historial y etapa.

### 4. FAIL: devolver y reintentar
- Hallazgos `IMPLEMENTATION` → etapa `ENGINEERING`; invoca `delivery-build TASK-<slug>`.
- `SPECIFICATION`, `PLAN`, `ARCHITECTURE` o `DESIGN` → vuelve a la etapa más temprana implicada (diseño > arquitectura > specification/plan); invoca `delivery-start TASK-<slug>`.
- **Límite de ciclos**: si es el tercer FAIL consecutivo del mismo task, o un mismo hallazgo reaparece, detente y presenta el estado al usuario en lugar de seguir en bucle.

### 5. PASS: preparar la publicación
1. **Nada fuera de lugar**: `git status` limpio; el diff corresponde al plan (o a la investigación en `TRIVIAL_FIX`); sin archivos temporales, logs de debug ni artefactos de build; **sin secretos** (`.env`, credenciales, tokens, claves). Si aparece algo que parezca un secreto, detente y avisa: no lo publiques ni lo borres por tu cuenta (puede requerir rotar la credencial).
2. Si hay commits posteriores al código revisado, repite el Quality Gate sobre el estado actual.
3. **Completa la descripción del PR** (`gh pr edit`), respetando las secciones de otras etapas (`## Changes`) y rellenando las tuyas:

```markdown
## Summary
Qué cambia y por qué, para quien apruebe sin leer todo el historial.

## Task
TASK-<slug> (docs/tasks/TASK-<slug>.md)

## Changes
<lo que dejó delivery-build; verifica que siga vigente>

## Testing
<evidencia real del Quality Gate>

## Architecture decisions
<enlaces a ADR con una línea de qué decidieron, o "Ninguna — cambio sin impacto arquitectónico">

## Related specification / plan
docs/plans/PLAN-<fecha>-<slug>.md (v<N>)

## Related ADRs / DDRs
<lista, o "Ninguno">

## Review
<resultado PASS y enlace; consistencia visual verificada o "no verificada">

## Known limitations
Deuda técnica señalada, riesgos sin mitigación completa, Open questions sin resolver, fallas ignoradas con autorización. Si no hay, dilo explícitamente.
```

4. Actualiza el TASK: `## Publicación`, historial y etapa `PUBLISH`.

### 6. Cambios sensibles y merge
- **Nunca mergeas.** El PR queda listo para aprobación humana.
- Si el task involucra arquitectura (tiene ADR), autenticación/autorización, base de datos o infraestructura, señálalo con claridad al usuario (categoría y ADR que lo respalda). Solo un humano aprueba el merge.
- El auto-merge de un `TRIVIAL_FIX` solo aplica si `CLAUDE.md` o una instrucción explícita del usuario en esta conversación lo autorizan para ese task.

### 7. Reportar
Resume en el chat: veredicto, qué se ejecutó (y qué no), hallazgos, estado visual, enlace al PR y qué falta de parte del humano.

## Reglas

- Quien implementó no aprueba su trabajo: el Quality Gate corre aislado.
- No corrige código ni pruebas; solo documenta y hace triage.
- No declara `PASS` sin evidencia ejecutada real de cada verificación aplicable.
- No bloquea por deuda técnica preexistente fuera del alcance.
- Nunca marca como listo un PR con FAIL; nunca crea un PR nuevo; no modifica `## Changes` salvo para verificar que siga vigente.
- No reescribe la Specification: si necesita cambiar, es un hallazgo.

## Cuándo detenerse

- El task no está en `REVIEW`/`PUBLISH`.
- No se puede ejecutar una verificación relevante (p. ej. sin PostgreSQL ni dependencias): repórtala como no realizada.
- Aparece un posible secreto en el diff.
- Tercer FAIL consecutivo.
- Cambio sensible sin aprobación humana explícita: queda en `PUBLISH`.
