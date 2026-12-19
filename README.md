# odoo-addons-template

Plantilla de Eclosion IT para repositorios de módulos de Odoo. Trae el CI compartido
(`EclosionIT/.github`, `odoo-pipeline.yml@v1`), la configuración de lint, las plantillas de PR e issues y
las reglas para agentes y personas ([AGENTS.md](AGENTS.md)).

## Ramas de serie

La plantilla tiene una rama por serie de Odoo, `19.0` y `20.0` (por defecto), cada una lista para su
serie. Solo cambian:

| Archivo | `19.0` | `20.0` |
|---|---|---|
| `.github/workflows/ci.yml` | `odoo_version: "19.0"`, push en `19.0` | `odoo_version: "20.0"`, push en `20.0` |
| `.pylintrc` | `valid-odoo-versions=19.0` | `valid-odoo-versions=20.0` |
| `Makefile` | `ODOO_SERIES ?= 19.0` (imagen `odoo:19.0`) | `ODOO_SERIES ?= 20.0` (imagen `odoo:20.0`) |
| Versión de los módulos | `19.0.MAYOR.MENOR.PARCHE` | `20.0.MAYOR.MENOR.PARCHE` |
| Permisos | `security/ir.model.access.csv` y reglas `ir.rule` en XML | `security/ir.access.csv` |

Un cambio que vale para las dos series se hace en una y se lleva a la otra con otro PR
(`git cherry-pick -x`, ajustando versión, permisos y API de la serie); nunca se mergea una rama de serie en
la otra. El detalle está en "Ramas de serie" de [AGENTS.md](AGENTS.md).

## Crear un repositorio desde la plantilla

1. Créelo con las dos ramas (`--include-all-branches`; en la web, **Use this template** con **Include all
   branches** marcado), privado, en la organización `EclosionIT`:

   ```bash
   gh repo create EclosionIT/<nombre> --private --include-all-branches \
       --template EclosionIT/odoo-addons-template
   ```

2. Ajuste las ramas y la protección (primero en simulación, luego con `--apply`; no hace falta un clon):

   ```bash
   scripts/setup-repo.sh --repo EclosionIT/<nombre>                  # muestra lo que haría
   scripts/setup-repo.sh --repo EclosionIT/<nombre> --apply          # lo hace
   scripts/setup-repo.sh --repo EclosionIT/<nombre> --sin-ejemplo --apply
   ```

   Deja `20.0` como rama por defecto, borra `main` si vino y crea o actualiza el ruleset "Ramas de serie"
   en `19.0` y `20.0`: una aprobación (se descarta al subir cambios), el check `ci / result` en verde, sin
   force push ni borrado; los administradores pueden mergear un PR sin la aprobación. Con `--sin-ejemplo`
   borra `eclo_modulo_ejemplo/` en las dos ramas (un commit en cada una). Si el repositorio se creó sin
   `--include-all-branches` y le falta una serie, la crea desde la misma rama de la plantilla.
3. Complete la sección "Qué es este repositorio" de `AGENTS.md`, este README (tabla de módulos y
   dependencias) y el equipo de `.github/CODEOWNERS`.
4. Si los módulos dependen de Enterprise: variable `ENTERPRISE_REPO` y secreto `ENTERPRISE_TOKEN` (de la
   organización o del repositorio). Sin ellos, el CI prueba solo los módulos que no dependen de Enterprise.

## Agregar un módulo

Cree la carpeta del módulo en la raíz (`eclo_<nombre>/`) con `__manifest__.py`
(`"version": "<serie>.1.0.0"`, `"author": "ECLOSION SAS"`, `"license": "OPL-1"`), los permisos de la
serie (`security/ir.access.csv` en `20.0`; `security/ir.model.access.csv` y reglas `ir.rule` en `19.0`),
`tests/` y `CHANGELOG.md`. Las dependencias Python externas van en `external_dependencies` del
manifiesto y en `requirements.txt`. [`eclo_modulo_ejemplo/`](eclo_modulo_ejemplo) trae esa estructura
(modelo, vistas, permisos por usuario y por compañía, pruebas de permisos): cópielo o bórrelo
(`git rm -r eclo_modulo_ejemplo`) cuando el repositorio tenga sus módulos.

## Desarrollo local

Requiere Docker, `make` y Python 3.

| Comando | Qué hace |
|---|---|
| `make setup` | Una vez por clon: instala pre-commit y los hooks `pre-commit` y `commit-msg` (`scripts/bootstrap.sh`). |
| `make lint` | `pre-commit run --all-files`, lo mismo que el job Lint. |
| `make test MODULES=a,b` | Base limpia en `odoo:<serie>` + Postgres, instala los módulos y corre sus pruebas (`--test-tags /a,/b`); veredicto como el CI y log en `odoo-test.log`. Sin `MODULES`, todos. |
| `make up` / `make down` | Odoo en `localhost:8069` (`ODOO_PORT=...` para otro puerto) para probar a mano; `down` lo para. |
| `make shell` | Shell de Odoo sobre la base `dev`. |
| `make clean` | Como `down`, y borra las bases locales. |

Variables: `ODOO_SERIES` (la serie; vive solo en el `Makefile`), `ODOO_PORT`, `ENTERPRISE_ADDONS` (ruta a
un checkout de Enterprise de la misma serie), `MODULES`, `POSTGRES_IMAGE`. Cada carpeta (cada worktree) es
un proyecto de Docker Compose aparte, con sus contenedores y su base.

## Buenas prácticas

1. Rama propia desde la rama de la serie (`git switch -c fix/eclo_modulo-descripcion 20.0`).
2. Cambio pequeño con su prueba; sin mezclar reformateo, renombres y lógica.
3. `make lint` sin errores (pre-commit también corre en cada `git commit`).
4. `make test MODULES=<módulo y los que dependen de él>` en verde.
5. Versión del módulo y entrada en su `CHANGELOG.md`.
6. Commits y título del PR en Conventional Commits (`tipo(modulo): descripción`).
7. PR contra la serie: una aprobación y `ci / result` en verde.

El detalle está en [AGENTS.md](AGENTS.md).

## CI

| Job | Qué revisa |
|---|---|
| Lint | `pre-commit` con `.pre-commit-config.yaml` (black, ruff, pylint-odoo, chequeos básicos). |
| PR | Título en Conventional Commits; cada módulo tocado sube su versión `<serie>.x.y.z`; gitleaks. |
| Odoo | Manifiestos, XML y Python bien formados; instala los módulos y corre sus pruebas en `odoo:<serie>`. |
| result | Resume los anteriores; es el check requerido por el ruleset. |

Opciones (`skip_modules`, `lint_only_changed`, `lint_skip_hooks`, etc.): ver el README de
[EclosionIT/.github](https://github.com/EclosionIT/.github).

## Instrucciones para agentes y personas

| Archivo | Para qué |
|---|---|
| [AGENTS.md](AGENTS.md) | Reglas del repositorio: entorno, pruebas, reglas obligatorias, seguridad, convenciones de Odoo 19/20, datos del cliente y la sección "Dominio de este repositorio" que se completa al crearlo. |
| [CLAUDE.md](CLAUDE.md) | Importa `AGENTS.md` (`@AGENTS.md`) para Claude Code. |
| [.claude/agents/dev.md](.claude/agents/dev.md) | Agente desarrollador: un cambio acotado en un worktree propio, con pruebas, sin push. |
| [.claude/agents/qa.md](.claude/agents/qa.md) | Agente QA independiente: revisa el diff y corre las pruebas sin partir del resumen del desarrollador; veredicto APTO / APTO CON CONDICIONES / NO APTO. |

Flujo: `dev` implementa y entrega la rama; `qa` la revisa; una persona aprueba el PR.

## Licencia

Odoo Proprietary License v1.0 ([LICENSE](LICENSE), [COPYRIGHT](COPYRIGHT)).
