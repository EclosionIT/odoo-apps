## What changes and why

<!-- PR title in Conventional Commits: type(module): description. -->

## Checklist

- [ ] Tests: every fix has a test that failed before it; the tests of the changed module pass locally
      (`make test MODULES=<module>`) or in CI.
- [ ] Version: `version` bumped in the `__manifest__.py` of each changed module (`<series>.x.y.z`) with an
      entry in its `CHANGELOG.md`.
- [ ] Translations: `i18n/<module>.pot` regenerated and `i18n/es.po` updated if user-facing strings changed.
- [ ] Migration: a script in `migrations/<version>/` if existing data changes, or an explanation of why
      none is needed.
- [ ] Views: screenshots before and after if a view changes.
- [ ] No personal data, customer data or secrets.
- [ ] If the change applies to the other series: a separate PR with `git cherry-pick -x` to that branch.

## How to test

<!-- Modules to install and the steps to check the change. -->
