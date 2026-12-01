# TASK-worktrees-paralelos — Entorno aislado por worktree y QA Gate como agente
**Etapa actual:** ENGINEERING
**Veredicto de complejidad:** NEEDS_PLAN
**Diseño requerido:** NO
**Rama:** task/TASK-worktrees-paralelos
**Pull Request:** (pendiente)

## Historial de transiciones
| Fecha (UTC) | Transición | Motivo | Origen |
|---|---|---|---|
| 2026-12-01 | (nuevo) → ENGINEERING → PUBLISH | Preparar el repo para correr varias cards de Trello a la vez con agentes | conversación con el usuario |
| 2026-12-01 | PUBLISH → ENGINEERING → PUBLISH | Agregar el QA Gate como subagente definido (`qa-gate`) | conversación con el usuario |
| 2026-12-01 | PUBLISH → PLANNING → ENGINEERING | Quality Gate FAIL (sin PLAN, teardown real sin verificar, H3–H8): PLAN v1 con AC-01…AC-11 | qa-gate + usuario |

## Investigación
### Requerimiento
Trabajar varias tareas en paralelo (una sesión o agente por card, cada una en su worktree) sin que se pisen y sin que el agente pida credenciales de la base en cada worktree.
### Hechos encontrados
- `backend/.env` no está versionado: un worktree nuevo no lo tiene, y `CLAUDE.md` prohíbe al agente leerlo o crearlo, por eso pide credenciales.
- `config/settings/test.py` ya acepta `TEST_DATABASE_NAME` (TASK-pruebas-intermitentes, grupo C), pero hay que fijarlo a mano en cada sesión.
- Todos los worktrees usan la misma base de desarrollo: `migrate` de ramas distintas deja `django_migrations` y el esquema inconsistentes para las demás.
- `delivery-publish` levanta el backend en `127.0.0.1:8000` y `npm start` en 4200; `proxy.conf.json` fija el 8000. Dos revisiones visuales a la vez chocan.
### Veredicto
NEEDS_PLAN — herramientas de desarrollo y documentación; sin cambios de producto, migraciones ni dependencias.

## Plan
[PLAN-2026-12-01-worktrees-paralelos.md](../plans/PLAN-2026-12-01-worktrees-paralelos.md) (v1, COMPACTO, READY). Incluye la corrección de los hallazgos H2–H8 del primer Quality Gate.

## Implementación
- `scripts/worktree.sh` (wrapper: usa el Python de `backend/.venv` del repo principal) y `scripts/worktree_env.py` con `setup | status | teardown`.
  - `setup` (idempotente): `.env` del worktree derivado del principal con `DATABASE_URL` → `<base>_wt_<worktree>` (clonada con `TEMPLATE`; vacía si la principal tiene conexiones o con `--empty`), `TEST_DATABASE_NAME=test_<esa base>`, `WORKTREE_SLOT/BACKEND_PORT/FRONTEND_PORT` (primer slot libre, 8000+N / 4200+N), `frontend/panel_admin/proxy.worktree.json`, `migrate`. No imprime credenciales; advierte si el shell exporta `DATABASE_URL`/`TEST_DATABASE_NAME`.
  - `status [--all]`: base, base de pruebas y comandos para levantar backend y frontend.
  - `teardown [--yes]`: `DROP DATABASE … WITH (FORCE)` de las bases del worktree (solo nombres con `_wt_`, nunca la principal), con confirmación.
- `CLAUDE.md`: sección «Worktrees (trabajo en paralelo)» y excepción en la regla de `.env` (correr el script sí, abrir el archivo no).
- `delivery-publish`: la revisión visual usa los puertos del worktree.
- `frontend/panel_admin/.gitignore`: `/proxy.worktree.json`.
- `.claude/agents/qa-gate.md`: el Quality Gate pasa de un prompt armado al vuelo para un agente `general-purpose` a un subagente definido y versionado, con los criterios a–f de `delivery-publish`, la preparación del worktree, un formato de informe fijo y `disallowedTools: Edit, Write, NotebookEdit, Agent` (no puede editar archivos ni delegar). `delivery-publish` lo lanza con un prompt corto (sin resumir criterios ni pasar contexto), crea los REV desde el informe y no cambia su veredicto. Se puede invocar a mano con `@agent-qa-gate TASK-<slug>`.

## Review
Verificado en un repo de prueba con dos worktrees (slots 1 y 2, `.env`, proxy, `status --all`, guardas del repo principal). En la máquina del usuario, contra PostgreSQL real: `setup` creó `doredb_wt_worktrees_paralelos` clonada de `doredb` y `migrate` OK (slot 1, puertos 8001/4201). Pendiente: `teardown` contra PostgreSQL real y una corrida del flujo `delivery-*` completa con `qa-gate`.
Nota Windows: en PowerShell `bash` abre WSL; usar Git Bash o `python scripts\worktree_env.py setup` con el venv activo.

## Publicación
Rama lista para revisión humana; sin merge.
