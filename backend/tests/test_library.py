"""Search, filters, custom ingredients, aliases, DRIs, backups and the API surface."""
from __future__ import annotations

import pytest


def test_search_ranks_whole_word(client):
    r = client.get("/api/foods", params={"q": "egg raw"}).json()
    assert r["items"][0]["name"].startswith("Egg,")


def test_search_aliases_and_filters(client, fid):
    i = fid(168462)
    client.post(f"/api/foods/{i}/aliases", json={"alias": "palak"})
    r = client.get("/api/foods", params={"q": "palak"}).json()
    assert [x["id"] for x in r["items"]] == [i]
    r = client.get("/api/foods", params={"data_type": "foundation_food"}).json()
    assert r["total"] == 4


def test_nutrient_sort_and_density_exclude_unknowns(client):
    r = client.get("/api/foods", params={"nutrient": "vitamin_c", "sort": "nutrient", "limit": 200}).json()
    vals = [x["per_100g"]["vitamin_c"]["value"] for x in r["items"]]
    assert vals == sorted(vals, reverse=True) and None not in vals
    r = client.get("/api/foods", params={"nutrient": "protein", "sort": "density"}).json()
    assert r["total"] > 0
    assert client.get("/api/foods", params={"nutrient": "nope"}).status_code == 422


def test_custom_label_ingredient_per_serving(client):
    body = {"name": "Brand X protein bar", "basis": "per_serving", "serving_grams": 50, "serving_label": "bar",
            "serving_countable": True, "entry": "label",
            "nutrients": {"energy_kcal": {"value": 200}, "protein": {"value": 20}, "sodium": {"value": 0.15, "unit": "g"},
                          "vitamin_c": {"value": 0}, "iron": None}}
    r = client.post("/api/foods", json=body)
    assert r.status_code == 201, r.text
    d = r.json()
    n = {x["key"]: x for x in d["nutrients"]}
    assert n["energy_kcal"]["per_100g"] == pytest.approx(400) and n["energy_kcal"]["provenance"] == "label"
    assert n["sodium"]["per_100g"] == pytest.approx(300)  # 0.15 g per 50 g -> 300 mg / 100 g
    assert n["vitamin_c"]["status"] == "zero"
    assert n["iron"]["status"] == "missing"  # blank on label -> unknown, never 0
    assert d["portions"][0]["gram_weight"] == 50 and d["portions"][0]["is_countable"]
    assert client.get("/api/foods", params={"q": "brand x"}).json()["total"] == 1
    body["name"] = "Brand X bar v2"
    assert client.put(f"/api/foods/{d['id']}", json=body).json()["name"] == "Brand X bar v2"
    assert client.delete(f"/api/foods/{d['id']}").status_code == 204
    assert client.get(f"/api/foods/{d['id']}").status_code == 404


def test_custom_validation(client):
    assert client.post("/api/foods", json={"name": "x", "nutrients": {"protein": {"value": -1}}}).status_code == 422
    assert client.post("/api/foods", json={"name": "x", "basis": "per_serving"}).status_code == 422
    assert client.post("/api/foods", json={"name": "x", "nutrients": {"bogus": {"value": 1}}}).status_code == 422


def test_usda_foods_are_read_only_but_duplicable(client, fid):
    i = fid(171287)
    assert client.put(f"/api/foods/{i}", json={"name": "hack"}).status_code == 403
    assert client.delete(f"/api/foods/{i}").status_code == 403
    d = client.post(f"/api/foods/{i}/duplicate").json()
    assert d["is_custom"] and "(custom copy)" in d["name"]
    assert len(d["portions"]) >= 1
    egg = {x["key"]: x["per_100g"] for x in client.get(f"/api/foods/{i}").json()["nutrients"]}
    dup = {x["key"]: x["per_100g"] for x in d["nutrients"]}
    assert egg == dup  # same knowns, same unknowns


def test_user_portion_and_state_override(client, fid):
    i = fid(168877)
    p = client.post(f"/api/foods/{i}/portions", json={"label": "my scoop", "gram_weight": 45}).json()
    assert p["gram_weight"] == 45 and p["origin"] == "user"
    d = client.put(f"/api/foods/{i}/state", json={"preparation_state": "cooked"}).json()
    assert d["preparation_state"] == "cooked" and d["state_basis"] == "user"


def test_dri_reference_values(client):
    r = client.get("/api/dri", params={"life_stage": "male_19_30"}).json()
    v = {(x["nutrient_key"], x["kind"]): x for x in r["values"]}
    assert v[("vitamin_c", "RDA")]["value"] == 90
    assert v[("magnesium", "UL")]["scope"] == "supplemental_only"
    assert v[("copper", "RDA")]["value"] == pytest.approx(0.9) and v[("copper", "RDA")]["unit"] == "mg"
    assert ("sodium", "UL") not in v and v[("sodium", "CDRR")]["value"] == 2300
    assert r["amdr"]["protein"] == [10, 35]
    r = client.get("/api/dri", params={"life_stage": "pregnancy_19_30"}).json()
    v = {(x["nutrient_key"], x["kind"]): x["value"] for x in r["values"]}
    assert v[("iron", "RDA")] == 27 and v[("folate_dfe", "RDA")] == 600
    assert len(client.get("/api/dri/life-stages").json()) == 20


def test_backup_and_restore_round_trip(client, loaded):
    """Acceptance 23.16: backup, change data, restore -> change is gone, safety backup kept."""
    from nutriforge import db
    from nutriforge.services import backup

    b = client.post("/api/backups").json()
    assert b["foods"] == 18
    client.post("/api/foods", json={"name": "after backup"})
    db.get_engine().dispose()
    res = backup.restore_backup(loaded.resolved_database_url, loaded.backups_dir / b["name"], loaded.backups_dir)
    assert res["safety_backup"] and res["foods"] == 18
    db.init_engine(loaded.resolved_database_url)
    assert client.get("/api/foods", params={"q": "after backup"}).json()["total"] == 0
    names = [x["name"] for x in client.get("/api/backups").json()]
    assert any("pre-restore" in n for n in names)


def test_restore_rejects_non_database(loaded, tmp_path):
    from nutriforge.services import backup

    bad = tmp_path / "x.db"
    bad.write_text("hello")
    with pytest.raises(backup.BackupError):
        backup.restore_backup(loaded.resolved_database_url, bad, loaded.backups_dir)


def test_status_endpoints(client):
    h = client.get("/api/health").json()
    assert h["status"] == "ok" and h["offline_ready"] and h["food_total"] == 18
    assert len(client.get("/api/nutrients").json()) > 50
    assert any(c["foods"] for c in client.get("/api/categories").json())
    assert len(client.get("/api/sources").json()) == 2
    assert client.get("/api/imports").json()["runs"][0]["status"] == "ok"
    assert client.get("/api/docs").status_code == 200


def test_spa_is_served(loaded, tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from nutriforge import config
    from nutriforge.main import create_app

    static = tmp_path / "static"
    (static / "assets").mkdir(parents=True)
    (static / "index.html").write_text("<html>nf</html>")
    monkeypatch.setenv("NUTRIFORGE_STATIC_DIR", str(static))
    config.get_settings.cache_clear()
    with TestClient(create_app(run_bootstrap=False)) as c:
        assert c.get("/library/123").text == "<html>nf</html>"
        assert c.get("/api/nope").status_code == 404
        assert c.get("/api/health").status_code == 200
