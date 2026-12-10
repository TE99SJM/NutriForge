"""Missing vs zero, raw vs cooked, canonical resolution, scaling and units."""
from __future__ import annotations

import pytest


def test_measured_zero_vs_missing(client, fid):
    """Acceptance 23.4: a measured zero shows as zero; an unmeasured nutrient shows as missing."""
    d = client.get(f"/api/foods/{fid(171287)}").json()
    n = {x["key"]: x for x in d["nutrients"]}
    assert n["vitamin_c"]["status"] == "zero" and n["vitamin_c"]["per_100g"] == 0.0
    assert n["iodine"]["status"] == "missing" and n["iodine"]["per_100g"] is None
    assert n["added_sugars"]["status"] == "missing"


def test_foundation_food_without_energy_is_not_zero(client, fid):
    d = client.get(f"/api/foods/{fid(335245)}").json()
    n = {x["key"]: x for x in d["nutrients"]}
    assert n["energy_kcal"]["per_100g"] is None and n["energy_kcal"]["status"] == "missing"
    s = client.get(f"/api/foods/{fid(335245)}/scaled", params={"quantity": 250}).json()
    assert {x["key"]: x for x in s["nutrients"]}["energy_kcal"]["amount"] is None


def test_raw_and_cooked_are_separate_records(client, fid):
    """Acceptance 23.3: raw and cooked broccoli remain distinct foods with their own values."""
    raw = client.get(f"/api/foods/{fid(170379)}").json()
    boiled = client.get(f"/api/foods/{fid(169967)}").json()
    assert raw["id"] != boiled["id"]
    assert raw["preparation_state"] == "raw" and boiled["preparation_state"] == "cooked"
    assert boiled["preparation_method"] == "boiled"
    rv = {x["key"]: x["per_100g"] for x in raw["nutrients"]}
    bv = {x["key"]: x["per_100g"] for x in boiled["nutrients"]}
    assert rv["vitamin_c"] != bv["vitamin_c"] and rv["water"] != bv["water"]
    r = client.get("/api/foods", params={"q": "broccoli", "state": "cooked"}).json()
    assert all(i["preparation_state"] == "cooked" for i in r["items"]) and r["total"] >= 1


def test_portion_scaling_eggs(client, fid):
    """Acceptance 23.2: 2 large eggs = 2 x 50 g USDA portion weight."""
    d = client.get(f"/api/foods/{fid(171287)}").json()
    large = next(p for p in d["portions"] if p["modifier"] == "large")
    assert large["gram_weight"] == 50.0 and large["is_countable"]
    s = client.get(f"/api/foods/{d['id']}/scaled", params={"quantity": 2, "portion_id": large["id"]}).json()
    assert s["grams"] == 100.0
    n = {x["key"]: x["amount"] for x in s["nutrients"]}
    assert n["energy_kcal"] == pytest.approx(143.0) and n["protein"] == pytest.approx(12.56)
    s = client.get(f"/api/foods/{d['id']}/scaled", params={"quantity": 3}).json()  # 3 g
    assert {x["key"]: x["amount"] for x in s["nutrients"]}["protein"] == pytest.approx(0.3768)


def test_portion_with_amount_greater_than_one(client, fid):
    """Foundation portions publish e.g. '2.0 tablespoon = X g'; one tablespoon is X/2 g."""
    d = client.get(f"/api/foods/{fid(748608)}").json()
    p = next((p for p in d["portions"] if p["amount"] and p["amount"] != 1), None)
    if p is None:
        pytest.skip("fixture food has no multi-unit portion")
    s = client.get(f"/api/foods/{d['id']}/scaled", params={"quantity": 1, "portion_id": p["id"]}).json()
    assert s["grams"] == pytest.approx(p["gram_weight"] / p["amount"])


def test_mass_units_and_bad_units(client, fid):
    i = fid(171287)
    s = client.get(f"/api/foods/{i}/scaled", params={"quantity": 1, "unit": "oz"}).json()
    assert s["grams"] == pytest.approx(28.3495, rel=1e-4)
    assert client.get(f"/api/foods/{i}/scaled", params={"quantity": 1, "unit": "cup"}).status_code == 422


def test_foundation_energy_uses_atwater_alternate(client, fid):
    d = client.get(f"/api/foods/{fid(747447)}").json()
    e = {x["key"]: x for x in d["nutrients"]}["energy_kcal"]
    assert e["per_100g"] is not None and e["provenance"] in ("measured", "alternate_id")


def test_catalog_rules():
    from nutriforge import catalog

    r = catalog.resolve({1187: 40.0, 1186: 10.0})
    assert r["folate_dfe"] == (57.0, "derived", "1187+1186")
    r = catalog.resolve({1177: 30.0})
    assert r["folate_dfe"][1] == "lower_bound"
    r = catalog.resolve({1110: 400.0})
    assert r["vitamin_d"] == (10.0, "unit_converted", "1110")
    r = catalog.resolve({1278: 0.5, 1272: 1.0})
    assert r["omega3_epa_dha"][0] == 1.5
    assert catalog.resolve({}) == {}  # nothing measured -> nothing invented
    assert "energy_kcal" not in catalog.resolve({1003: 10, 1004: 5, 1005: 20})  # never computed from macros


def test_classifier():
    from nutriforge.services.classify import classify

    assert classify("Egg, whole, raw, fresh") == ("raw", None)
    assert classify("Egg, whole, cooked, hard-boiled") == ("cooked", "hard-boiled")
    assert classify("Broccoli, cooked, boiled, drained, without salt") == ("cooked", "boiled")
    assert classify("Cheese, cheddar")[0] == "unknown"
    assert classify("Beans, snap, canned, regular pack")[0] == "unknown"
    assert classify("Salmon nuggets, breaded, frozen, heated")[0] == "cooked"


def test_units_module():
    from nutriforge.services.units import UnitError, convert_nutrient_amount, mass_to_grams, scale_per_100g

    assert mass_to_grams(1, "lb") == pytest.approx(453.59237)
    assert convert_nutrient_amount(1, "mg", "ug") == pytest.approx(1000)
    assert convert_nutrient_amount(400, "IU", "ug", "vitamin_d") == pytest.approx(10)
    with pytest.raises(UnitError):
        convert_nutrient_amount(100, "IU", "ug", "vitamin_a_rae")  # RAE depends on source
    assert scale_per_100g(None, 50) is None


def test_compare(client, fid):
    ids = f"{fid(170379)},{fid(169967)}"
    r = client.get("/api/compare", params={"ids": ids, "basis": "kcal"}).json()
    assert len(r["foods"]) == 2 and all(f["grams"] for f in r["foods"])
    for f in r["foods"]:
        e = {x["key"]: x for x in f["nutrients"]}["energy_kcal"]["amount"]
        assert e == pytest.approx(100.0)
