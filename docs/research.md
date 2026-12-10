# Clarify: research notes (CIDER step 1)

Date: 2026-12-09. Sources were read on that date.

## 1. Existing open-source applications

| Project | License | What it does | Gap for NutriForge |
|---|---|---|---|
| [Mealie](https://selfhostedguides.com/mealie-meal-planning/) | AGPL-3.0 | Recipe manager with a FastAPI backend and a meal planner | Nutrition is free text per recipe; no optimization |
| [Tandoor](https://freeinsteadof.com/blog/free-meal-planner) | AGPL + Commons Clause | Recipes and meal plans; nutrition via Open Food Facts | No nutrient-target optimization |
| [Grocy](https://devhandbook.io/blog/2026-09-13-self-hosted-recipe-manager-mealie-tandoor-grocy/) | MIT | Pantry, stock and shopping lists | No nutrient optimization; a possible pantry integration later |
| KitchenOwl | AGPL | Shopping lists and recipes | No nutrition engine |
| [Nutrition-Optimization](https://github.com/DerekGloudemans/Nutrition-Optimization-New) | MIT | LP diet experiment on USDA data | Script, not an app; single objective |
| [wweia-food-optimizer](https://github.com/JKesslerPhD/wweia-food-optimizer) | — | LP over WWEIA survey foods | Research code; no preferences or UI |
| [Stigler diet example (OR-Tools)](https://developers.google.com/optimization/lp/stigler_diet) | Apache-2.0 | Classic minimum-cost diet LP | Teaching example |

Conclusion: none of these combine measured nutrient data, hierarchical user weights, hard safety constraints and a self-hosted UI.
NutriForge therefore reuses the data (FDC), the solver (HiGHS) and common web tooling (FastAPI, React, SQLite), and builds only the missing part.

## 2. Food databases

| Source | License | Use |
|---|---|---|
| [USDA FoodData Central](https://fdc.nal.usda.gov/) ([API guide](https://fdc.nal.usda.gov/api-guide/), [downloads](https://fdc.nal.usda.gov/download-datasets)) | CC0 1.0 | Primary. Bulk CSV downloads imported locally; the API is not needed |
| [Open Food Facts](https://us.openfoodfacts.org/data) | ODbL (share-alike) | Optional future source for barcodes and packaged foods; kept separate because of share-alike |

USDA's suggested citation, used in the app: "U.S. Department of Agriculture, Agricultural Research Service. FoodData Central. fdc.nal.usda.gov."

Observations from the actual archives (SR Legacy 2018-04 and Foundation 2026-10-29):
- One USDA CDN copy of the Foundation zip was stale (1.1 MB, with no `food.csv` or `food_nutrient.csv`). The importer must validate archive contents.
- The Foundation archive mixes `foundation_food` with sample and sub-sample rows. Only `foundation_food` records are imported.
- SR portions use `measure_unit_id 9999` with a modifier (for example "large", 50 g). Foundation portions use real units with amounts above 1 (for example 2.0 tablespoon).
- Measured zeros are common. SR vitamin C has 3,815 zero values among 7,332 measured foods, so zero must stay distinct from missing.
- See SPEC §12 for coverage gaps (chromium, chloride, added sugars, and others).

## 3. Optimization libraries
HiGHS ([site](https://highs.info/), [PyPI](https://pypi.org/project/highspy/1.14.0/), MIT), OR-Tools ([PyPI](https://pypi.org/project/ortools/), Apache-2.0),
[PuLP](https://github.com/coin-or/PuLP) (MIT; CBC is no longer bundled in v4) and SciPy (`milp` wraps HiGHS) were compared on a real model.
The full results are in [research/results.md](../research/results.md). The choice is HiGHS via highspy.

## 4. Nutritional standards
[NASEM Dietary Reference Intakes summary tables (2019)](https://www.nationalacademies.org/read/25353/chapter/28) supply the RDA, AI, UL, CDRR and AMDR values.
Points that shape the design:
- Several ULs do not apply to total food intake. Magnesium applies to supplements only, vitamin A to preformed retinol only, and folate, niacin and vitamin E to synthetic forms only.
  Applying them to food would wrongly block healthy meals, so each UL row carries a `scope`.
- Sodium has no UL. Its CDRR (2,300 mg for ages 14+) is the "reduce if above" level.
- Saturated fat, trans fat and cholesterol are "as low as possible" (no number), and added sugars are ≤ 25% of energy.

## 5. Decisions made without asking (reasonable defaults)
- License: MIT. This is an assumption, and the owner may change it.
- Port 8090. SQLite by default. One container. No login in v0.1 (LAN or Tailscale only).
- SR Legacy and Foundation in v0.1. FNDDS and Branded Foods come later because Branded is large (over 400k foods) and mostly label-derived.
