"""USDA import: correctness against the source CSV, validation, idempotency, updates, offline."""
from __future__ import annotations

import csv
import shutil

import pytest
from sqlalchemy import func, select

from conftest import FND_DIR, SR_DIR, make_zip


def test_counts_and_source_metadata(session):
    from nutriforge.models import DataSource, Food

    counts = dict(session.execute(select(Food.data_type, func.count()).group_by(Food.data_type)).all())
    assert counts == {"sr_legacy_food": 14, "foundation_food": 4}
    srcs = {s.key: s for s in session.scalars(select(DataSource))}
    assert {"fdc_sr_legacy_2018-04", "fdc_foundation_2026-10-29"} <= set(srcs)
    sr = srcs["fdc_sr_legacy_2018-04"]
    assert sr.license.startswith("CC0") and "FoodData Central" in sr.citation
    assert sr.archive_sha256 and len(sr.archive_sha256) == 64


def test_every_stored_value_matches_usda_csv(session):
    """Acceptance 23.1: stored values equal the USDA source exactly (no rounding or fill-in)."""
    from nutriforge.models import Food, FoodNutrient

    for d in (SR_DIR, FND_DIR):
        foods = {r["fdc_id"] for r in csv.DictReader(open(d / "food.csv"))
                 if r["data_type"] in ("sr_legacy_food", "foundation_food")}
        expected = {}
        for r in csv.DictReader(open(d / "food_nutrient.csv")):
            if r["fdc_id"] in foods and r["amount"] != "":
                expected.setdefault((int(r["fdc_id"]), int(r["nutrient_id"])), float(r["amount"]))
        got = {(fdc, nid): amt for fdc, nid, amt in session.execute(
            select(Food.fdc_id, FoodNutrient.nutrient_id, FoodNutrient.amount)
            .join(Food, Food.id == FoodNutrient.food_id)
            .where(Food.fdc_id.in_([int(x) for x in foods])))}
        assert got == expected


def test_known_values_egg(session):
    from nutriforge.models import Food, FoodCanonical

    egg = session.scalar(select(Food).where(Food.fdc_id == 171287))
    c = {x.key: x for x in session.scalars(select(FoodCanonical).where(FoodCanonical.food_id == egg.id))}
    assert c["energy_kcal"].value == 143.0 and c["energy_kcal"].provenance == "measured"
    assert c["protein"].value == 12.56
    assert c["fat"].value == 9.51
    assert egg.preparation_state == "raw"


def test_reimport_is_idempotent(loaded):
    from nutriforge import app_state, db
    from nutriforge.models import Food, FoodNutrient, FoodPortion

    with db.session_scope() as s:
        before = (s.scalar(select(func.count()).select_from(Food)), s.scalar(select(func.count()).select_from(FoodNutrient)),
                  s.scalar(select(func.count()).select_from(FoodPortion)))
    res = app_state.run_import(loaded, "sr_legacy")
    assert res["foods_added"] == 0 and res["foods_updated"] == 14
    with db.session_scope() as s:
        after = (s.scalar(select(func.count()).select_from(Food)), s.scalar(select(func.count()).select_from(FoodNutrient)),
                 s.scalar(select(func.count()).select_from(FoodPortion)))
    assert before == after


def test_incomplete_archive_rejected(settings, tmp_path):
    """A stale/partial USDA download (no food_nutrient.csv) is refused before writing anything."""
    from nutriforge import app_state, db
    from nutriforge.importer.fdc import ImportErrorFDC
    from nutriforge.models import Food

    bad = make_zip(SR_DIR, tmp_path / f"{SR_DIR.name}.zip", drop=("food_nutrient.csv", "food.csv"))
    with pytest.raises(ImportErrorFDC):
        app_state.run_import(settings, "sr_legacy", path=bad)
    with db.session_scope() as s:
        assert s.scalar(select(func.count()).select_from(Food)) == 0


def test_newer_release_updates_and_supersedes(loaded, tmp_path):
    """Updating a dataset keeps fdc_ids stable, updates values and marks removed foods not current."""
    from nutriforge import app_state, db
    from nutriforge.models import DataSource, Food, FoodCanonical

    newer = tmp_path / "FoodData_Central_sr_legacy_food_csv_2099-01"
    shutil.copytree(SR_DIR, newer)
    rows = list(csv.DictReader(open(newer / "food.csv")))
    with open(newer / "food.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=rows[0].keys(), quoting=csv.QUOTE_ALL)
        w.writeheader()
        w.writerows(r for r in rows if r["fdc_id"] != "173468")  # salt removed in "new" release
    fn = list(csv.DictReader(open(newer / "food_nutrient.csv")))
    for r in fn:
        if r["fdc_id"] == "171287" and r["nutrient_id"] == "1003":
            r["amount"] = "12.6"
    with open(newer / "food_nutrient.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fn[0].keys(), quoting=csv.QUOTE_ALL)
        w.writeheader()
        w.writerows(fn)
    res = app_state.run_import(loaded, "sr_legacy", path=newer)
    assert res["foods_superseded"] == 1
    with db.session_scope() as s:
        salt = s.scalar(select(Food).where(Food.fdc_id == 173468))
        assert salt is not None and salt.is_current is False
        egg = s.scalar(select(Food).where(Food.fdc_id == 171287))
        assert s.get(FoodCanonical, (egg.id, "protein")).value == 12.6
        cur = s.scalars(select(DataSource).where(DataSource.dataset == "sr_legacy", DataSource.is_current)).all()
        assert [c.release for c in cur] == ["2099-01"]


def test_offline_import_never_touches_network(settings, monkeypatch):
    """Acceptance 23.12: with archives present locally, import works with networking disabled."""
    import httpx

    from nutriforge import app_state

    def boom(*a, **k):
        raise AssertionError("network used")

    monkeypatch.setattr(httpx, "stream", boom)
    monkeypatch.setattr(httpx, "get", boom)
    make_zip(SR_DIR, settings.imports_dir / f"{SR_DIR.name}.zip")
    assert app_state.run_import(settings, "sr_legacy", allow_download=True)["status"] == "ok"


def test_missing_archive_explains_where_to_put_it(settings):
    from nutriforge import app_state
    from nutriforge.importer.fdc import ImportErrorFDC

    with pytest.raises(ImportErrorFDC, match="fdc.nal.usda.gov"):
        app_state.run_import(settings, "foundation")


def test_failed_import_is_recorded(settings, tmp_path):
    from nutriforge import app_state, db
    from nutriforge.models import ImportRun

    bad = tmp_path / "FoodData_Central_sr_legacy_food_csv_2018-04.zip"
    bad.write_bytes(b"not a zip")
    with pytest.raises(Exception):
        app_state.run_import(settings, "sr_legacy", path=bad)
    with db.session_scope() as s:
        assert s.scalar(select(ImportRun.status).order_by(ImportRun.id.desc())) == "failed"
