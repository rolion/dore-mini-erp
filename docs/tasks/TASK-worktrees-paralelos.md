# TASK-worktrees-paralelos — Entorno aislado por worktree para tasks en paralelo
**Etapa actual:** PUBLISH
**Veredicto de complejidad:** NEEDS_PLAN
**Diseño requerido:** NO
**Rama:** task/TASK-worktrees-paralelos
**Pull Request:** (pendiente)

## Historial de transiciones
| Fecha (UTC) | Transición | Motivo | Origen |
|---|---|---|---|
| 2026-12-01 | (nuevo) → ENGINEERING → PUBLISH | Preparar el repo para correr varias cards de Trello a la vez con agentes | conversación con el usuario |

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

## Implementación
- `scripts/worktree.sh` (wrapper: usa el Python de `backend/.venv` del repo principal) y `scripts/worktree_env.py` con `setup | status | teardown`.
  - `setup` (idempotente): `.env` del worktree derivado del principal con `DATABASE_URL` → `<base>_wt_<worktree>` (clonada con `TEMPLATE`; vacía si la principal tiene conexiones o con `--empty`), `TEST_DATABASE_NAME=test_<esa base>`, `WORKTREE_SLOT/BACKEND_PORT/FRONTEND_PORT` (primer slot libre, 8000+N / 4200+N), `frontend/panel_admin/proxy.worktree.json`, `migrate`. No imprime credenciales; advierte si el shell exporta `DATABASE_URL`/`TEST_DATABASE_NAME`.
  - `status [--all]`: base, base de pruebas y comandos para levantar backend y frontend.
  - `teardown [--yes]`: `DROP DATABASE … WITH (FORCE)` de las bases del worktree (solo nombres con `_wt_`, nunca la principal), con confirmación.
- `CLAUDE.md`: sección «Worktrees (trabajo en paralelo)» y excepción en la regla de `.env` (correr el script sí, abrir el archivo no).
- `delivery-publish`: la revisión visual usa los puertos del worktree.
- `frontend/panel_admin/.gitignore`: `/proxy.worktree.json`.

## Review
Verificado en un repo de prueba con dos worktrees (slots 1 y 2, `.env`, proxy, `status --all`, guardas del repo principal) con la conexión a PostgreSQL simulada. **Pendiente de verificar contra PostgreSQL real** (creación con `TEMPLATE`, `migrate`, `teardown`) en la máquina del usuario.

## Publicación
Rama lista para revisión humana; sin merge.
