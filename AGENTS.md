# AGENTS.md

Guía para agentes de IA (Claude Code, Codex, Cursor, Copilot, etc.) y para personas que trabajan en este
repositorio. Léala completa antes de modificar el código. Lo propio de este repositorio va al final, en
"Dominio de este repositorio".

## Qué es este repositorio

Módulos **gratuitos y de código abierto (LGPL-3)** de Eclosion IT, publicados en la tienda de Odoo
(apps.odoo.com). El repositorio es **público**: todo lo que se versiona aquí lo puede leer cualquiera. Cada
carpeta en la raíz con `__manifest__.py` es un módulo; la tabla de módulos está en el [README](README.md).
Solo dependen de módulos de Odoo Community.

- **Una rama por serie de Odoo** (`19.0`, `20.0`; `20.0` es la rama por defecto), protegidas: nadie hace
  push directo; todo entra por pull request con una aprobación y el CI en verde. Se trabaja en una rama
  propia (`feat/...`, `fix/...`) creada desde la rama de la serie. Las versiones de los módulos siguen la
  serie de la rama (`20.0.MAYOR.MENOR.PARCHE` en `20.0`, `19.0.MAYOR.MENOR.PARCHE` en `19.0`). Ver
  "Ramas de serie".
- **Tabla de módulos y dependencias** en el [README](README.md): manténgala al día en el mismo cambio que
  agrega, quita o cambia las dependencias de un módulo.
- **Nombres:** módulos nuevos con prefijo `eclo_`; campos y métodos propios sin prefijos de clientes. Los
  módulos traídos de un cliente conservan su nombre técnico y sus modelos; un cambio de nombre es una
  decisión aparte y va en un cambio propio con su script de migración.
- **Una sola versión de un producto por base:** si un repositorio sucede a otro con los mismos nombres
  técnicos, nunca ponga ambos en el mismo `addons_path`; el paso de una versión a otra se hace con
  migraciones.

## Ramas de serie

Las ramas `19.0` y `20.0` están cada una lista para su serie (CI, lint y `Makefile`). No hay rama `main`.

- **Un cambio en las dos series:** se hace en la rama de una serie (PR normal) y se lleva a la otra con
  otro PR: rama desde la otra serie y `git cherry-pick -x <commit>` (forward-port de `19.0` a `20.0`, o
  backport). Ajuste lo propio de la serie en ese PR: versión `<serie>.MAYOR.MENOR.PARCHE` y changelog,
  permisos y la API que cambió (ver "Convenciones de Odoo"). Nunca mergee una rama de serie en la otra:
  se pisarían las diferencias de abajo (y sus historias no tienen un ancestro común).
- **Qué cambia entre las ramas** (el resto es igual):

  | Archivo | `19.0` | `20.0` |
  |---|---|---|
  | `.github/workflows/ci.yml` | `odoo_version: "19.0"`, push en `19.0` | `odoo_version: "20.0"`, push en `20.0` |
  | `.pylintrc` | `valid-odoo-versions=19.0` | `valid-odoo-versions=20.0` |
  | `Makefile` | `ODOO_SERIES ?= 19.0` (imagen `odoo:19.0`) | `ODOO_SERIES ?= 20.0` (imagen `odoo:20.0`) |
  | Versión de los módulos | `19.0.MAYOR.MENOR.PARCHE` | `20.0.MAYOR.MENOR.PARCHE` |
  | Permisos | `security/ir.model.access.csv` y reglas `ir.rule` en XML | `security/ir.access.csv` |

## Entorno y comandos

### Formato y lint

Los mismos hooks que corre el CI (black, ruff, pylint-odoo y chequeos básicos), más un hook local
`commit-msg` que exige Conventional Commits en el mensaje:

```bash
make setup   # una vez por clon: instala pre-commit y los hooks pre-commit y commit-msg
make lint    # pre-commit run --all-files, lo mismo que el job Lint del CI
```

### Pruebas

La fuente de verdad es el CI: el job **Odoo** instala los módulos en una base limpia de la imagen oficial
`odoo:<serie>` y corre solo sus pruebas (`--test-enable --test-tags /<módulo>`). Odoo devuelve código de
salida distinto de 0 si alguna prueba falla; lea además el log (errores, advertencias de vistas o campos,
pruebas saltadas), no solo el código de salida.

En local, el equivalente con Docker (`docker-compose.yml` + `Makefile`; la serie sale de `ODOO_SERIES`
en el `Makefile`):

```bash
make test MODULES=eclo_modulo                                   # base limpia, -i y --test-tags /eclo_modulo
make test MODULES=eclo_modulo ENTERPRISE_ADDONS=../enterprise   # con Enterprise de la misma serie
make up ODOO_PORT=8079 && make down                             # Odoo para probar a mano, en un puerto libre
```

`make test` recrea la base `test`, instala los módulos con `--test-enable --test-tags /<módulo>`, guarda
el log en `odoo-test.log` y da el mismo veredicto que el CI (`scripts/odoo_verdict.py`): falla si Odoo
sale con error, si alguna prueba falla o si un módulo del repositorio registra un ERROR. Sin `MODULES`
prueba todos los módulos de la raíz. Si levantó la base solo para la prueba, la vuelve a parar.

- Sin acceso a Enterprise, no defina `ENTERPRISE_ADDONS`: solo se pueden probar los módulos que no
  dependen de Enterprise.
- La etiqueta de la imagen Community debe corresponder a la fecha del checkout de Enterprise; si no, la
  instalación falla en las vistas de Enterprise.
- Pruebe siempre en una base desechable. Nunca contra la base ni el servidor de un cliente, ni contra
  Odoo.sh.
- Al terminar, no deje contenedores, servidores ni procesos vivos (`make down`): cierre los suyos por
  nombre de contenedor o PID, nunca los de otros (`docker stop $(docker ps -q)`, `pkill node`, etc.).

### Buenas prácticas: el ciclo de un cambio

1. Rama propia desde la rama de la serie: `git switch -c fix/eclo_modulo-descripcion 20.0` (o un
   worktree).
2. Cambio pequeño, con su prueba (que falle sin el cambio) y sin mezclar reformateo ni renombres.
3. `make lint`: pre-commit sin errores (también corre solo en cada `git commit` tras `make setup`).
4. `make test MODULES=<módulo tocado y los que dependen de él>`: veredicto en verde, y lea el log.
5. Versión del módulo (`<serie>.MAYOR.MENOR.PARCHE`) y entrada en su `CHANGELOG.md`.
6. Commits y título del PR en Conventional Commits (`tipo(modulo): descripción`); el hook `commit-msg`
   revisa los commits y el CI el título.
7. PR contra la rama de la serie; se mergea con una aprobación y el check `ci / result` en verde.

## Reglas obligatorias

- **Autor y licencia:** los módulos van con `"author": "Eclosion IT"`, `"website"` con la página del módulo en eclosionit.com (o `"https://eclosionit.com"` si aún no tiene)
  y `"license": "LGPL-3"` (archivos `LICENSE` y `COPYRIGHT` en la raíz; pylint-odoo lo comprueba). Nada
  de código ni de módulos con licencia propietaria (OPL-1) de otros repositorios de Eclosion IT.
- **Tienda de Odoo:** cada módulo lleva `static/description/index.html` (en inglés, solo Bootstrap, sin
  JavaScript ni enlaces externos salvo `mailto:`), `icon.png`, `banner.png` (en `images` del manifiesto) y
  capturas reales; `README.rst` corto al estilo OCA y `CHANGELOG.md`.
- **Repositorio público:** nada de rutas locales, nombres de servidores, bases o personas internas, ni
  referencias a repositorios privados.
- **Módulos reutilizables:** nada de datos, nombres, logos, NIT, personas, cargos, departamentos, cuentas,
  credenciales ni URLs de un cliente. Lo que dependa del cliente va como configuración (campos de la
  compañía o del diario, parámetros, registros editables con `noupdate="1"` o registros de configuración
  que el cliente crea en su base).
- **Antes de cada commit:** `pre-commit run --all-files` sin errores (black, ruff, pylint-odoo) y las
  pruebas del módulo tocado y de los que dependen de él. No silenciar con `# noqa` / `# pylint: disable`
  sin una razón escrita en el mismo comentario.
- **No reordenar imports en `__init__.py`.** En Odoo el orden de import es el orden de carga (un
  `_inherit` debe cargarse después del `_name`). ruff ya excluye esos archivos de isort; desactive
  "organize imports on save" del editor para este repositorio.
- **Versión y changelog:** todo cambio funcional sube la versión del módulo en `__manifest__.py`
  (`<serie>.MAYOR.MENOR.PARCHE`, p. ej. `20.0.1.2.0`, semver sobre los últimos tres) y agrega una entrada
  en el `CHANGELOG.md` del módulo (formato Keep a Changelog). Odoo.sh solo actualiza un módulo cuando su
  versión sube; el CI lo comprueba en cada PR.
- **Dinero:** un cambio que altera valores liquidados o contables (salarios, prestaciones, impuestos,
  retenciones, totales) va en una sección **Cambiado** del changelog con el antes y el después, y con una
  prueba cuyo valor esperado está calculado a mano.
- **Pruebas:** obligatorias.
  - Cada corrección lleva una prueba que fallaba antes.
  - Todo módulo tiene al menos una prueba de su flujo principal.
  - Las pruebas van en `tests/` con `@tagged("post_install", "-at_install")`. Si el repositorio tiene una
    clase base común (datos de partida compartidos), herede de ella en vez de repetir el montaje.
  - Las pruebas **nunca** llaman a un servicio externo (DIAN, proveedores tecnológicos, bancos,
    operadores): se prueba la construcción del documento o se simula la respuesta.
- **Migraciones:** las transformaciones de datos de versiones anteriores van en `migrations/<versión>/`
  del módulo, idempotentes y sin efecto si `version` es `None`.
- **Commits y PR:** Conventional Commits en español, `tipo(modulo): descripción`
  (p. ej. `fix(eclo_nomina): intereses de cesantías proporcionales a los días`). El título del PR sigue el
  mismo formato (el CI lo comprueba). Commits pequeños; un cambio por rama, sin mezclar renombres,
  reformateo masivo y lógica.
- **Idioma:** las cadenas de usuario y los comentarios del código van en **inglés** (idioma fuente de la
  tienda) y se traducen al español en `i18n/es.po`; `i18n/<módulo>.pot` se regenera con
  `odoo i18n export` en cada cambio de cadenas. Mensajes al usuario con `self.env._("...", args)`; nunca
  concatenar traducciones.

## Seguridad

- Rutas públicas (`auth="public"`, kioscos, portal, API, enlaces por correo) siempre con un token por
  registro comparado con `hmac.compare_digest` / `consteq`, o con comprobación de grupo. Nunca leer ni
  escribir con `sudo()` antes de validar el token o el usuario.
- No agregar `sudo()` sin filtrar antes por el usuario (p. ej. por el empleado del usuario en un portal).
  Si el modelo tiene sus propias reglas de acceso para registros compartidos, consúltelo **como el
  usuario**, sin `sudo()`, para que Odoo las aplique.
- Un método público que escribe comprueba el grupo; nada de SQL armado con cadenas.
- Datos personales (firmas, documentos, fotos) solo para quien tenga el grupo del módulo.
- Credenciales de servicios web en registros de configuración restringidos a `base.group_system`, nunca
  en el código ni en archivos de datos.
- **Fórmulas o expresiones que escribe el usuario** (plantillas, mapeos, columnas configurables): solo las
  escribe `base.group_system`, y se evalúan sin dar acceso a `env`, `sudo()` ni a métodos que escriben.
  `safe_eval` solo bloquea nombres con doble guion bajo: no basta por sí solo.

## Integraciones externas y procesos por lotes

- Ningún flujo automático ni prueba envía documentos a un proveedor externo. Las URL y credenciales del
  proveedor se configuran por compañía o por base.
- Antes de marcar un documento como aceptado o pagado se valida contra la respuesta del proveedor (estado,
  código único del documento); nunca se da por aceptado sin esa respuesta.
- Lotes grandes (miles de documentos o registros): nada de procesar un lote completo en un botón. Generar,
  enviar, consultar y enviar correos van por tarea programada que se dispara con `cron._trigger()` y
  confirma el avance con `ir.cron._commit_progress()`; no reescriba el código del cron en tiempo de
  ejecución.

## Convenciones de Odoo

Odoo 20 se publicó en 2026, después del corte de conocimiento de los modelos de IA: **no asuma su API**.
Lea el código fuente (Community y Enterprise de la serie) antes de usar un modelo, campo, vista o XML ID
del núcleo, y compárelo con la serie anterior si algo cambió. Antes de sustituir un modelo o campo que
desapareció, busque **todos** los sitios que lo usan (Python, XML, CSV, SQL crudo, JS, plantillas de
informes, pruebas), no solo el que falla.

### Desde Odoo 19 (vale también para 20)

- **Contratos = `hr.version`.** `hr.contract` ya no existe (tampoco su tabla `hr_contract`). La fecha de
  ingreso es `version.contract_date_start` / `contract_date_end`. **No use `version.date_start` /
  `date_end` como fecha de ingreso:** son calculados, no almacenados, y valen la fecha de la versión (p.
  ej. de un aumento de salario).
- Estados de `hr.payslip`: `draft`, `validated`, `paid`, `cancel` (ya no existe `done`).
- **SQL:** prefiera el ORM. Si usa SQL, llame `self.env.flush_all()` antes, parametrice siempre (`%s` o
  `SQL(...)`) y nunca consulte campos no almacenados.
- `safe_eval(expr, context, mode="exec")` ya muta `context`; el parámetro `nocopy` no existe. Limpie
  `result` del contexto antes de cada evaluación.
- Restricciones con `models.Constraint(...)`, no `_sql_constraints`.
- Bloquear borrados con `@api.ondelete(at_uninstall=False)`, no sobrescribiendo `unlink`.
- Mensajes de chatter con `message_post`, no creando `mail.message` a mano.
- Archivos generados en memoria (`BytesIO`); **nunca** rutas fijas en `/tmp`.
- Peticiones HTTP siempre con `timeout`.
- XML IDs propios del módulo. No cree registros con IDs de otro módulo ni `__export__.*`: Odoo los borra
  al actualizar ese módulo. Para ajustar un registro ajeno use
  `<record id="modulo.xmlid" forcecreate="False">`.

### Odoo 20

- **Permisos = `ir.access`.** `ir.model.access` e `ir.rule` se unieron en `ir.access`
  (`security/ir.access.csv`). No cree `ir.model.access.csv` ni registros `ir.rule`. Para convertir desde
  Odoo 19 use el script oficial (`odoo upgrade_code --script 19.4-00-ir-access`) y revise lo generado: quién lee, crea, modifica
  y borra cada modelo, y las reglas por compañía.
- Migre con las herramientas oficiales primero (`odoo upgrade_code`); el front end va en **OWL 3**
  (`odoo upgrade_code --script owl3-migration`). Revise a mano lo que generan.
- RRHH: `hr.contract.type` pasó a `hr.employee.type`; `hr.leave.type` se unió a `hr.work.entry.type`; ya no
  existen `hr_work_entry_holidays` ni `hr_work_entry_enterprise`.
- **Campos binarios:** se escriben con `BinaryBytes(contenido)` (`odoo.tools.binary`) o con una cadena
  base64, y se leen con `.content`. Asignar bytes lanza `TypeError`.
- **Adjuntos:** el contenido va en `raw`; `datas` ya no existe y se ignora sin error.
- **QWeb:** `t-out` (Odoo 20 ignora `t-esc` con una advertencia y no pinta nada).
- **Plan de cuentas:** `account.group` ya no existe; los grupos son cuentas padre
  (`account.account.parent_id`). `account.account.code` no es una columna (se guarda por compañía en
  `code_store`): en SQL use `Model._field_to_sql(alias, "code")`.
- **Bancos:** `res.bank` ya no existe; el banco va en la cuenta (`bank_name`, `bank_bic`) y el número es
  `res.partner.bank.account_number`.
- **Contactos:** `res.partner.company_type` ya no existe (`is_company` es calculado).
- **Reportes contables:** líneas y columnas son `AccountReportLineData` / `AccountReportColumnData`
  (`odoo.addons.account_reports.utils.report_data_objects`); las columnas se arman con
  `_build_column_data`.
- `odoo.osv.expression` y `odoo.tools.ustr` ya no existen: dominios con `odoo.fields.Domain`.
- `ir.config_parameter.get_param` ya no existe: `get_str`, `get_int`, `get_bool`, `get_float`.

## Datos que dependen del cliente

- **Nunca** versionar datos de clientes (empleados, cédulas, NIT, salarios, planes de cuentas,
  credenciales): las plantillas y los datos de ejemplo deben ser anónimos.
- Plantillas, mapeos o reglas **de referencia** que no se cargan van en `data/referencia/` del módulo o en
  `docs/referencia/`, y se dice en ellos que no se cargan. Lo que se usa en producción se configura por
  cliente en su base.
- Valores que dependen de la normativa vigente (recargos, topes, tarifas) se revisan con el área funcional
  del cliente antes de cambiarlos.

## Dominio de este repositorio

### `eclo_trm_colombia`

- **Qué hace:** escribe cada día la TRM (tasa representativa del mercado, COP por USD) como tasa del USD
  en las compañías cuya moneda es el COP. La tasa se guarda como `1 / TRM` (la moneda de la compañía es
  la base), por medio de `inverse_company_rate`. En Odoo 20 una tasa rige desde el día siguiente a su
  fecha (`_get_rates` busca `name < fecha`), así que la TRM vigente el día D se guarda con fecha D - 1
  (`RATE_DATE_SHIFT`), como los proveedores de Enterprise.
- **Fuentes** (`services/trm_providers.py`): el servicio web SOAP de la Superintendencia Financiera y el
  conjunto de datos abierto de datos.gov.co (Socrata, `32sa-8pi3`). Cada fuente devuelve la TRM vigente
  para una fecha; si la principal falla y la opción de respaldo está activa, se consulta la otra. Si las
  dos fallan no se escribe nada: se registra el error en la compañía y en el log, y el cron sigue.
- **Reglas:** una tasa por día calendario (también fines de semana y festivos, con la TRM vigente ese
  día); idempotente; las tasas escritas a mano se respetan salvo que la compañía active la sobrescritura.
- **Permisos:** la configuración y el asistente de histórico son solo para administradores de
  contabilidad; el cron usa `sudo()` acotado a las compañías en COP con la opción activa.
- **Pruebas:** simulan siempre `requests` (`startPatcher`); nunca llaman a las fuentes reales.
