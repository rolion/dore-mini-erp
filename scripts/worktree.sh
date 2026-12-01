#!/usr/bin/env bash
# Entorno aislado por worktree (base, pruebas y puertos propios). Ver scripts/worktree_env.py.
# Uso: bash scripts/worktree.sh setup|status|teardown [opciones]
set -euo pipefail

top="$(git rev-parse --show-toplevel)"
common="$(git rev-parse --git-common-dir)"
case "$common" in
  /* | [A-Za-z]:*) ;;
  *) common="$PWD/$common" ;;
esac
main="$(cd "$common/.." && pwd)"

for py in "$main/backend/.venv/Scripts/python.exe" "$main/backend/.venv/bin/python"; do
  if [ -x "$py" ]; then
    exec "$py" "$top/scripts/worktree_env.py" "$@"
  fi
done

echo "No encontré el entorno virtual en $main/backend/.venv (créalo según CLAUDE.md)." >&2
exit 1
