# Solver spike results

Script: [`research/solver_spike.py`](solver_spike.py). This is research code only and is not used by the app.
Run on 2026-12-09 in the build sandbox. It used Python 3.14 with highspy 1.16.1, OR-Tools 9.15.6755, PuLP 4.3.1 and SciPy 1.18.1.

## Model
The spike solves one daily-plan MILP over 380 USDA SR Legacy foods: up to 40 raw or cooked foods from each of 11 categories,
each with complete energy, protein, fat and carbohydrate values. It has:
- continuous grams per food (≤ 400 g), a binary "used" variable, and at most 10 foods;
- eggs as an integer count of 50 g;
- a 2,400–2,800 kcal energy range, protein ≥ 56 g, fat at 20–35% and carbohydrate at 45–65% of energy, and fiber ≥ 30 g;
- seven total-scope ULs (calcium, iron, zinc, selenium, manganese, phosphorus, copper) and sodium ≤ 2,300 mg;
- an objective that is the capped, concave piecewise coverage of 22 micronutrients (adult male 31–50 targets), the same as SPEC §7.3.

## Results (same model, same machine)

| Stack | Build (s) | Solve (s) | Objective | Same answer on repeat | Install size |
|---|---|---|---|---|---|
| highspy (HiGHS, direct) | 0.012 | 0.162 | 0.55407 | yes | ~7.7 MB |
| PuLP 4.3 → HiGHS | 0.037 | 0.173 | 0.55407 | yes | PuLP + highspy |
| OR-Tools pywraplp → SCIP | 0.022 | 0.189 | 0.55407 | yes | ~80 MB |
| OR-Tools pywraplp → CBC | 0.015 | 0.036 | 0.55407 | yes | ~80 MB |
| SciPy `milp` (HiGHS inside) | — | — | — | — | ~110 MB; same engine with a less flexible API, not timed separately |

All four solver stacks reached the same optimum, and each gave identical quantities on repeated solves.

## Findings
1. Speed does not decide the choice. Every stack solves a realistic daily problem in under 0.2 s.
2. Decision: use HiGHS through highspy, behind a thin solver-adapter interface.
   It has an MIT license, the smallest footprint, LP duals and MIP support, and deterministic options (`threads=1`, `random_seed=0`).
   OR-Tools (Apache-2.0) can be added later through the same adapter if CP-SAT is ever needed.
3. PuLP 4 changed its API (`LpVariable` became `prob.add_variable`) and no longer bundles CBC, so it adds a moving
   dependency without much benefit.
4. Realism matters more than the solver. The optimal day was 400 g of each of three strawberry yogurts and 280 g of egg yolk.
   SPEC §7.1 therefore requires realistic per-food caps, near-duplicate groups (one item per group, such as "Greek yogurt") and category caps.
