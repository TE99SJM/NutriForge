# Divide: development tickets (CIDER step 3)

Status values: done (implemented and verified in v0.1), pending-host (implemented; it needs the real server), planned.
Every v0.1 acceptance check is covered by a test or script named in SPEC §11.

## v0.1 Foundation

| ID | Title | Depends on | Acceptance checks | Status |
|---|---|---|---|---|
| T01 | Repository structure, CIDER docs, VERSION.csv | — | Docs from the request exist; VERSION.csv lists 0.1.0 | done |
| T02 | Database schema and migration | T01 | `alembic upgrade head` creates all SPEC §6 v0.1 tables; FTS5 table on SQLite | done |
| T03 | Canonical nutrient catalog and DRI reference data | T02 | Resolution rules and provenance unit-tested; 20 life stages seeded; scoped ULs | done |
| T04 | USDA importer (SR Legacy + Foundation) | T02, T03 | Values equal the CSV exactly (A1); a partial archive is rejected; re-import is idempotent; a newer release supersedes; offline import (A12) | done |
| T05 | Raw/cooked classification and portions | T04 | Raw and cooked kept separate (A3); countable portions; portion amount > 1 handled | done |
| T06 | Unit conversion and scaling | T05 | Mass units exact; volume only via portions; 2 large eggs = 100 g (A2); unknown stays unknown | done |
| T07 | Search and filters | T04 | FTS5 ranking ("egg raw" → Egg first); category, state, source, completeness and nutrient filters; per-100 g and per-100 kcal sorting | done |
| T08 | Custom ingredients and label entry | T03 | Per-serving → per-100 g; blank = unknown (A4); USDA foods read-only; duplicate as custom | done |
| T09 | REST API | T04–T08 | Endpoints in SPEC §9 covered by tests; OpenAPI at /api/docs | done |
| T10 | Web UI: library, detail, compare, custom form, data page, DRI page | T09 | Builds with `tsc`; no horizontal overflow at 390/412/820/1440 px; no console errors (A15) | done |
| T11 | Backup and restore | T02 | Verified backup; restore round trip with a safety backup (A16) | done |
| T12 | Docker image and Compose | T09, T10 | Image builds; healthcheck passes; data persists in ./data (A14); auto-import on first start | pending-host (Docker is not available in the build sandbox; the packaged install was verified) |
| T13 | Review v0.1 | all | docs/review/v0.1.0.md lists the evidence and open items | done |

## v0.2 Profiles and targets (planned)
| ID | Title | Depends on | Acceptance checks |
|---|---|---|---|
| T20 | Profiles (life stage, sex, age, weight, activity) | v0.1 | CRUD; targets prefilled from DRIs; user overrides stored with their source |
| T21 | Macro target editor (g/day, % kcal, g/kg, g/meal, ranges, soft/mandatory) | T20 | All five forms convert to a canonical range; validation explains conflicts |
| T22 | Allergies and exclusions | T20 | Allergen tags derived from category and keywords, marked unconfirmed; user confirmation; exclusion list |

## v0.3 Optimization engine (planned, highest priority after v0.2)
| ID | Title | Depends on | Acceptance checks |
|---|---|---|---|
| T30 | Solver adapter + HiGHS backend | v0.2 | Deterministic: the same inputs give byte-identical output (A11) |
| T31 | Model builder per SPEC §7 | T30 | Changing each layer weight changes the result in the expected direction (A5); no reward above 100% |
| T32 | Hard constraints | T31 | Allergens and exclusions never appear (A6); required foods appear (A7); locks hold (A8); total-scope ULs hold and scoped ULs are not applied (A9) |
| T33 | Infeasibility explanation | T31 | An elastic model names the conflicting constraints (A10) |
| T34 | Alternatives (no-good cuts) | T31 | k distinct results, ranked |
| T35 | Generator UI with weight sliders and explanations | T31–T34 | Mobile-usable; shows coverage, binding constraints and unknown flags |

## Later versions
See ROADMAP.md for v0.4 recipes, v0.5 plans and shopping lists, v0.6 pantry and cost, v0.7 multi-user and audit, v0.8 more datasets,
v0.9 optional Ollama and v1.0 hardening.
