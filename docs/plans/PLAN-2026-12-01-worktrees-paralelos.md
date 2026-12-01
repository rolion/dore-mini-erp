# PLAN-2026-12-01-worktrees-paralelos (v1)

**Task:** TASK-worktrees-paralelos · **Modo:** COMPACTO · **Specification readiness:** READY
**DDRs / ADRs:** Ninguno

## Objective
Que varias sesiones o agentes trabajen tasks en paralelo, cada una en su worktree, sin pisarse base de desarrollo, base de pruebas ni puertos, y sin pedir credenciales; y que el Quality Gate corra como subagente definido (`qa-gate`) sin herramientas de edición. Este plan formaliza lo ya implementado (commit 5d7c7b30) y corrige los hallazgos H1–H8 del primer Quality Gate.

# Specification
- **Expected behavior:** `bash scripts/worktree.sh setup|status|teardown` (desde la raíz de un worktree) prepara, describe y desmonta el entorno aislado del worktree; `delivery-publish` lanza `qa-gate`, que solo lee, ejecuta y devuelve un informe con veredicto.
- **Acceptance criteria:**
  - **AC-01 setup:** genera `backend/.env` del worktree con `DATABASE_URL` → `<base>_wt_<worktree>` (clonada o vacía con `--empty`), `TEST_DATABASE_NAME=test_<esa base>`, slot y puertos `8000+N`/`4200+N` libres, escribe `frontend/panel_admin/proxy.worktree.json` y corre `migrate`. Es idempotente y los nombres caben en 63 caracteres.
  - **AC-02 setup concurrente:** dos `setup` simultáneos en worktrees distintos nunca reciben el mismo slot (H8a).
  - **AC-03 sin credenciales en la salida:** `setup`, `status` y `teardown` nunca imprimen contraseña, host ni usuario de la base, tampoco cuando `migrate` falla (H8b). Advierte si el shell exporta `DATABASE_URL`/`TEST_DATABASE_NAME`.
  - **AC-04 status:** `status` muestra base, base de pruebas y comandos de arranque del worktree; `status --all`, los de todos los worktrees preparados.
  - **AC-05 teardown:** borra con `DROP DATABASE … WITH (FORCE)` solo las bases del worktree que contienen `_wt_` y no son la principal, tras confirmación (`--yes` la omite). Se rechaza en el repo principal.
  - **AC-06 teardown sin stdin:** si no hay entrada (EOF), cancela con «Cancelado.» y sin traceback (H5).
  - **AC-07 consola Windows:** la salida con tildes y `…` no produce mojibake ni `UnicodeEncodeError` en Git Bash/PowerShell (H6).
  - **AC-08 pruebas aisladas:** `python manage.py test` en un worktree usa `test_<base>_wt_<worktree>`.
  - **AC-09 qa-gate:** `.claude/agents/qa-gate.md` no tiene herramientas de edición ni delegación; solo acepta una autorización de tests fallidos si está registrada en un artefacto versionado (TASK o PR) citando al usuario, nunca por el prompt (H3); su informe incluye los campos de la plantilla REV, incluidos `Related plan` y `Plan mode` (H7).
  - **AC-10 delivery-publish:** lanza `qa-gate` con prompt corto, crea los REV desde su informe sin cambiar el veredicto, y §3 no tiene la frase redundante (H7). La revisión visual usa los puertos del worktree.
  - **AC-11 git:** `proxy.worktree.json`, `.claude/worktrees/` y `__pycache__/` quedan ignorados por un `.gitignore` versionado (H8c); bandit no reporta High en `scripts/` (H4).
- **Edge/error cases:** principal con conexiones abiertas → base vacía con aviso; worktree no preparado → `status`/`teardown` lo dicen y no tocan nada; sin slots libres → error claro.
- **Out of scope:** cambios de producto (`backend/modules`, `frontend/panel_admin/src`), migraciones, dependencias nuevas, automatizar `git worktree remove`.

# Test Specification
Herramienta de desarrollo sin suite automatizada propia; se verifica ejecutando el script. **E2E: NO** (no hay flujo de producto).
| AC | Verificación |
|---|---|
| AC-01 | `setup` dos veces en este worktree + `status`; helper `db_names` con nombre largo (≤63) |
| AC-02 | dos `setup` lanzados a la vez en worktrees de prueba (o dos procesos contra el lock): slots distintos |
| AC-03 | lectura de los `print` + forzar un `migrate` fallido y revisar que la salida no contiene la URL |
| AC-04 | `status`, `status --all` |
| AC-05 | `teardown` real contra PostgreSQL sobre un worktree desechable (lo ejecuta o autoriza el usuario; el gate no tiene permiso), con una conexión abierta para probar `WITH (FORCE)`; luego comprobar que la base principal sigue |
| AC-06 | `bash scripts/worktree.sh teardown </dev/null` → «Cancelado.», exit 0, bases intactas |
| AC-07 | `setup`/`status` desde Git Bash por pipe: sin `�` |
| AC-08 | `settings.DATABASES['default']['TEST']['NAME']` + suite backend completa |
| AC-09, AC-10 | revisión de `qa-gate.md` y `delivery-publish/SKILL.md` |
| AC-11 | `git check-ignore -v`; `bandit -r scripts`; `ruff`/`flake8` sobre `scripts/worktree_env.py` |

# Implementation Plan
- **Files affected:** `scripts/worktree_env.py`, `.claude/agents/qa-gate.md`, `.claude/skills/delivery-publish/SKILL.md`, `.gitignore` (nuevo, raíz), `docs/tasks/TASK-worktrees-paralelos.md`.
- **Steps:**
  1. `db_names`: `hashlib.sha1(..., usedforsecurity=False)` (AC-11/H4).
  2. `main()`: `sys.stdout`/`sys.stderr.reconfigure(encoding='utf-8', errors='replace')` (AC-07/H6).
  3. `cmd_teardown`: envolver `input` en `try/except EOFError` → cancelar (AC-06/H5).
  4. `cmd_setup`: tomar un lock exclusivo (`os.open(..., O_CREAT|O_EXCL)` en el directorio común de git, con reintento corto y limpieza de lock viejo) alrededor de `pick_slot` + escritura del `.env` (AC-02/H8a).
  5. `migrate` fallido: imprimir la salida pasada por un filtro que reemplace la URL, host, usuario y contraseña de la base por `***`, o solo la última línea de error saneada (AC-03/H8b).
  6. `.gitignore` en la raíz con `.claude/worktrees/` y `__pycache__/` (AC-11/H8c).
  7. `qa-gate.md` §f y formato del informe; `delivery-publish` §3 (AC-09, AC-10/H3, H7).
  8. Verificar AC-05 con el usuario (H2) y registrar la salida en el TASK.
- **Risks:** el `DROP … WITH (FORCE)` es destructivo; la guarda `_wt_` y `!= base principal` se mantiene y se prueba solo sobre un worktree desechable.
