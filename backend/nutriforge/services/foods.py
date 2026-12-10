"""Ingredient library queries, nutrient views, scaling and custom ingredients."""
from __future__ import annotations

from sqlalchemy import Float, Integer, and_, func, or_, select, text
from sqlalchemy.orm import Session, aliased, selectinload

from .. import catalog
from ..models import DataSource, Food, FoodAlias, FoodCanonical, FoodCategory, FoodNutrient, FoodPortion, Nutrient
from . import search
from .units import UnitError, convert_nutrient_amount, mass_to_grams

SUMMARY_KEYS = ("energy_kcal", "protein", "carbohydrate", "fat", "fiber")
SORTS = {"relevance", "name", "nutrient", "density", "completeness"}


class NotFound(LookupError):
    pass


class Forbidden(PermissionError):
    pass


# --------------------------------------------------------------------------- search / list
def list_foods(s: Session, q: str | None = None, category_id: int | None = None, data_type: str | None = None,
               state: str | None = None, custom: bool | None = None, min_completeness: float | None = None,
               nutrient: str | None = None, nutrient_min: float | None = None, nutrient_max: float | None = None,
               require_known: bool = False, sort: str = "relevance", order: str = "desc",
               include_superseded: bool = False, limit: int = 50, offset: int = 0) -> dict:
    if nutrient and nutrient not in catalog.CATALOG:
        raise ValueError(f"unknown nutrient key '{nutrient}'")
    if sort not in SORTS:
        raise ValueError(f"sort must be one of {sorted(SORTS)}")
    if sort in ("nutrient", "density") and not nutrient:
        raise ValueError("sorting by nutrient requires the 'nutrient' parameter")

    stmt = select(Food.id)
    conds = []
    rank = None
    if q and q.strip():
        if search.fts_available(s):
            fq = search.fts_query(q)
            if fq:
                fts = text("SELECT rowid AS rid, bm25(food_fts, 10.0, 4.0, 1.0) AS score FROM food_fts "
                           "WHERE food_fts MATCH :fq").bindparams(fq=fq) \
                    .columns(rid=Integer, score=Float).subquery("fts")
                stmt = stmt.join(fts, fts.c.rid == Food.id)
                first = search.tokens(q)[0]
                # bm25 is lower-is-better; names that start with the first word rank first
                lname = func.lower(Food.name)
                whole_word = or_(lname == first, lname.like(first + ",%"), lname.like(first + " %"),
                                 lname.like(first + "s,%"))
                rank = (whole_word.desc(), lname.like(first + "%").desc(), fts.c.score.asc(), func.length(Food.name))
        else:
            for t in search.tokens(q):
                like = f"%{t}%"
                conds.append(or_(Food.name.ilike(like),
                                 Food.id.in_(select(FoodAlias.food_id).where(FoodAlias.alias.ilike(like)))))
    if category_id is not None:
        conds.append(Food.category_id == category_id)
    if data_type:
        conds.append(Food.data_type == data_type)
    if state:
        conds.append(Food.preparation_state == state)
    if custom is not None:
        conds.append(Food.is_custom.is_(custom))
    if min_completeness is not None:
        conds.append(Food.completeness_core >= min_completeness)
    if not include_superseded:
        conds.append(Food.is_current.is_(True))

    val_col = None
    if nutrient:
        fc = aliased(FoodCanonical)
        join_on = and_(fc.food_id == Food.id, fc.key == nutrient)
        known_needed = require_known or nutrient_min is not None or nutrient_max is not None \
            or sort in ("nutrient", "density")
        stmt = stmt.join(fc, join_on) if known_needed else stmt.outerjoin(fc, join_on)
        val_col = fc.value
        if nutrient_min is not None:
            conds.append(fc.value >= nutrient_min)
        if nutrient_max is not None:
            conds.append(fc.value <= nutrient_max)
        if sort == "density":
            en = aliased(FoodCanonical)
            stmt = stmt.join(en, and_(en.food_id == Food.id, en.key == "energy_kcal"))
            conds.append(en.value > 0)
            val_col = fc.value * 100.0 / en.value  # amount per 100 kcal

    if conds:
        stmt = stmt.where(*conds)
    total = s.scalar(select(func.count()).select_from(stmt.subquery()))

    desc = order != "asc"
    if sort == "name":
        stmt = stmt.order_by(Food.name.desc() if desc else Food.name.asc())
    elif sort in ("nutrient", "density"):
        stmt = stmt.order_by(val_col.desc() if desc else val_col.asc(), Food.name)
    elif sort == "completeness":
        stmt = stmt.order_by(Food.completeness_core.desc() if desc else Food.completeness_core.asc(), Food.name)
    elif rank is not None:
        stmt = stmt.order_by(*rank)
    else:
        stmt = stmt.order_by(Food.name)
    stmt = stmt.limit(max(1, min(limit, 200))).offset(max(0, offset))
    ids = [r[0] for r in s.execute(stmt)]
    return {"total": total, "items": summaries(s, ids, nutrient)}


def summaries(s: Session, ids: list[int], extra_key: str | None = None) -> list[dict]:
    if not ids:
        return []
    foods = {f.id: f for f in s.scalars(select(Food).where(Food.id.in_(ids)).options(selectinload(Food.category)))}
    keys = set(SUMMARY_KEYS) | ({extra_key} if extra_key else set())
    vals: dict[int, dict] = {}
    for c in s.scalars(select(FoodCanonical).where(FoodCanonical.food_id.in_(ids), FoodCanonical.key.in_(keys))):
        vals.setdefault(c.food_id, {})[c.key] = {"value": c.value, "provenance": c.provenance}
    out = []
    for i in ids:
        f = foods[i]
        v = vals.get(i, {})
        out.append({
            **_food_head(f),
            "per_100g": {k: v.get(k) for k in keys},  # None == not measured (unknown), not zero
        })
    return out


def _food_head(f: Food) -> dict:
    return {
        "id": f.id, "fdc_id": f.fdc_id, "name": f.name, "data_type": f.data_type,
        "category": f.category.description if f.category else None, "category_id": f.category_id,
        "preparation_state": f.preparation_state, "preparation_method": f.preparation_method,
        "state_basis": f.state_basis, "is_custom": f.is_custom, "is_current": f.is_current,
        "completeness_core": f.completeness_core,
    }


# --------------------------------------------------------------------------- detail
def get_food(s: Session, food_id: int) -> Food:
    f = s.get(Food, food_id, options=[selectinload(Food.portions), selectinload(Food.aliases),
                                      selectinload(Food.category), selectinload(Food.source)])
    if f is None:
        raise NotFound(f"food {food_id} not found")
    return f


def canonical_map(s: Session, food_id: int) -> dict[str, FoodCanonical]:
    return {c.key: c for c in s.scalars(select(FoodCanonical).where(FoodCanonical.food_id == food_id))}


def nutrient_rows(s: Session, food_id: int, grams: float = 100.0) -> list[dict]:
    """Every catalog nutrient for a food, scaled to `grams`. Missing stays missing."""
    cm = canonical_map(s, food_id)
    rows = []
    for c in catalog.CATALOG.values():
        v = cm.get(c.key)
        rows.append({
            "key": c.key, "name": c.name, "group": c.group, "unit": c.unit, "parent": c.parent,
            "status": "missing" if v is None else ("zero" if v.value == 0 else "present"),
            "per_100g": None if v is None else v.value,
            "amount": None if v is None else round(v.value * grams / 100.0, 6),
            "provenance": None if v is None else v.provenance,
            "source_nutrient_ids": None if v is None else v.source_nutrient_ids,
        })
    return rows


def food_detail(s: Session, food_id: int) -> dict:
    f = get_food(s, food_id)
    raw = s.execute(select(FoodNutrient, Nutrient).join(Nutrient, Nutrient.id == FoodNutrient.nutrient_id)
                    .where(FoodNutrient.food_id == food_id).order_by(Nutrient.rank, Nutrient.id)).all()
    src = f.source
    return {
        **_food_head(f),
        "ndb_number": f.ndb_number, "publication_date": f.publication_date, "notes": f.notes,
        "source": None if src is None else {"key": src.key, "dataset": src.dataset, "release": src.release,
                                            "license": src.license, "citation": src.citation, "url": src.url},
        "usda_url": f"https://fdc.nal.usda.gov/food-details/{f.fdc_id}/nutrients" if f.fdc_id else None,
        "aliases": [{"id": a.id, "alias": a.alias, "origin": a.origin} for a in f.aliases],
        "portions": [portion_dict(p) for p in sorted(f.portions, key=lambda p: (p.seq or 0, p.id))],
        "nutrients": nutrient_rows(s, food_id),
        "raw_nutrients": [{"nutrient_id": n.id, "name": n.name, "unit": n.unit, "amount": fn.amount,
                           "data_points": fn.data_points, "origin": fn.origin} for fn, n in raw],
    }


def portion_label(p: FoodPortion) -> str:
    amt = f"{p.amount:g}"
    parts = [amt]
    if p.unit_name:
        parts.append(p.unit_name)
    if p.modifier:
        parts.append(p.modifier)
    if p.description and p.description not in parts:
        parts.append(p.description)
    return " ".join(parts)


def portion_dict(p: FoodPortion) -> dict:
    return {"id": p.id, "label": portion_label(p), "amount": p.amount, "unit_name": p.unit_name,
            "modifier": p.modifier, "description": p.description, "gram_weight": p.gram_weight,
            "is_countable": p.is_countable, "origin": p.origin}


# --------------------------------------------------------------------------- scaling
def resolve_grams(s: Session, food_id: int, quantity: float, unit: str | None = None,
                  portion_id: int | None = None) -> tuple[float, str]:
    if quantity < 0:
        raise UnitError("quantity must be non-negative")
    if portion_id is not None:
        p = s.get(FoodPortion, portion_id)
        if p is None or p.food_id != food_id:
            raise UnitError("portion does not belong to this food")
        # USDA portion 'amount' may be >1 (e.g. 2.0 tablespoon = 33.9 g); scale per unit amount
        grams = quantity * p.gram_weight / (p.amount or 1.0)
        return grams, f"{quantity:g} x ({portion_label(p)} = {p.gram_weight:g} g / {p.amount:g})"
    grams = mass_to_grams(quantity, unit or "g")
    return grams, f"{quantity:g} {unit or 'g'}"


def scaled(s: Session, food_id: int, quantity: float, unit: str | None = None, portion_id: int | None = None) -> dict:
    get_food(s, food_id)
    grams, basis = resolve_grams(s, food_id, quantity, unit, portion_id)
    return {"food_id": food_id, "grams": round(grams, 4), "basis": basis, "nutrients": nutrient_rows(s, food_id, grams)}


def compare(s: Session, ids: list[int], basis: str = "100g") -> dict:
    if not 1 <= len(ids) <= 6:
        raise ValueError("compare between 1 and 6 foods")
    foods = []
    for i in ids:
        f = get_food(s, i)
        cm = canonical_map(s, i)
        if basis == "kcal":
            e = cm.get("energy_kcal")
            grams = (100.0 * 100.0 / e.value) if e and e.value > 0 else None
        elif basis == "portion":
            p = next((p for p in sorted(f.portions, key=lambda p: (p.seq or 0, p.id))), None)
            grams = p.gram_weight if p else None
        else:
            grams = 100.0
        foods.append({**_food_head(f), "grams": grams,
                      "nutrients": nutrient_rows(s, i, grams) if grams else None,
                      "note": None if grams else "no basis available (missing energy or portion)"})
    return {"basis": basis, "foods": foods,
            "catalog": [{"key": c.key, "name": c.name, "unit": c.unit, "group": c.group}
                        for c in catalog.CATALOG.values()]}


# --------------------------------------------------------------------------- custom ingredients
def _custom_source(s: Session) -> DataSource:
    src = s.scalar(select(DataSource).where(DataSource.key == "custom"))
    if src is None:
        src = DataSource(key="custom", dataset="custom", license="User-entered data",
                         citation="Entered by a NutriForge user (label or manual entry).", is_current=True)
        s.add(src)
        s.flush()
    return src


def _primary_id(key: str) -> int | None:
    first = catalog.CATALOG[key].sources[0]
    return first.ids[0] if len(first.ids) == 1 else None


def save_custom(s: Session, data: dict, food_id: int | None = None) -> Food:
    """Create or replace a custom ingredient.

    data: name, category_id?, preparation_state, notes?, basis ('per_100g' | 'per_serving'),
    serving_grams (required for per_serving), serving_label?, entry ('label'|'user'),
    nutrients: {canonical_key: {"value": float|None, "unit": str?}}. None/omitted == unknown.
    """
    name = (data.get("name") or "").strip()
    if not name:
        raise ValueError("name is required")
    basis = data.get("basis", "per_100g")
    serving = data.get("serving_grams")
    if basis == "per_serving":
        if not serving or serving <= 0:
            raise ValueError("serving_grams must be > 0 when values are per serving")
        factor = 100.0 / serving
    elif basis == "per_100g":
        factor = 1.0
    else:
        raise ValueError("basis must be per_100g or per_serving")
    state = data.get("preparation_state", "unknown")
    if state not in ("raw", "cooked", "unknown"):
        raise ValueError("preparation_state must be raw, cooked or unknown")
    prov = catalog.LABEL if data.get("entry", "label") == "label" else catalog.USER

    canon: dict[str, float] = {}
    for key, spec in (data.get("nutrients") or {}).items():
        if key not in catalog.CATALOG:
            raise ValueError(f"unknown nutrient '{key}'")
        if spec is None:
            continue
        v = spec.get("value") if isinstance(spec, dict) else spec
        if v is None or v == "":
            continue  # blank == unknown, never zero
        v = float(v)
        if v < 0:
            raise ValueError(f"{key} cannot be negative")
        unit = spec.get("unit") if isinstance(spec, dict) and spec.get("unit") else catalog.CATALOG[key].unit
        try:
            v = convert_nutrient_amount(v, unit, catalog.CATALOG[key].unit, key)
        except UnitError as e:
            raise ValueError(str(e)) from e
        canon[key] = v * factor

    if food_id is None:
        f = Food(data_type="custom", is_custom=True, source_id=_custom_source(s).id, name=name)
        s.add(f)
        s.flush()
    else:
        f = get_food(s, food_id)
        if not f.is_custom:
            raise Forbidden("USDA foods are read-only; duplicate it as a custom ingredient instead")
        s.query(FoodCanonical).filter(FoodCanonical.food_id == f.id).delete()
        s.query(FoodNutrient).filter(FoodNutrient.food_id == f.id).delete()
        s.query(FoodPortion).filter(FoodPortion.food_id == f.id, FoodPortion.origin == "label").delete()
    f.name = name
    f.category_id = data.get("category_id")
    f.preparation_state, f.state_basis = state, "user"
    f.preparation_method = data.get("preparation_method")
    f.notes = data.get("notes")
    for key, v in canon.items():
        s.add(FoodCanonical(food_id=f.id, key=key, value=v, provenance=prov, source_nutrient_ids="user"))
        pid = _primary_id(key)
        if pid is not None and s.get(Nutrient, pid) is not None:
            s.add(FoodNutrient(food_id=f.id, nutrient_id=pid, amount=v, origin="label" if prov == catalog.LABEL else "user"))
    if serving:
        s.add(FoodPortion(food_id=f.id, amount=1.0, unit_name=None, modifier=data.get("serving_label") or "serving",
                          gram_weight=float(serving), origin="label", is_countable=bool(data.get("serving_countable"))))
    f.completeness_core = catalog.completeness(canon.keys())
    s.flush()
    search.reindex_food(s, f.id)
    return f


def duplicate_as_custom(s: Session, food_id: int) -> Food:
    src = get_food(s, food_id)
    cm = canonical_map(s, food_id)
    f = save_custom(s, {"name": f"{src.name} (custom copy)", "category_id": src.category_id,
                        "preparation_state": src.preparation_state, "entry": "user",
                        "notes": f"Copied from FDC {src.fdc_id}" if src.fdc_id else None,
                        "nutrients": {k: {"value": c.value} for k, c in cm.items()}})
    for p in src.portions:
        s.add(FoodPortion(food_id=f.id, amount=p.amount, unit_name=p.unit_name, modifier=p.modifier,
                          description=p.description, gram_weight=p.gram_weight, origin="user",
                          is_countable=p.is_countable))
    s.flush()
    return f


def delete_custom(s: Session, food_id: int) -> None:
    f = get_food(s, food_id)
    if not f.is_custom:
        raise Forbidden("USDA foods cannot be deleted")
    search.remove_food(s, f.id)
    s.delete(f)


def add_alias(s: Session, food_id: int, alias: str) -> FoodAlias:
    get_food(s, food_id)
    alias = alias.strip()
    if not alias:
        raise ValueError("alias is empty")
    a = FoodAlias(food_id=food_id, alias=alias[:300], origin="user")
    s.add(a)
    s.flush()
    search.reindex_food(s, food_id)
    return a


def delete_alias(s: Session, food_id: int, alias_id: int) -> None:
    a = s.get(FoodAlias, alias_id)
    if a is None or a.food_id != food_id:
        raise NotFound("alias not found")
    if a.origin != "user":
        raise Forbidden("USDA-provided aliases cannot be removed")
    s.delete(a)
    s.flush()
    search.reindex_food(s, food_id)


def add_portion(s: Session, food_id: int, label: str, gram_weight: float, countable: bool = False) -> FoodPortion:
    get_food(s, food_id)
    if gram_weight <= 0:
        raise ValueError("gram_weight must be > 0")
    p = FoodPortion(food_id=food_id, amount=1.0, modifier=label.strip()[:200] or "portion",
                    gram_weight=gram_weight, origin="user", is_countable=countable)
    s.add(p)
    s.flush()
    return p


def set_state(s: Session, food_id: int, state: str) -> Food:
    if state not in ("raw", "cooked", "unknown"):
        raise ValueError("state must be raw, cooked or unknown")
    f = get_food(s, food_id)
    f.preparation_state, f.state_basis = state, "user"
    return f
