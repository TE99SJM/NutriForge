"""REST API (mounted at /api). OpenAPI docs at /api/docs."""
from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import __version__, app_state, catalog, dri
from ..config import get_settings
from ..db import get_session
from ..importer import fdc
from ..models import DataSource, DriValue, Food, FoodCategory, ImportRun
from ..services import backup as backup_svc
from ..services import foods as svc
from ..services.units import MASS_G, UnitError

router = APIRouter(prefix="/api")


def _err(e: Exception):
    if isinstance(e, svc.NotFound):
        raise HTTPException(404, str(e))
    if isinstance(e, svc.Forbidden):
        raise HTTPException(403, str(e))
    if isinstance(e, (ValueError, UnitError)):
        raise HTTPException(422, str(e))
    raise e


# ------------------------------------------------------------------ status / reference
@router.get("/health")
def health(s: Session = Depends(get_session)):
    counts = dict(s.execute(select(Food.data_type, func.count()).group_by(Food.data_type)).all())
    return {"status": "ok", "version": __version__, "foods": counts,
            "food_total": sum(counts.values()), "import": app_state.job,
            "offline_ready": any(k != "custom" for k in counts)}


@router.get("/nutrients")
def nutrients():
    return [{"key": c.key, "name": c.name, "group": c.group, "unit": c.unit, "parent": c.parent,
             "direction": c.direction, "core": c.core, "notes": c.notes,
             "sources": [{"fdc_ids": list(x.ids), "provenance": x.provenance, "note": x.note} for x in c.sources]}
            for c in catalog.CATALOG.values()]


@router.get("/categories")
def categories(s: Session = Depends(get_session)):
    rows = s.execute(select(FoodCategory.id, FoodCategory.description, func.count(Food.id))
                     .join(Food, Food.category_id == FoodCategory.id, isouter=True)
                     .group_by(FoodCategory.id).order_by(FoodCategory.description)).all()
    return [{"id": i, "name": n, "foods": c} for i, n, c in rows]


@router.get("/units")
def units():
    return {"mass": sorted(MASS_G), "note": "Volume and count measures convert only through a food's own portions."}


@router.get("/dri/life-stages")
def life_stages():
    return [{"key": k, "label": label} for k, label in dri.LIFE_STAGES]


@router.get("/dri")
def dri_values(life_stage: str, s: Session = Depends(get_session)):
    if life_stage not in dri.STAGE_KEYS:
        raise HTTPException(422, "unknown life stage")
    rows = s.scalars(select(DriValue).where(DriValue.life_stage == life_stage)).all()
    return {"life_stage": life_stage, "amdr": dri.AMDR[dri.amdr_band(life_stage)],
            "source": "NASEM Dietary Reference Intakes summary tables (2019), https://www.nationalacademies.org/read/25353/chapter/28",
            "values": [{"nutrient_key": r.nutrient_key, "kind": r.kind, "value": r.value, "unit": r.unit,
                        "scope": r.scope, "note": r.note} for r in rows]}


# ------------------------------------------------------------------ foods
@router.get("/foods")
def list_foods(q: str | None = None, category_id: int | None = None, data_type: str | None = None,
               state: Literal["raw", "cooked", "unknown"] | None = None, custom: bool | None = None,
               min_completeness: float | None = Query(None, ge=0, le=1), nutrient: str | None = None,
               nutrient_min: float | None = None, nutrient_max: float | None = None, require_known: bool = False,
               sort: str = "relevance", order: Literal["asc", "desc"] = "desc", include_superseded: bool = False,
               limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0), s: Session = Depends(get_session)):
    try:
        return svc.list_foods(s, q, category_id, data_type, state, custom, min_completeness, nutrient, nutrient_min,
                              nutrient_max, require_known, sort, order, include_superseded, limit, offset)
    except Exception as e:
        _err(e)


@router.get("/foods/{food_id}")
def food_detail(food_id: int, s: Session = Depends(get_session)):
    try:
        return svc.food_detail(s, food_id)
    except Exception as e:
        _err(e)


@router.get("/foods/{food_id}/scaled")
def food_scaled(food_id: int, quantity: float = Query(100, ge=0), unit: str = "g", portion_id: int | None = None,
                s: Session = Depends(get_session)):
    try:
        return svc.scaled(s, food_id, quantity, unit, portion_id)
    except Exception as e:
        _err(e)


@router.get("/compare")
def compare(ids: str, basis: Literal["100g", "kcal", "portion"] = "100g", s: Session = Depends(get_session)):
    try:
        id_list = [int(x) for x in ids.split(",") if x.strip()]
        return svc.compare(s, id_list, basis)
    except Exception as e:
        _err(e)


class NutrientIn(BaseModel):
    value: float | None = Field(None, ge=0)
    unit: str | None = None


class CustomFoodIn(BaseModel):
    name: str = Field(min_length=1, max_length=400)
    category_id: int | None = None
    preparation_state: Literal["raw", "cooked", "unknown"] = "unknown"
    preparation_method: str | None = None
    notes: str | None = None
    basis: Literal["per_100g", "per_serving"] = "per_100g"
    serving_grams: float | None = Field(None, gt=0)
    serving_label: str | None = None
    serving_countable: bool = False
    entry: Literal["label", "user"] = "label"
    nutrients: dict[str, NutrientIn | None] = {}


def _commit_detail(s: Session, f: Food):
    s.commit()
    return svc.food_detail(s, f.id)


@router.post("/foods", status_code=201)
def create_custom(body: CustomFoodIn, s: Session = Depends(get_session)):
    try:
        data = body.model_dump()
        f = svc.save_custom(s, data)
        return _commit_detail(s, f)
    except Exception as e:
        s.rollback()
        _err(e)


@router.put("/foods/{food_id}")
def update_custom(food_id: int, body: CustomFoodIn, s: Session = Depends(get_session)):
    try:
        f = svc.save_custom(s, body.model_dump(), food_id)
        return _commit_detail(s, f)
    except Exception as e:
        s.rollback()
        _err(e)


@router.delete("/foods/{food_id}", status_code=204)
def delete_custom(food_id: int, s: Session = Depends(get_session)):
    try:
        svc.delete_custom(s, food_id)
        s.commit()
    except Exception as e:
        s.rollback()
        _err(e)


@router.post("/foods/{food_id}/duplicate", status_code=201)
def duplicate(food_id: int, s: Session = Depends(get_session)):
    try:
        return _commit_detail(s, svc.duplicate_as_custom(s, food_id))
    except Exception as e:
        s.rollback()
        _err(e)


class AliasIn(BaseModel):
    alias: str = Field(min_length=1, max_length=300)


@router.post("/foods/{food_id}/aliases", status_code=201)
def add_alias(food_id: int, body: AliasIn, s: Session = Depends(get_session)):
    try:
        svc.add_alias(s, food_id, body.alias)
        s.commit()
        return svc.food_detail(s, food_id)["aliases"]
    except Exception as e:
        s.rollback()
        _err(e)


@router.delete("/foods/{food_id}/aliases/{alias_id}", status_code=204)
def delete_alias(food_id: int, alias_id: int, s: Session = Depends(get_session)):
    try:
        svc.delete_alias(s, food_id, alias_id)
        s.commit()
    except Exception as e:
        s.rollback()
        _err(e)


class PortionIn(BaseModel):
    label: str = Field(min_length=1, max_length=200)
    gram_weight: float = Field(gt=0)
    countable: bool = False


@router.post("/foods/{food_id}/portions", status_code=201)
def add_portion(food_id: int, body: PortionIn, s: Session = Depends(get_session)):
    try:
        p = svc.add_portion(s, food_id, body.label, body.gram_weight, body.countable)
        s.commit()
        return svc.portion_dict(p)
    except Exception as e:
        s.rollback()
        _err(e)


class StateIn(BaseModel):
    preparation_state: Literal["raw", "cooked", "unknown"]


@router.put("/foods/{food_id}/state")
def set_state(food_id: int, body: StateIn, s: Session = Depends(get_session)):
    try:
        svc.set_state(s, food_id, body.preparation_state)
        s.commit()
        return svc.food_detail(s, food_id)
    except Exception as e:
        s.rollback()
        _err(e)


# ------------------------------------------------------------------ data sources / imports / backups
@router.get("/sources")
def sources(s: Session = Depends(get_session)):
    rows = s.scalars(select(DataSource).order_by(DataSource.dataset, DataSource.release)).all()
    return [{"key": r.key, "dataset": r.dataset, "release": r.release, "archive_name": r.archive_name,
             "archive_sha256": r.archive_sha256, "url": r.url, "license": r.license, "citation": r.citation,
             "imported_at": r.imported_at, "food_count": r.food_count, "value_count": r.value_count,
             "is_current": r.is_current} for r in rows]


@router.get("/imports")
def imports(s: Session = Depends(get_session)):
    settings = get_settings()
    runs = s.scalars(select(ImportRun).order_by(ImportRun.id.desc()).limit(20)).all()
    local = sorted(p.name for p in settings.imports_dir.glob("*.zip")) if settings.imports_dir.exists() else []
    return {"job": app_state.job, "allow_download": settings.allow_download, "imports_dir": str(settings.imports_dir),
            "local_archives": local,
            "datasets": [{"key": d.key, "archive": d.archive, "url": fdc.BASE_URL + d.archive} for d in fdc.DATASETS.values()],
            "runs": [{"id": r.id, "dataset": r.dataset, "archive_name": r.archive_name, "status": r.status,
                      "message": r.message, "started_at": r.started_at, "finished_at": r.finished_at,
                      "foods_added": r.foods_added, "foods_updated": r.foods_updated,
                      "foods_superseded": r.foods_superseded} for r in runs]}


class ImportIn(BaseModel):
    dataset: Literal["sr_legacy", "foundation"]
    allow_download: bool | None = None


@router.post("/imports", status_code=202)
def start_import(body: ImportIn):
    if app_state.job.get("state") == "running":
        raise HTTPException(409, "an import is already running")
    app_state.import_in_background(get_settings(), [body.dataset], body.allow_download)
    return {"started": body.dataset}


@router.get("/backups")
def backups():
    return backup_svc.list_backups(get_settings().backups_dir)


@router.post("/backups", status_code=201)
def make_backup():
    st = get_settings()
    try:
        p = backup_svc.create_backup(st.resolved_database_url, st.backups_dir)
    except backup_svc.BackupError as e:
        raise HTTPException(422, str(e))
    return {"name": Path(p).name, **backup_svc.verify(p)}
