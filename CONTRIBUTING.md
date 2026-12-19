# Contributing

Thanks for helping improve these modules. This guide keeps changes easy to review and safe to release.

## Before you start

- Search the [existing issues](https://github.com/EclosionIT/odoo-apps/issues) first. For a larger
  change, open an issue to agree on the approach before writing code.
- Work on a branch created from the series branch you target (`19.0` or `20.0`), e.g.
  `fix/eclo_trm_colombia-weekend-rate`.

## Making a change

1. Keep it small: one change per pull request, without unrelated reformatting or renames.
2. Add a test. Every fix comes with a test that fails without it; tests never call external services
   (mock the HTTP layer instead).
3. Bump the module `version` in `__manifest__.py` (`<series>.MAJOR.MINOR.PATCH`) and add an entry to the
   module's `CHANGELOG.md` ([Keep a Changelog](https://keepachangelog.com/en/1.1.0/)).
4. User-facing strings are in English. Regenerate `i18n/<module>.pot` and update `i18n/es.po` when they
   change.
5. Run the checks locally:

   ```bash
   make setup                      # once per clone
   make lint
   make test MODULES=<module>
   ```

## Commits and pull requests

- Commit messages and the PR title follow [Conventional Commits](https://www.conventionalcommits.org/):
  `type(module): description`, e.g. `fix(eclo_trm_colombia): keep manual rates on weekends`. A local
  `commit-msg` hook and the CI check it.
- Fill in the pull request template. A PR is merged with one approval and the `ci / result` check green.
- A change that applies to both series is ported with a separate PR using `git cherry-pick -x`.

## Code style

The pre-commit hooks (black, ruff, pylint-odoo) define the style. Follow the
[OCA guidelines](https://github.com/OCA/odoo-community.org/blob/master/website/Contribution/CONTRIBUTING.rst)
for module structure. Do not reorder the imports in `__init__.py` files: in Odoo the import order is the
load order.

## License

By contributing you agree that your contribution is licensed under the LGPL-3, the license of this
repository.
