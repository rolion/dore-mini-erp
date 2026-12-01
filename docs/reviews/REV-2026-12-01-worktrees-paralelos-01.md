# REV-2026-12-01-worktrees-paralelos-01: "Files affected" del plan no lista todos los archivos tocados

**Status:** Open
**Severity:** Low
**Category:** PLAN
**Related plan:** docs/plans/PLAN-2026-12-01-worktrees-paralelos.md (v1)
**Spec reference:** Implementation Plan → "Files affected"
**Plan mode:** COMPACTO
**Suggested owner:** delivery-start

## Description
La lista "Files affected" del PLAN v1 solo menciona `scripts/worktree_env.py`, `.claude/agents/qa-gate.md`, `.claude/skills/delivery-publish/SKILL.md`, `.gitignore` (raíz) y `docs/tasks/TASK-worktrees-paralelos.md`. El diff real toca además `CLAUDE.md`, `frontend/panel_admin/.gitignore`, `scripts/worktree.sh` y el propio `docs/plans/PLAN-2026-12-01-worktrees-paralelos.md`. Esos archivos adicionales corresponden a trabajo de un commit anterior (5d7c7b30, ya en `main...HEAD`) y están descritos y justificados en `## Implementación` del TASK; ninguno es scope creep real.

## Expected behavior
La lista de archivos afectados del plan debería cubrir todo lo que el diff termina tocando.

## Actual behavior
La sección "Files affected" quedó incompleta frente al diff real (`git diff origin/main...HEAD --stat`: 9 archivos vs. 5 listados en el PLAN).

## Evidence
`git diff origin/main...HEAD --stat` (informe del `qa-gate`):
```
.claude/agents/qa-gate.md
.claude/skills/delivery-publish/SKILL.md
.gitignore
CLAUDE.md
docs/plans/PLAN-2026-12-01-worktrees-paralelos.md
docs/tasks/TASK-worktrees-paralelos.md
frontend/panel_admin/.gitignore
scripts/worktree.sh
scripts/worktree_env.py
```
