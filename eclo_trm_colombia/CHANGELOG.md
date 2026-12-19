# Changelog

All notable changes to this module are documented in this file. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and versions follow
`<Odoo series>.MAJOR.MINOR.PATCH`.

## [20.0.1.0.1] - 2026-12-19

### Changed

- The manifest website points to the module page on eclosionit.com.

## [20.0.1.0.0] - 2026-12-19

Same features as 19.0.1.0.0, for Odoo 20 (access rights in `security/ir.access.csv`). Odoo 20
applies a currency rate from the day after its date, so the TRM valid on a day is stored on the
day before, as the Enterprise rate providers do.

### Added

- Daily scheduled action that writes the official TRM as the USD rate of every company whose
  currency is the Colombian peso, one rate per calendar day.
- Superintendencia Financiera web service as main source and datos.gov.co as backup, with bounded
  timeouts and retries.
- Settings block with source, backup, overwrite of manual rates, last result and "Update now".
- "Load TRM History" wizard to load a date range from datos.gov.co.
- "TRM Source" on currency rates; rates edited by hand are never replaced unless requested.
- Spanish translation.
