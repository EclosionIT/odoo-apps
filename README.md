# Eclosion IT Odoo Apps

[![CI](https://github.com/EclosionIT/odoo-apps/actions/workflows/ci.yml/badge.svg?branch=19.0)](https://github.com/EclosionIT/odoo-apps/actions/workflows/ci.yml?query=branch%3A19.0)
[![License: LGPL-3](https://img.shields.io/badge/license-LGPL--3-blue.svg)](LICENSE)
[![Odoo 19.0](https://img.shields.io/badge/Odoo-19.0-714B67.svg)](https://github.com/EclosionIT/odoo-apps/tree/19.0)
[![Odoo 20.0](https://img.shields.io/badge/Odoo-20.0-714B67.svg)](https://github.com/EclosionIT/odoo-apps/tree/20.0)

Free and open source Odoo modules by [Eclosion IT](https://eclosionit.com), an Odoo partner in Colombia.
They are published on the [Odoo Apps Store](https://apps.odoo.com/apps/modules/browse?author=Eclosion%20IT)
and work on Odoo Community, Enterprise and Odoo.sh.

## Modules

| Module | Summary | Depends on |
|---|---|---|
| [`eclo_trm_colombia`](eclo_trm_colombia/) | Daily official USD/COP exchange rate (TRM) from Superfinanciera, with datos.gov.co backup and history load | `account` |

## Branches

There is one branch per Odoo series: [`19.0`](https://github.com/EclosionIT/odoo-apps/tree/19.0) and
[`20.0`](https://github.com/EclosionIT/odoo-apps/tree/20.0) (default). Use the branch that matches your
Odoo version.

## Installation

1. Add this repository to your addons path, for example as a git submodule on the branch of your series:

   ```bash
   git submodule add -b 19.0 https://github.com/EclosionIT/odoo-apps.git odoo-apps
   ```

2. Restart Odoo, update the apps list and install the module from **Apps**.

Python dependencies are listed in each module's `__manifest__.py` (`external_dependencies`).

## Development

Requirements: Docker and `pre-commit`.

```bash
make setup                                   # install the pre-commit hooks (once per clone)
make lint                                    # same checks as the CI Lint job
make test MODULES=eclo_trm_colombia          # clean database, install and run the module tests
make up ODOO_PORT=8079 && make down          # local Odoo for manual testing
```

The CI runs the same lint and tests on every pull request; the required check is `ci / result`.

## Contributing

Issues and pull requests are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) first.
Security issues: see [SECURITY.md](SECURITY.md).

## Support

Bug reports go to [GitHub issues](https://github.com/EclosionIT/odoo-apps/issues). For implementation,
Colombian localization or custom development, write to
[info@eclosionit.com](mailto:info@eclosionit.com).

## License

Copyright 2026 Eclosion IT. Licensed under the
[GNU Lesser General Public License v3](LICENSE) (LGPL-3). See [COPYRIGHT](COPYRIGHT).

Odoo is a trademark of Odoo S.A. This project is not affiliated with or endorsed by Odoo S.A.
