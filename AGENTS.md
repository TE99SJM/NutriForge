# Agent instructions (NutriForge)

Use the CIDER workflow (Clarify, Inscribe, Divide, Execute, Review) from https://github.com/TE99SJM/CIDR for all coding work.

## Where things are
- `SPEC.md`: requirements, schema, scoring math and acceptance checks. Update it before changing behavior.
- `docs/research.md`: Clarify notes. `docs/tickets.md`: tickets with dependencies. `docs/review/`: one review per version.
- `backend/nutriforge/`: FastAPI app. `catalog.py` holds the nutrient rules, `dri.py` the reference values, `importer/fdc.py` the USDA import,
  `services/` the domain logic, `api/routes.py` the HTTP layer, and `migrations/` the Alembic scripts.
- `frontend/`: React + TypeScript (Vite). `scripts/`: the fixture builder and UI smoke test. `research/`: solver spike (not app code).

## Non-negotiable rules
1. Never fabricate nutrient data. A missing measurement has no row and is shown as unknown. Zero only means measured zero.
2. Never merge raw and cooked records. Never compute energy from macros. Never convert vitamin A IU to RAE.
3. Hard constraints (allergies, exclusions, locks, total-scope ULs) are never relaxed or traded against score.
4. AI (Ollama) is optional and never produces nutrient numbers or acts as the optimizer.
5. Do not claim a test passed unless it was run. Record the evidence in `docs/review/vX.Y.Z.md`.

## Versions and branches
- Each version is built on `release/vX.Y.Z` and kept off `main` until the owner approves. Every version gets a row in `VERSION.csv`,
  a `CHANGELOG.md` entry and, if the schema changes, a new Alembic revision (never edit a released revision).
- Commit trailer: `Co-authored-by: Perplexity <noreply@perplexity.ai>`.

## Checks to run before review
```
cd backend && python -m pytest -q                       # unit + API tests on the real-data fixture
NUTRIFORGE_FULL_FDC_DIR=/path python -m pytest -m fulldata   # optional full USDA import
cd frontend && npm run build                            # type check + production build
python scripts/ui_smoke.py http://localhost:8090        # phone, tablet and desktop layout check (needs playwright)
```
Update `docs/cider/command-catalog.csv` when adding reusable commands.
