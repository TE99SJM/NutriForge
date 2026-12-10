# Roadmap

Each version is built on its own branch (`release/vX.Y.Z`) and merged to `main` only after the owner approves it.
Rollback means redeploying the previous tag. The database is backed up automatically before each migration (planned for v0.2).

| Version | Theme | Main deliverables | Status |
|---|---|---|---|
| 0.1 | Foundation | Repo + CIDER docs, Docker, USDA import (SR Legacy + Foundation), schema, searchable ingredient library, units and portions, source and missing-value tracking, custom ingredients, DRI data, backup/restore | Implemented; awaiting host test |
| 0.2 | Profiles & targets | People and profiles, DRI-based targets, macro target forms, allergies and exclusions | Planned |
| 0.3 | Optimization engine | HiGHS model (SPEC §7): three-layer weights, hard constraints, discrete counts, locks, infeasibility explanations, alternatives, deterministic mode, generator UI | Planned |
| 0.4 | Recipes | Recipes from ingredients, raw and cooked handling with USDA yields and retention, optimize the quantities inside a recipe | Planned |
| 0.5 | Meal plans | Daily and weekly plans, variety and repetition penalties, shopping lists, history | Planned |
| 0.6 | Pantry & cost | Pantry stock, prices, budget constraints, optional Grocy link | Planned |
| 0.7 | Household | Optional login, multiple users, audit log, settings export | Planned |
| 0.8 | More data | FNDDS, Branded Foods (barcodes), optional Open Food Facts import | Planned |
| 0.9 | Optional AI | Ollama for recipe wording, names and natural-language requests turned into constraints; nutrient numbers always come from the database | Planned |
| 1.0 | Release | Hardening, accessibility audit, documentation, performance, backup scheduling | Planned |
