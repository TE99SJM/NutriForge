# NutriForge technical specification

Version of this document: 0.1.0 (covers the whole product; v0.1 scope is marked).
Workflow: CIDER — Clarify ([docs/research.md](docs/research.md)), Inscribe (this file),
Divide ([docs/tickets.md](docs/tickets.md)), Execute (code), Review ([docs/review/](docs/review/)).

## 1. Purpose

NutriForge is an open-source, self-hosted web application that builds meals, recipes and meal
plans by mathematical optimization over measured nutrient data. It uses a three-layer weighting
model (micronutrients, macronutrients, ingredient preferences). The core rule is that nutrient numbers
come from measured data (USDA FoodData Central or values the user enters). They never come from AI estimates.

## 2. Goals and non-goals

Goals
- G1: Accurate, traceable nutrient values with an explicit difference between "not measured" and "measured zero".
- G2: Hierarchical, user-weighted, deterministic meal optimization with explicit hard constraints (v0.3).
- G3: Fully self-hosted and offline after the first data import. No paid APIs and no required AI.
- G4: Responsive on phones, tablets and desktops. Docker Compose deployment, works with Portainer.

Non-goals
- Medical diagnosis, clinical nutrition therapy, or infant feeding plans.
- Estimating nutrients that the source data does not contain.
- Multi-tenant SaaS hosting.

## 3. Users and environment

- One household (several people and profiles from v0.2) on a home server: Ubuntu, Docker, Portainer,
  GTX 1660 Super, Tailscale for remote access, Ollama installed, optional NAS storage.
- Clients: Windows browsers, iPhone Safari, Android Chrome, tablets.
- The GPU and Ollama are used only by optional AI features (v0.9). Nothing in the core needs a GPU.

## 4. Architecture

| Layer | Choice | Reason |
|---|---|---|
| API / server | Python 3.12, FastAPI, Uvicorn | Typed, fast, OpenAPI docs; Python has the best optimization libraries |
| Database | SQLite (WAL) by default via SQLAlchemy 2; PostgreSQL URL accepted | Zero-ops for one household; a single file is easy to back up to a NAS |
| Migrations | Alembic (run automatically at start) | Safe schema upgrades between versions |
| Search | SQLite FTS5 (bm25) with a LIKE fallback | Built in, offline, no extra service |
| Optimizer (v0.3) | HiGHS via `highspy`, behind a solver-adapter interface | MIT license, small, fast MILP, deterministic (see research/results.md) |
| Web UI | React 18 + TypeScript + Vite, plain CSS, mobile-first | Small bundle (63 kB gzip), no UI framework lock-in |
| Packaging | One container (Node build stage → python:3.12-slim), non-root uid 1000 | Simple Portainer stack, one port |
| AI (v0.9, optional) | Ollama HTTP API, local only | Only for wording and suggestions, never for nutrient numbers |

Data directory (`/data` in the container):
`nutriforge.db` (database), `imports/` (USDA archives, kept for offline re-import), `backups/`.

## 5. Nutrition data

### 5.1 Sources
- Primary: USDA FoodData Central (FDC), license CC0. v0.1 imports SR Legacy (2018-04, 7,793 foods) and
  Foundation Foods (2026-10-29 release, 498 `foundation_food` records). Only rows with
  `data_type == foundation_food` are imported from the Foundation archive. Its sample and sub-sample rows are skipped.
- Later (v0.8): FNDDS (survey foods) and Branded Foods as optional datasets. Open Food Facts stays optional
  because its ODbL share-alike license affects redistribution of derived databases.
- Custom ingredients and label entry (v0.1).

### 5.2 Import rules
1. Archives are validated before writing. `food.csv`, `food_nutrient.csv`, `nutrient.csv`, `food_portion.csv`,
   `measure_unit.csv` and `food_category.csv` must all be present. During research, a stale USDA CDN copy was
   missing `food.csv`. Such archives are rejected with an explanation.
2. Each USDA record becomes one `food`. Raw and cooked records are never merged.
3. Blank amounts are skipped. A missing nutrient means no row. Zero is stored only where USDA published zero.
4. Re-import is idempotent and updates by `fdc_id`. Foods that are absent from a newer release are marked
   `is_current = false` rather than deleted, so saved meals keep working. User aliases, user portions and
   user state overrides are preserved.
5. A catalog rule may read an FDC nutrient id only when its published unit matches the expected unit.
   If the units do not match, the id is ignored rather than mis-scaled.
6. Each import records a `data_source` (release, archive SHA-256, license, citation) and an `import_run`.
7. Archives are found in `DATA_DIR/imports`, at a given path, or downloaded from
   `https://fdc.nal.usda.gov/fdc-datasets/` when `NUTRIFORGE_ALLOW_DOWNLOAD=true`. After import, no network access is needed.

### 5.3 Canonical nutrient catalog
`backend/nutriforge/catalog.py` maps about 60 canonical keys to ordered FDC id rules. Each rule has a provenance label:

| Provenance | Meaning | Example |
|---|---|---|
| measured | preferred FDC id present | protein 1003 |
| alternate_id | equivalent USDA method | energy 2048/2047 (Atwater) when 1008 is absent |
| unit_converted | exact definitional conversion | vitamin D 1110 IU × 0.025 = µg |
| derived | official formula from measured parts | folate DFE = food folate + 1.7 × folic acid; EPA + DHA |
| lower_bound | never overstates the true value | total folate 1177 used as DFE |
| approximation | close surrogate | 18:3 undifferentiated (1270) used as ALA |
| label / user | entered by the user | custom ingredients |

Never-rules: energy is never computed from macros. Vitamin A IU is never converted to RAE, because the factor
depends on the carotenoid source. Missing values are never filled from "similar" foods.

### 5.4 Portions and units
- Mass units convert exactly (g, kg, mg, µg, oz, lb).
- Volume and count measures convert only through the food's own portion gram weights (USDA or user).
  NutriForge never assumes a density.
- USDA portion `amount` can be greater than 1 (Foundation, for example "2.0 tablespoon = 33.9 g"), so one unit = gram_weight / amount.
- `is_countable` marks discrete items (for example "1 large" egg = 50 g). In v0.3 these items become integer variables.

### 5.5 Raw / cooked
State is read conservatively from the USDA description. A cooking word without "raw" means cooked. "raw"
without a cooking word means raw. Anything else is unknown. Processing words such as canned, frozen and dried
are recorded as the method but do not decide the state. Users can override the state, and the override
survives re-imports.

## 6. Data model

Implemented in v0.1 (`backend/nutriforge/models.py`, migration `0001_v010`):

| Table | Key columns |
|---|---|
| data_source | key, dataset, release, archive_sha256, url, license, citation, food_count, value_count, is_current |
| import_run | dataset, archive_name, status, message, foods_added/updated/superseded |
| nutrient | id (= FDC id), name, unit, nutrient_nbr, rank |
| food_category | id (= FDC), code, description |
| food | fdc_id (unique), data_type, name, category_id, source_id, preparation_state, preparation_method, state_basis, is_custom, is_current, completeness_core |
| food_alias | food_id, alias, origin (usda_attribute / user) |
| food_nutrient | (food_id, nutrient_id) PK, amount NOT NULL, data_points, derivation_id, min, max, origin |
| food_canonical | (food_id, key) PK, value, provenance, source_nutrient_ids |
| measure_unit | id, name |
| food_portion | food_id, amount, unit_name, modifier, description, gram_weight > 0, is_countable, origin |
| dri_value | (life_stage, nutrient_key, kind) PK, value, unit, scope |
| food_fts | FTS5 virtual table (name, aliases, category), rowid = food.id |

Planned (each added by its own migration):
- v0.2: `profile` (name, life_stage, sex, age, weight_kg, height_cm, activity, energy_target_kcal), `profile_target`
  (profile_id, nutrient_key, kind min/target/max, value, unit, hard flag, source dri/user), `allergen`, `profile_allergen`,
  `food_allergen` (food_id, allergen, basis: usda_category / keyword / user, confirmed flag), `exclusion`.
- v0.3: `weight_set` (layer weights and sub-weights as JSON, version), `food_pref` (profile_id, food_id or category_id, preference 0–100,
  required, excluded, locked_grams), `generation_run` (inputs snapshot, seed, solver, solver_version, status, objective, runtime),
  `generation_result` (run_id, rank, items, totals, scores, diagnostics).
- v0.4: `recipe`, `recipe_item` (food_id, grams, state), `recipe_step`, `yield_factor` (USDA retention or yield; never invented).
- v0.5: `plan`, `plan_day`, `plan_meal`, `plan_item`, `shopping_list`.
- v0.6: `pantry_item`, `price` (food_id, unit price, store, date), budget constraint.
- v0.7: `audit_log`, `user` (optional login), `setting`.

## 7. Scoring and optimization model (implemented in v0.3; defined now)

### 7.1 Variables
- \(x_i \ge 0\): grams of food \(i\) in the meal or day.
- Countable foods: \(x_i = g_i n_i\), where \(n_i \in \mathbb{Z}_{\ge 0}\) and \(g_i\) is the portion weight (eggs come in whole eggs).
- \(y_i \in \{0,1\}\): food used. \(m_i y_i \le x_i \le M_i y_i\), where \(m_i\) is the minimum sensible serving and \(M_i\) is a realistic
  per-food cap (default: the largest USDA portion × 3, or a category cap). The research spike showed that without caps the
  optimizer picks 400 g of yogurt and 280 g of egg yolk.
- Nutrient totals \(N_k = \sum_i a_{ik} x_i / 100\), where \(a_{ik}\) is the per-100 g canonical value. Unknown \(a_{ik}\) counts as 0 for adequacy
  (a conservative lower bound) and is flagged.

### 7.2 Hard constraints (never traded against score)
Allergies and exclusions (\(y_i = 0\)), required foods (\(y_i = 1\)), locked foods and quantities (\(x_i = L_i\)), mandatory macro ranges,
energy range, total-scope ULs (\(N_k \le UL_k\)) and maximum food count. ULs whose scope is `supplemental_only`, `synthetic_only` or
`preformed_only` are not applied to total food intake. The vitamin A UL applies to retinol (key `retinol`), magnesium has no food UL, and
folate, niacin and vitamin E ULs apply only to fortificants (tracked once Branded Foods exist). Sodium uses the CDRR (2,300 mg for ages 14+)
as a soft limit by default.

When an upper-limit nutrient is unknown for a selected food, the result is marked "UL unverified for X" instead of passing silently.
A user priority of 0 removes a nutrient from the score only. It never removes its UL or any mandatory constraint.

### 7.3 Micronutrient layer
Coverage \(c_k = N_k / T_k\), where \(T_k\) is the RDA, the AI or a user target. Each nutrient score is concave, piecewise linear and capped:
\[ s_k = \sum_j \beta_j z_{kj}, \quad \sum_j z_{kj} \le c_k, \quad 0 \le z_{kj} \le w_j \]
Default segments are (width, slope): (0.5, 1.0), (0.5, 0.6). This gives no reward above 100% of the target and
diminishing returns as the target is approached. It is a linear program because the slopes decrease.
\[ S_{micro} = \frac{\sum_k p_k s_k}{\sum_k p_k \cdot s_k^{max}} \in [0,1] \]
\(p_k\) are the user's 0–100 micronutrient priorities. Sub-groups (vitamins, minerals, essential amino acids, fatty acids) get group
weights \(G_g\), so \(p_k = G_{g(k)} \cdot q_k\). Normalizing after weighting means that adding more nutrients spreads the weight rather than inflating the score.

### 7.4 Macronutrient layer
Each macro target is a range \([L_m, U_m]\). It can be given in g/day, % of kcal (converted with 4/4/9 kcal/g for protein, carbohydrate and fat,
and kept linear by expressing it against the energy variable), g/kg body weight, or g/meal. Deviations \(d_m^{-} \ge L_m - N_m\), \(d_m^{+} \ge N_m - U_m\), with \(d \ge 0\):
\[ S_{macro} = 1 - \frac{\sum_m r_m (d_m^{-} + d_m^{+}) / T_m}{\sum_m r_m} \]
Mandatory ranges become hard constraints instead. Overlapping components are not double counted. Fiber and sugars
are children of carbohydrate, and saturated fat is a child of fat (`parent` in the catalog). A child is scored only as its own term with its own
weight. Energy defaults to a hard range and is not a scored term.

### 7.5 Ingredient preference layer
The preference \(P_i \in [0,100]\) defaults to 50 (neutral), and \(\hat p_i = (P_i - 50)/50 \in [-1,1]\).
\[ S_{ing} = \frac{\sum_i \hat p_i \, e_i x_i / 100}{E_{ref}} \]
Here \(e_i\) is kcal per 100 g, and \(E_{ref}\) is the energy target, so the score is the energy-weighted share of liked foods. Preferences are separate from
nutrition quality and never change nutrient values. Required, excluded and allergy settings are hard constraints that override any preference.

### 7.6 Objective
\[ \max \; \bar W_{mi} S_{micro} + \bar W_{ma} S_{macro} + \bar W_{in} S_{ing} - \lambda_c \text{Cost} - \lambda_v \text{Repetition} - \lambda_n \sum_i y_i \]
Here \(\bar W = W / (W_{mi} + W_{ma} + W_{in})\) are the three 0–100 layer weights after normalization. If all three are 0, the run is refused.

### 7.7 Infeasibility and alternatives
- The model is first solved strictly. If it is infeasible, an elastic copy is solved in which every relaxable constraint (macro ranges, energy
  range, food count, soft ULs) gets a penalized slack. Constraints with non-zero slack are reported as the conflict, for example "protein ≥ 150 g
  and energy ≤ 1,600 kcal cannot both hold with your allowed foods". Allergies, exclusions, total-scope ULs and locks are never relaxed.
- Alternatives use no-good cuts on the \(y\) vector, \(\sum_{i \in S} y_i - \sum_{i \notin S} y_i \le |S| - 1\), or a minimum-difference variant, for k results.
- Determinism: HiGHS with `threads=1` and `random_seed=0`, foods sorted by id before the model is built, and the inputs snapshotted in `generation_run`.
  The same inputs, data release and solver version must give identical output.

### 7.8 Explanations
Every result reports each nutrient's coverage, which constraints were binding, the contribution of each layer, unknown-value flags, and
which foods supplied each nutrient. The solver adapter exposes duals and slacks for this purpose.

## 8. Reference values
NASEM DRI summary tables (2019) are stored in `dri.py`. They cover 20 life stages (infants excluded), RDA/AI, UL with scope, the sodium CDRR,
AMDRs by age band, and added sugars ≤ 25% of energy. Copper is stored in mg and chloride in mg, both converted from the table units.

## 9. API (v0.1)
Base path `/api`, with OpenAPI at `/api/docs`. Endpoints: `GET health, nutrients, categories, units, dri/life-stages, dri?life_stage=`,
`GET foods` (q, category_id, data_type, state, custom, min_completeness, nutrient, nutrient_min/max, require_known, sort=relevance|name|nutrient|density|completeness, order, limit, offset),
`GET foods/{id}`, `GET foods/{id}/scaled?quantity&unit|portion_id`, `GET compare?ids&basis=100g|kcal|portion`,
`POST/PUT/DELETE foods[/{id}]` (custom only; USDA foods return 403), `POST foods/{id}/duplicate`, `POST/DELETE foods/{id}/aliases`,
`POST foods/{id}/portions`, `PUT foods/{id}/state`, `GET sources`, `GET/POST imports`, `GET/POST backups`.
Restore is CLI-only (`nutriforge restore FILE`) because it replaces the live database.

## 10. Security and privacy
- There is no login in v0.1. NutriForge is meant for a trusted LAN or Tailscale. Do not expose it to the public internet. Optional login comes in v0.7.
- The container runs as non-root (uid 1000). Zip extraction is guarded against path traversal. All queries use parameters, and FTS input is
  tokenized and quoted.
- The only outbound network call is the optional USDA archive download.

## 11. Acceptance checks
Spec section 23 of the request is mapped to tests. Checks marked v0.1 are automated in `backend/tests` or `scripts/ui_smoke.py`.

| # | Check | Version | Evidence |
|---|---|---|---|
| A1 | Stored values equal the USDA CSV exactly | v0.1 | test_every_stored_value_matches_usda_csv |
| A2 | Portion scaling (2 large eggs = 100 g) | v0.1 | test_portion_scaling_eggs |
| A3 | Raw and cooked never combined | v0.1 | test_raw_and_cooked_are_separate_records |
| A4 | Missing ≠ zero | v0.1 | test_measured_zero_vs_missing, test_foundation_food_without_energy_is_not_zero, custom label test |
| A5 | Changing weights changes results | v0.3 | — |
| A6 | Exclusions and allergies are never violated | v0.2/v0.3 | — |
| A7 | Required foods appear | v0.3 | — |
| A8 | Locked foods and quantities are respected | v0.3 | — |
| A9 | Total-scope ULs are enforced; scoped ULs are not misapplied | v0.3 (data in v0.1) | test_dri_reference_values |
| A10 | Infeasible requests are explained | v0.3 | — |
| A11 | Reproducible with a fixed seed | v0.3 | solver spike (research/results.md) |
| A12 | Works offline after import | v0.1 | test_offline_import_never_touches_network; packaged install auto-import with downloads disabled |
| A13 | Works without Ollama | v0.1 | No AI dependency exists |
| A14 | Data persists across restarts | v0.1 | manual packaged-install restart check (docs/review/v0.1.0.md); host Docker check pending |
| A15 | Usable on phones and tablets | v0.1 | scripts/ui_smoke.py at 390, 412, 820 and 1440 px |
| A16 | Backup and restore round trip | v0.1 | test_backup_and_restore_round_trip, CLI check |

## 12. Known data gaps and limitations
Coverage counts below come from the full import of SR Legacy and Foundation Foods.

| Gap | Detail | Handling |
|---|---|---|
| Chromium, chloride | Absent from both datasets | Shown as "not measured"; they are excluded from adequacy scoring until a source exists, and users are warned when they assign a priority |
| Iodine, molybdenum, biotin | Foundation only (55 / 87 / 132 foods), none in SR | Same as above; scoring treats them as lower bounds |
| Added sugars | Absent from SR and Foundation | Label entry only; Branded Foods (v0.8) |
| Vitamin D, vitamin K, choline, vitamin E | Measured for 5,185 / 5,054 / 4,611 / 5,580 of 7,793 SR foods | Completeness shown on every food; unknown counts as 0 coverage and is flagged |
| Foundation energy | 68 Foundation foods publish no energy value | Never computed; such foods are excluded from energy-constrained optimization unless the user enters energy |
| Folate DFE | Foundation publishes total folate only | Used as a lower bound and labelled |
| Niacin | Preformed niacin only; DRIs are niacin equivalents | Coverage understates true intake (a conservative lower bound) |
| SR Legacy age | Frozen in 2018 | Prefer Foundation where both exist |
| Common names | SR "common names" vary in quality ("KFC", "Latino food") | Used only as search terms |
| Cooking changes | Nutrient changes from cooking exist only as separate USDA records | Recipes (v0.4) use cooked records or USDA retention factors and never invented factors |
| Bioavailability | Iron, zinc and others vary with diet composition | Out of scope; documented |
| DRIs | General population; infants not covered | Profiles (v0.2) let users override targets |
