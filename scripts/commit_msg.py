"""Hook commit-msg: el mensaje de commit sigue Conventional Commits, `tipo(alcance)!: descripción`.

Las mismas reglas que el CI aplica al título del PR (scripts/pr_title.py de EclosionIT/.github):
mismos tipos, `Revert "<título válido>"` y merges entre series (`Merge 19.0 into 20.0`). Además acepta
lo que git genera solo: `Merge branch ...`, `Merge remote-tracking branch ...` y `fixup!` / `squash!` /
`amend!` (se resuelven antes del PR).

Uso (lo llama pre-commit): python3 scripts/commit_msg.py .git/COMMIT_EDITMSG
"""

import re
import sys

TYPES = (
    "feat",
    "fix",
    "docs",
    "style",
    "refactor",
    "perf",
    "test",
    "build",
    "ci",
    "chore",
    "revert",
)
SERIES_MERGE = re.compile(r"Merge (?:branch )?('?)\d+\.0\1 into ('?)\d+\.0\2")
REVERT = re.compile(r'Revert "(.+)"')
CONVENTIONAL = re.compile(rf"(?:{'|'.join(TYPES)})(?:\([^()\s][^()]*\))?!?: \S.*")
GIT_GENERATED = re.compile(
    r"(?:Merge (?:branch|remote-tracking branch|pull request) |(?:fixup|squash|amend)! )"
)


def subject(message):
    """Primera línea que no es comentario de git ni está vacía."""
    for line in message.splitlines():
        if line.startswith("# ------------------------ >8 ------------------------"):
            break
        if line.strip() and not line.startswith("#"):
            return line.strip()
    return ""


def is_valid(title):
    revert = REVERT.fullmatch(title)
    if revert:
        return is_valid(revert.group(1))
    return bool(
        SERIES_MERGE.fullmatch(title)
        or CONVENTIONAL.fullmatch(title)
        or GIT_GENERATED.match(title)
    )


def main(argv):
    with open(argv[1], encoding="utf-8") as handle:
        title = subject(handle.read())
    if is_valid(title):
        return 0
    sys.stderr.write(
        "El mensaje de commit debe seguir Conventional Commits: 'tipo(modulo): descripción', con tipo en "
        f"{', '.join(TYPES)}.\nEjemplo: fix(eclo_nomina): intereses de cesantías proporcionales a los "
        f"días\nRecibido: {title!r}\n"
    )
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
