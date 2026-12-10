# Changelog

All notable changes are recorded here. Versions follow simple semantic versioning (see VERSION.csv).

## [0.1.0] - 2026-12-09
### Added
- USDA FoodData Central importer for SR Legacy (2018-04) and Foundation Foods (2026-10-29), with archive validation, idempotent
  re-import, release updates (superseded foods kept), checksums, license and citation tracking, and offline import from `data/imports`.
- Canonical nutrient catalog (about 60 nutrients) with provenance labels: measured, alternate method, unit-converted, derived, lower bound, approximation, label, user.
- Explicit missing versus measured-zero handling throughout the API and UI.
- Raw/cooked classification from USDA descriptions, with a user override.
- Household portions with gram weights, countable items, and mass-unit conversion. Volume units convert only via portions.
- Full-text ingredient search (SQLite FTS5) with filters for category, state, source, completeness and nutrient range, plus nutrient and nutrient-density sorting.
- Custom ingredients from a Nutrition Facts label (per serving or per 100 g), aliases, user portions, and duplicating a USDA food as a custom one.
- NASEM DRI reference values for 20 life stages, with UL scope (total, supplemental, synthetic, preformed), the sodium CDRR and AMDRs.
- Verified SQLite backup and CLI restore with an automatic safety backup.
- Responsive React web UI (library, food detail, compare, custom ingredient form, data and backups, DRI reference), with dark, light and auto themes.
- Docker image (non-root, healthcheck) and compose.yaml with a persistent `./data` volume and first-start auto-import.
- Research: app and database survey, solver spike (HiGHS chosen), and a full technical specification with the v0.3 optimization math.
