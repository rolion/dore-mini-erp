# TASK-worktrees-paralelos — Entorno aislado por worktree y QA Gate como agente
**Etapa actual:** PUBLISH
**Veredicto de complejidad:** NEEDS_PLAN
**Diseño requerido:** NO
**Rama:** task/TASK-worktrees-paralelos
**Pull Request:** #149

## Historial de transiciones
| Fecha (UTC) | Transición | Motivo | Origen |
|---|---|---|---|
| 2026-12-01 | (nuevo) → ENGINEERING → PUBLISH | Preparar el repo para correr varias cards de Trello a la vez con agentes | conversación con el usuario |
| 2026-12-01 | PUBLISH → ENGINEERING → PUBLISH | Agregar el QA Gate como subagente definido (`qa-gate`) | conversación con el usuario |
| 2026-12-01 | PUBLISH → PLANNING → ENGINEERING | Quality Gate FAIL (sin PLAN, teardown real sin verificar, H3–H8): PLAN v1 con AC-01…AC-11 | qa-gate + usuario |
| 2026-12-01 | ENGINEERING → REVIEW | PLAN v1 implementado (AC-01…AC-11), verificado contra PostgreSQL real, suite backend completa (2658 tests) OK | delivery-build |
| 2026-12-01 | REVIEW → PUBLISH | Quality Gate (`qa-gate`) PASS, con un hallazgo Low no bloqueante (REV-2026-12-01-worktrees-paralelos-01) | qa-gate |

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

### Correcciones H1–H8 (PLAN v1)
- `db_names`: `hashlib.sha1(..., usedforsecurity=False)` (AC-11/H4).
- `main()`: `sys.stdout`/`sys.stderr.reconfigure(encoding='utf-8', errors='replace')` cuando el stream lo soporta (AC-07/H6).
- `cmd_teardown`: `input()` envuelto en `try/except EOFError` → «Cancelado.», exit 0 (AC-06/H5).
- `cmd_setup`: nueva función `setup_lock` (lock exclusivo con `os.open(..., O_CREAT|O_EXCL)` en el directorio `.git` común, reintento de 10 s y limpieza de locks de más de 30 s) alrededor de `pick_slot` + escritura de `.env` y `proxy.worktree.json` (AC-02/H8a).
- `migrate` fallido: nueva función `redact(text, *urls)` reemplaza por `***` la URL completa y, si aparecen sueltos, host/usuario/contraseña, antes de imprimir la salida (AC-03/H8b).
- `.gitignore` nuevo en la raíz: `.claude/worktrees/` y `__pycache__/` (AC-11/H8c); ya no hace falta la entrada local no versionada de `.git/info/exclude`.
- `qa-gate.md` §f: la autorización de tests fallidos solo cuenta si está registrada en un artefacto versionado (TASK o PR) citando al usuario, nunca por el prompt (AC-09/H3); el informe (punto 4) agrega los campos `Related plan` y `Plan mode` que pide la plantilla REV (AC-09/H7).
- `delivery-publish/SKILL.md` §3: se quitó la frase redundante («crea el archivo de review con los campos que trae» + «Un archivo … por hallazgo») y quedó una sola oración (AC-10/H7).

## Review
Verificado en un repo de prueba con dos worktrees (slots 1 y 2, `.env`, proxy, `status --all`, guardas del repo principal). En la máquina del usuario, contra PostgreSQL real:
- **AC-01/AC-04**: `setup` dos veces (idempotente, mismo slot) + `status` + `status --all`: base `doredb_wt_worktrees_paralelos` clonada de `doredb`, `TEST_DATABASE_NAME=test_doredb_wt_worktrees_paralelos`, slot 1, puertos 8001/4201, `migrate` OK.
- **AC-01 (nombres largos)**: `db_names('doredb', 'x'*80)` → ambos nombres de 58/63 caracteres (dentro del límite de PostgreSQL).
- **AC-02**: 5 llamadas concurrentes a `setup_lock` (hilos) se serializan sin error y sin dejar el lock huérfano; una segunda prueba con un lock de más de 30 s simulado confirma que se recupera como huérfano.
- **AC-03**: `redact()` sobre un mensaje de error realista de `psycopg` (con URL, host y usuario) deja `***` en los tres; no se forzó un `migrate` fallido real contra PostgreSQL para no arriesgar una conexión colgada ni leer `DATABASE_URL`.
- **AC-05**: `bash scripts/worktree.sh teardown --yes` autorizado por el usuario y ejecutado dos veces contra PostgreSQL real. Segunda corrida con una conexión Django abierta y sondeada cada segundo (`manage.py shell`): la conexión seguía viva en el segundo 15 y se cortó en el segundo 16 con `OperationalError: server closed the connection unexpectedly` justo después de correr `teardown --yes`, confirmando el `WITH (FORCE)`. `doredb` (base principal) se verificó intacta en ambas corridas. El worktree se restauró con `setup` al terminar.
- **AC-06**: `bash scripts/worktree.sh teardown </dev/null` → «Cancelado.», exit 0, bases intactas.
- **AC-07**: `setup`/`status`/`status --all` por pipe desde Git Bash: sin `�`.
- **AC-08**: `settings.DATABASES['default']['TEST']['NAME']` resuelve a `test_doredb_wt_worktrees_paralelos`; suite completa del backend (`python manage.py test`, `DJANGO_SETTINGS_MODULE=config.settings.test`): 2658 tests, OK.
- **AC-09/AC-10**: revisión de `qa-gate.md` y `delivery-publish/SKILL.md` (ver Implementación).
- **AC-11**: `git check-ignore -v` confirma `.claude/worktrees/` y `scripts/__pycache__/` ignorados por el `.gitignore` nuevo; `bandit -r scripts` → 0 High (solo 4 Low preexistentes de `subprocess`); `ruff check` y `flake8` sobre `scripts/worktree_env.py` → sin avisos.

Nota Windows: en PowerShell `bash` abre WSL; usar Git Bash o `python scripts\worktree_env.py setup` con el venv activo.

### Quality Gate (`qa-gate`)
**Veredicto: PASS.** Tests backend (acotado a `shared`), lint (`ruff`, `flake8`), seguridad (`bandit`, 0 High), `.gitignore` nuevo, AC-01/AC-02/AC-03/AC-04/AC-07/AC-08/AC-09/AC-10/AC-11 verificados por el gate; AC-05 y AC-06 aceptados sobre la evidencia ya registrada arriba (el gate no tiene permiso para `teardown` destructivo ni pudo simular EOF bajo el clasificador de permisos de su sesión). Revisión visual: no aplica (el diff no toca `frontend/panel_admin/src`).
Un hallazgo Low, no bloqueante: [REV-2026-12-01-worktrees-paralelos-01](../reviews/REV-2026-12-01-worktrees-paralelos-01.md) (la sección "Files affected" del PLAN v1 no listaba `CLAUDE.md`, `frontend/panel_admin/.gitignore`, `scripts/worktree.sh` ni el propio archivo del plan, todos de un commit anterior y ya justificados en `## Implementación`).

## Publicación
Rama lista para revisión humana; sin merge. Quality Gate PASS (ver `## Review`). `git status` limpio, diff acotado al plan, sin secretos.

**Pendiente de `delivery-publish`:** completar la descripción del PR #149 (`## Summary`, `## Testing`, `## Review`, `## Known limitations`) vía `gh pr edit` — no se pudo porque `gh` no está autenticado en esta sesión (`gh auth status` → "You are not logged into any GitHub hosts"). Este TASK tiene toda la evidencia; falta trasladarla al PR.
