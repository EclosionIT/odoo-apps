#!/usr/bin/env bash
# Prepara un clon para trabajar: instala pre-commit (si falta) y sus hooks de git.
#   - pre-commit: black, ruff, pylint-odoo y chequeos básicos en cada commit (lo mismo que el job Lint).
#   - commit-msg: el mensaje sigue Conventional Commits (scripts/commit_msg.py), como el título del PR.
# Uso: scripts/bootstrap.sh   (o make setup). Se puede repetir sin efecto.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

if ! command -v pre-commit >/dev/null 2>&1; then
  if command -v pipx >/dev/null 2>&1; then
    pipx install pre-commit
  elif command -v brew >/dev/null 2>&1; then
    brew install pre-commit
  else
    python3 -m pip install --user pre-commit
  fi
fi
if ! command -v pre-commit >/dev/null 2>&1; then
  echo "pre-commit quedó instalado pero no está en el PATH (¿~/.local/bin?). Agréguelo y repita." >&2
  exit 1
fi

# Instala los tipos de hook de default_install_hook_types (pre-commit y commit-msg) y sus entornos.
pre-commit install --install-hooks
echo
echo "Listo. Antes de abrir un PR: make lint && make test MODULES=<módulo>"
