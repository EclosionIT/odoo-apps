#!/usr/bin/env bash
# Ajusta un repositorio recién creado desde odoo-addons-template.
#
#   gh repo create EclosionIT/<nombre> --private --include-all-branches \
#       --template EclosionIT/odoo-addons-template
#   scripts/setup-repo.sh --repo EclosionIT/<nombre> [--approvals 1] [--sin-ejemplo] [--apply]
#
# La plantilla tiene una rama por serie de Odoo, 19.0 y 20.0, cada una lista para su serie (CI, lint,
# Makefile y módulo de ejemplo). Con --include-all-branches el repositorio nuevo sale con las dos.
#
# Sin --apply solo muestra lo que haría (simulación): no cambia nada. Con --apply, en el repositorio
# --repo (no hace falta un clon: los commits se hacen en uno temporal):
#   1. Si falta 19.0 o 20.0 (repositorio creado sin --include-all-branches), la crea desde la misma rama
#      de la plantilla.
#   2. Con --sin-ejemplo borra eclo_modulo_ejemplo/ en 19.0 y en 20.0 (un commit por rama).
#   3. Deja 20.0 como rama por defecto y borra main si vino.
#   4. Crea o actualiza el ruleset "Ramas de serie" en 19.0 y 20.0: PR con N aprobaciones (descarta las
#      viejas al subir cambios), check "ci / result" de GitHub Actions en verde, sin force push ni
#      borrado. Los administradores pueden mergear un PR sin la aprobación (bypass solo por PR).
#
# Requiere: git, gh autenticado con permiso de administración del repositorio, python3.
set -euo pipefail

REPO=""
APPROVALS=1
APPLY=0
SIN_EJEMPLO=0
TEMPLATE_REPO=EclosionIT/odoo-addons-template
SERIES_BRANCHES=(19.0 20.0)
DEFAULT_BRANCH=20.0
EJEMPLO=eclo_modulo_ejemplo
RULESET_NAME="Ramas de serie"
REQUIRED_CHECK="ci / result"
GITHUB_ACTIONS_APP_ID=15368  # integración "GitHub Actions": solo ella puede reportar el check
ADMIN_ROLE_ID=5              # rol de repositorio "Admin" (bypass_actors de tipo RepositoryRole)

usage() { awk 'NR > 1 && /^#/ { sub(/^# ?/, ""); print; next } NR > 1 { exit }' "$0"; exit "${1:-0}"; }

while [ $# -gt 0 ]; do
  case "$1" in
    --repo) REPO="${2:-}"; shift 2 ;;
    --approvals) APPROVALS="${2:-}"; shift 2 ;;
    --sin-ejemplo) SIN_EJEMPLO=1; shift ;;
    --apply) APPLY=1; shift ;;
    --series)
      echo "--series ya no existe: la plantilla trae las ramas 19.0 y 20.0, cada una con su serie." >&2
      exit 1 ;;
    -h|--help) usage 0 ;;
    *) echo "Opción desconocida: $1" >&2; usage 1 ;;
  esac
done

if ! [[ "$APPROVALS" =~ ^[0-9]+$ ]]; then
  echo "--approvals debe ser un número" >&2
  exit 1
fi
if [ -z "$REPO" ]; then
  if ! REPO=$(gh repo view --json nameWithOwner -q .nameWithOwner 2>/dev/null); then
    echo "Falta --repo EclosionIT/<nombre> (o ejecútelo dentro de un clon del repositorio)." >&2
    exit 1
  fi
fi
if [ "$REPO" = "$TEMPLATE_REPO" ]; then
  echo "$REPO es la plantilla: indique el repositorio nuevo con --repo EclosionIT/<nombre>." >&2
  exit 1
fi

# Antes de cambiar nada: leer el ruleset existente (y de paso comprobar el acceso a GitHub). Solo los
# rulesets del repositorio: los de la organización también aparecen en esta lista y no se tocan.
if ! existing=$(gh api "repos/$REPO/rulesets" \
    --jq ".[] | select(.name == \"$RULESET_NAME\" and .source_type == \"Repository\") | .id"); then
  echo "No pude leer los rulesets de $REPO (¿gh autenticado y con permiso de administración?)." >&2
  exit 1
fi
branches=$(gh api --paginate "repos/$REPO/branches" --jq '.[].name')
default_branch=$(gh api "repos/$REPO" --jq .default_branch)

say() { printf '\n== %s\n' "$*"; }
# run: ejecuta con --apply; si no, imprime el comando.
run() {
  if [ "$APPLY" = 1 ]; then
    "$@"
  else
    printf '[simulación] %s\n' "$(printf '%q ' "$@")"
  fi
}
has_branch() { grep -qxF "$1" <<<"$branches"; }
git_url() {
  if [ "$(gh config get git_protocol 2>/dev/null)" = ssh ]; then
    echo "git@github.com:$1.git"
  else
    echo "https://github.com/$1.git"
  fi
}

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
clone="$tmp/repo"
# Clon temporal sin checkout, solo si hace falta un commit o una rama (y solo con --apply).
ensure_clone() {
  if [ "$APPLY" = 1 ] && [ ! -d "$clone" ]; then
    git clone --quiet --no-checkout "$(git_url "$REPO")" "$clone"
  fi
}

say "Repositorio $REPO ($([ "$APPLY" = 1 ] && echo aplicando || echo simulación; true))"

say "1. Ramas de serie (${SERIES_BRANCHES[*]})"
from_template=()
for b in "${SERIES_BRANCHES[@]}"; do
  if has_branch "$b"; then
    echo "$b: ya existe."
    continue
  fi
  echo "$b: falta (¿se creó sin --include-all-branches?). Se crea desde $TEMPLATE_REPO@$b."
  ensure_clone
  run git -C "$clone" fetch --quiet "$(git_url "$TEMPLATE_REPO")" "refs/heads/$b:refs/heads/$b"
  run git -C "$clone" push --quiet origin "refs/heads/$b:refs/heads/$b"
  from_template+=("$b")
done

say "2. Módulo de ejemplo"
if [ "$SIN_EJEMPLO" = 0 ]; then
  echo "Se conserva $EJEMPLO/ (bórrelo con --sin-ejemplo o cuando el repositorio tenga sus módulos)."
else
  for b in "${SERIES_BRANCHES[@]}"; do
    if ! printf '%s\n' "${from_template[@]+"${from_template[@]}"}" | grep -qxF "$b" \
        && ! gh api "repos/$REPO/contents/$EJEMPLO?ref=$b" --silent 2>/dev/null; then
      echo "$b: no tiene $EJEMPLO/."
      continue
    fi
    echo "$b: se borra $EJEMPLO/ en un commit."
    ensure_clone
    if [ "$APPLY" = 1 ]; then
      git -C "$clone" fetch --quiet origin "$b"
    fi
    run git -C "$clone" checkout --quiet -B "$b" FETCH_HEAD
    run git -C "$clone" rm -r -q "$EJEMPLO"
    run git -C "$clone" commit --quiet -m "chore: quitar el módulo de ejemplo de la plantilla"
    run git -C "$clone" push --quiet origin "HEAD:refs/heads/$b"
  done
fi

say "3. Rama por defecto $DEFAULT_BRANCH"
if [ "$default_branch" = "$DEFAULT_BRANCH" ]; then
  echo "Ya es $DEFAULT_BRANCH."
else
  run gh api --method PATCH "repos/$REPO" -f default_branch="$DEFAULT_BRANCH" --silent
fi
if has_branch main; then
  echo "Se borra main: el trabajo va en las ramas de serie."
  run gh api --method DELETE "repos/$REPO/git/refs/heads/main" --silent
fi

say "4. Ruleset \"$RULESET_NAME\""
includes=$(printf '"refs/heads/%s",' "${SERIES_BRANCHES[@]}")
ruleset=$(cat <<JSON
{
  "name": "$RULESET_NAME",
  "target": "branch",
  "enforcement": "active",
  "bypass_actors": [
    {"actor_id": $ADMIN_ROLE_ID, "actor_type": "RepositoryRole", "bypass_mode": "pull_request"}
  ],
  "conditions": {"ref_name": {"include": [${includes%,}], "exclude": []}},
  "rules": [
    {"type": "deletion"},
    {"type": "non_fast_forward"},
    {"type": "pull_request", "parameters": {
      "required_approving_review_count": $APPROVALS,
      "dismiss_stale_reviews_on_push": true,
      "require_code_owner_review": false,
      "require_last_push_approval": false,
      "required_review_thread_resolution": false
    }},
    {"type": "required_status_checks", "parameters": {
      "strict_required_status_checks_policy": false,
      "required_status_checks": [{"context": "$REQUIRED_CHECK", "integration_id": $GITHUB_ACTIONS_APP_ID}]
    }}
  ]
}
JSON
)
echo "$ruleset" | python3 -m json.tool > "$tmp/ruleset.json"
cat "$tmp/ruleset.json"
if [ -n "$existing" ]; then
  run gh api --method PUT "repos/$REPO/rulesets/$existing" --input "$tmp/ruleset.json" --silent
else
  run gh api --method POST "repos/$REPO/rulesets" --input "$tmp/ruleset.json" --silent
fi

if [ "$APPLY" = 1 ]; then
  say "Listo. Revise Settings → Rules en https://github.com/$REPO"
else
  say "Simulación: no se cambió nada. Repita con --apply para hacerlo."
fi
