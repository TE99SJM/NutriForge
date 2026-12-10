# NutriForge

NutriForge is a self-hosted, open-source meal planner that generates meals by mathematical optimization over measured nutrient data.
It is built around three layers of weights (micronutrients, macronutrients, ingredient preferences), and every nutrient number comes from USDA FoodData Central or from values you enter yourself. Nothing is estimated by AI.

Current version: 0.1.0 (Foundation). This release contains the data foundation: a local copy of USDA FoodData Central, a searchable ingredient library,
portions and units, custom label ingredients, reference intakes, and backups. The meal generator arrives in v0.3 (see [ROADMAP.md](ROADMAP.md)).

## What v0.1 does
- Imports USDA SR Legacy (7,793 foods) and Foundation Foods (498 foods) into a local database. After that it works with no internet connection.
- Shows "not measured" separately from a measured 0. Missing values are never filled in.
- Keeps raw and cooked foods as separate records (for example, "Broccoli, raw" and "Broccoli, cooked, boiled").
- Scales any food by grams, ounces or USDA household portions (for example, 2 large eggs = 100 g).
- Searches and filters by name, category, raw or cooked, source and data completeness, and sorts by any nutrient per 100 g or per 100 kcal.
- Lets you add custom ingredients from a Nutrition Facts label, and compare up to 6 foods side by side.
- Shows Dietary Reference Intakes for 20 life stages, including which upper limits apply to food and which apply only to supplements.
- Creates verified backups that you can copy to your NAS.

## Install on your Ubuntu server (Docker)

1. Get the code. SSH into the server and run:
   ```bash
   git clone https://github.com/TE99SJM/NutriForge.git
   cd NutriForge
   git checkout release/v0.1.0        # the test branch; main stays unchanged until you approve
   ```
2. Optional settings. Copy the example file and edit it, for example to change the port or put the data on your NAS:
   ```bash
   cp .env.example .env
   nano .env
   ```
   `NUTRIFORGE_PORT` is the port you open in the browser (default 8090). `NUTRIFORGE_DATA_PATH` is the folder holding the database, USDA files and backups (default `./data`).
3. Let the container write to the data folder (the container runs as user 1000):
   ```bash
   mkdir -p data && sudo chown -R 1000:1000 data
   ```
4. Start it:
   ```bash
   docker compose up -d --build
   ```
   On first start, NutriForge downloads the two USDA archives (about 30 MB total) into `data/imports` and imports them. This takes about 20 seconds after the download finishes.
   Watch the progress with `docker compose logs -f`. Look for `done: 7793 foods`.
5. Open `http://SERVER-IP:8090` on your PC, or `http://SERVER-TAILSCALE-NAME:8090` on your phone over Tailscale.

### Portainer
Go to Stacks → Add stack → Repository. Use the URL `https://github.com/TE99SJM/NutriForge`, the reference `refs/heads/release/v0.1.0` and the compose path `compose.yaml`.
Add environment variables if you want (same names as `.env.example`). Note that Portainer stores relative volumes inside its own folder, so for a predictable location set
`NUTRIFORGE_DATA_PATH` to an absolute path such as `/srv/nutriforge/data`, and run `sudo chown -R 1000:1000` on it.

### Fully offline install
On any computer with internet, download these two files:
- https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_sr_legacy_food_csv_2018-04.zip
- https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_foundation_food_csv_2026-10-29.zip

Copy them into `data/imports/` on the server. Set `NUTRIFORGE_ALLOW_DOWNLOAD=false` in `.env`, then run `docker compose up -d --build`.
The import uses the local files and makes no network requests.

## Everyday tasks

| Task | Command (run in the NutriForge folder) | What it does |
|---|---|---|
| See status | `docker compose ps` | Shows whether the container is running and healthy |
| View logs | `docker compose logs -f` | Live log output; press Ctrl+C to stop watching |
| Back up now | `docker compose exec nutriforge nutriforge backup` | Writes a verified copy to `data/backups/` (the Data & backups page has a button too) |
| Update USDA data | `docker compose exec nutriforge nutriforge import-fdc all` | Re-imports the datasets. It is safe to repeat, and your custom foods and aliases are kept |
| Stop | `docker compose down` | Stops the app. Your data in `./data` is kept |

### Restore a backup
Restoring replaces the current database, so stop the app first. NutriForge saves a "pre-restore" safety copy automatically.
```bash
docker compose stop nutriforge
ls data/backups                                   # pick a file name
docker compose run --rm nutriforge nutriforge restore nutriforge-YYYYMMDD-HHMMSS-XXXXXX.db --yes
docker compose start nutriforge
```

### Roll back to the previous version
```bash
docker compose down
git checkout <previous-tag-or-branch>
docker compose up -d --build
```
If the new version changed the database, restore the backup you made before upgrading (see above).

## Development
```bash
cd backend && python -m venv .venv && . .venv/bin/activate && pip install -e ".[test]"
python -m pytest -q                       # 32 tests on real USDA rows
NUTRIFORGE_DATA_DIR=./data nutriforge serve --port 8090
cd ../frontend && npm ci && npm run dev   # http://localhost:5173, proxies /api to :8090
```
The API docs are at `/api/docs`. Read [AGENTS.md](AGENTS.md) and [SPEC.md](SPEC.md) before changing anything.

## Data sources and license
- Nutrient data: U.S. Department of Agriculture, Agricultural Research Service. FoodData Central. fdc.nal.usda.gov (CC0 1.0).
- Reference values: National Academies of Sciences, Engineering, and Medicine (2019), Dietary Reference Intakes summary tables.
- Code: MIT (see [LICENSE](LICENSE)).

NutriForge provides general nutrition information. It is not medical advice.
