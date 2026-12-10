"""USDA FoodData Central CSV importer (SR Legacy and Foundation Foods).

Design rules (SPEC.md section 5):
* Archives are downloaded once (or copied in by the user) and kept in DATA_DIR/imports, so the
  app keeps working offline after the first import.
* Required CSV files are validated before anything is written; a stale or partial archive is
  rejected instead of producing a half-empty library.
* A missing nutrient produces NO row. Zero is stored only where USDA published zero.
* Each USDA record becomes one food; raw and cooked records are never merged.
* Re-importing a newer release of the same dataset updates foods in place by fdc_id and marks
  foods that vanished from the release as not current (kept, so user references never break).
"""
from __future__ import annotations

import csv
import hashlib
import logging
import re
import shutil
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from sqlalchemy import delete, insert, select, update
from sqlalchemy.orm import Session

from .. import catalog
from ..models import (
    DataSource,
    Food,
    FoodAlias,
    FoodCanonical,
    FoodCategory,
    FoodNutrient,
    FoodPortion,
    ImportRun,
    MeasureUnit,
    Nutrient,
)
from ..services.classify import classify
from ..services.units import normalise_fdc_unit

log = logging.getLogger(__name__)

REQUIRED_FILES = ("food.csv", "food_nutrient.csv", "nutrient.csv", "food_portion.csv",
                  "measure_unit.csv", "food_category.csv")
LICENSE = "CC0 1.0 Universal (public domain)"
CITATION = ("U.S. Department of Agriculture, Agricultural Research Service. FoodData Central. "
            "fdc.nal.usda.gov.")
BASE_URL = "https://fdc.nal.usda.gov/fdc-datasets/"


@dataclass(frozen=True)
class DatasetInfo:
    key: str
    data_type: str
    archive: str  # default archive file name (newest known release)
    pattern: str  # regex for archives/dirs of any release of this dataset


DATASETS: dict[str, DatasetInfo] = {
    "sr_legacy": DatasetInfo("sr_legacy", "sr_legacy_food",
                             "FoodData_Central_sr_legacy_food_csv_2018-04.zip",
                             r"FoodData_Central_sr_legacy_food_csv_(\d{4}-\d{2}(?:-\d{2})?)"),
    "foundation": DatasetInfo("foundation", "foundation_food",
                              "FoodData_Central_foundation_food_csv_2026-10-29.zip",
                              r"FoodData_Central_foundation_food_csv_(\d{4}-\d{2}(?:-\d{2})?)"),
}


class ImportErrorFDC(RuntimeError):
    pass


def _rows(path: Path):
    with path.open(newline="", encoding="utf-8-sig") as fh:
        yield from csv.DictReader(fh)


def _float(v: str | None) -> float | None:
    if v is None or v == "":
        return None
    try:
        return float(v)
    except ValueError:
        return None


def _int(v: str | None) -> int | None:
    f = _float(v)
    return int(f) if f is not None else None


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def find_csv_dir(root: Path) -> Path:
    """Return the directory that contains the FDC CSV files (archives nest one level)."""
    if (root / "food.csv").exists():
        return root
    for p in sorted(root.rglob("food.csv")):
        return p.parent
    raise ImportErrorFDC(f"no food.csv found under {root}")


def validate_dir(d: Path) -> None:
    missing = [f for f in REQUIRED_FILES if not (d / f).exists()]
    if missing:
        raise ImportErrorFDC(
            "archive is incomplete (missing " + ", ".join(missing) + "). The download may be a "
            "stale or partial copy; delete it from the imports folder and download again.")


def extract_archive(zip_path: Path, imports_dir: Path) -> Path:
    if not zipfile.is_zipfile(zip_path):
        raise ImportErrorFDC(f"{zip_path.name} is not a valid zip archive")
    target = imports_dir / zip_path.stem
    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
        if not any(n.endswith("food.csv") for n in names):
            raise ImportErrorFDC(f"{zip_path.name} does not contain food.csv (stale or partial download)")
        for n in names:  # zip-slip guard
            if Path(n).is_absolute() or ".." in Path(n).parts:
                raise ImportErrorFDC(f"unsafe path in archive: {n}")
        if target.exists():
            shutil.rmtree(target)
        target.mkdir(parents=True)
        zf.extractall(target)
    return find_csv_dir(target)


def download(info: DatasetInfo, imports_dir: Path, fetch: Callable | None = None) -> Path:
    import httpx

    url = BASE_URL + info.archive
    dest = imports_dir / info.archive
    tmp = dest.with_suffix(".part")
    log.info("downloading %s", url)
    with httpx.stream("GET", url, follow_redirects=True, timeout=120) as r:
        r.raise_for_status()
        with tmp.open("wb") as fh:
            for chunk in r.iter_bytes(1 << 20):
                fh.write(chunk)
    tmp.replace(dest)
    return dest


def locate(dataset: str, imports_dir: Path, path: Path | None = None, allow_download: bool = False) -> tuple[Path, Path | None]:
    """Return (csv_dir, archive_path_or_None) for a dataset, extracting or downloading as needed."""
    info = DATASETS[dataset]
    if path is not None:
        path = Path(path)
        if path.is_dir():
            d = find_csv_dir(path)
            validate_dir(d)
            return d, None
        if path.resolve().parent != imports_dir.resolve():
            # keep a local copy so the dataset can be re-imported offline later
            imports_dir.mkdir(parents=True, exist_ok=True)
            kept = imports_dir / path.name
            shutil.copy2(path, kept)
            path = kept
        d = extract_archive(path, imports_dir)
        validate_dir(d)
        return d, path
    rx = re.compile(info.pattern)
    zips = sorted([p for p in imports_dir.glob("*.zip") if rx.search(p.name)], reverse=True)
    dirs = sorted([p for p in imports_dir.iterdir() if p.is_dir() and rx.search(p.name)], reverse=True) \
        if imports_dir.exists() else []
    for d in dirs:
        try:
            cd = find_csv_dir(d)
            validate_dir(cd)
            return cd, next((z for z in zips if z.stem == d.name), None)
        except ImportErrorFDC:
            continue
    for z in zips:
        try:
            d = extract_archive(z, imports_dir)
            validate_dir(d)
            return d, z
        except ImportErrorFDC as e:
            log.warning("skipping %s: %s", z.name, e)
    if not allow_download:
        raise ImportErrorFDC(
            f"no {dataset} archive found in {imports_dir}. Download {BASE_URL + info.archive} "
            "into that folder (or enable NUTRIFORGE_ALLOW_DOWNLOAD).")
    z = download(info, imports_dir)
    d = extract_archive(z, imports_dir)
    validate_dir(d)
    return d, z


def release_of(dataset: str, csv_dir: Path) -> str:
    rx = re.compile(DATASETS[dataset].pattern)
    for part in [csv_dir.name, csv_dir.parent.name]:
        m = rx.search(part)
        if m:
            return m.group(1)
    return "unknown"


def _countable(unit_name: str | None, modifier: str | None, description: str | None) -> bool:
    """Discrete household items (an egg, a slice) as opposed to volume measures."""
    text = " ".join(x for x in (unit_name, modifier, description) if x).lower()
    if unit_name and unit_name.lower() in {"cup", "tablespoon", "teaspoon", "liter", "milliliter",
                                           "fl oz", "cubic inch", "pint", "quart", "gallon", "oz", "lb"}:
        return False
    volume = re.search(r"\b(cup|tbsp|tablespoon|tsp|teaspoon|fl oz|ml|oz|pint|quart|lb)\b", text)
    return not volume


def import_dataset(session: Session, dataset: str, csv_dir: Path, archive: Path | None = None,
                   progress: Callable[[str], None] | None = None) -> ImportRun:
    info = DATASETS[dataset]
    say = progress or (lambda m: log.info(m))
    validate_dir(csv_dir)
    release = release_of(dataset, csv_dir)
    run = ImportRun(dataset=dataset, archive_name=archive.name if archive else csv_dir.name)
    session.add(run)
    session.flush()
    try:
        _do_import(session, info, csv_dir, archive, release, run, say)
        run.status = "ok"
    except Exception as e:  # recorded, then re-raised so the caller's transaction rolls back
        run.status = "failed"
        run.message = str(e)
        raise
    finally:
        run.finished_at = datetime.now(timezone.utc)
    return run


def _do_import(session, info, csv_dir, archive, release, run, say):
    # -- reference tables -------------------------------------------------------------------
    say("reading nutrient definitions")
    existing_n = {n.id: n for n in session.scalars(select(Nutrient))}
    units: dict[int, str] = {}
    for r in _rows(csv_dir / "nutrient.csv"):
        nid = int(r["id"])
        unit = normalise_fdc_unit(r["unit_name"])
        units[nid] = unit
        n = existing_n.get(nid)
        if n is None:
            session.add(Nutrient(id=nid, name=r["name"], unit=unit, nutrient_nbr=r.get("nutrient_nbr") or None,
                                 rank=_float(r.get("rank"))))
        else:
            n.name, n.unit = r["name"], unit
    for r in _rows(csv_dir / "food_category.csv"):
        cid = int(r["id"])
        c = session.get(FoodCategory, cid)
        if c is None:
            session.add(FoodCategory(id=cid, code=r.get("code"), description=r["description"]))
        else:
            c.description = r["description"]
    mu: dict[int, str] = {}
    for r in _rows(csv_dir / "measure_unit.csv"):
        mid = int(r["id"])
        mu[mid] = r["name"]
        if session.get(MeasureUnit, mid) is None:
            session.add(MeasureUnit(id=mid, name=r["name"]))
    session.flush()

    # Unit sanity check: a catalog rule may only read an FDC id whose published unit matches
    # the unit it expects. A mismatch disables that id instead of mis-scaling values.
    expected: dict[int, str] = {}
    for c in catalog.CATALOG.values():
        for s in c.sources:
            for i in s.ids:
                if s.provenance == catalog.CONVERTED:
                    continue
                expected[i] = c.unit
    blocked = {i for i, u in expected.items() if i in units and units[i] != u}
    if blocked:
        log.warning("unit mismatch, ignoring FDC nutrient ids %s", sorted(blocked))

    # -- data source ------------------------------------------------------------------------
    key = f"fdc_{info.key}_{release}"
    src = session.scalar(select(DataSource).where(DataSource.key == key))
    session.execute(update(DataSource).where(DataSource.dataset == info.key).values(is_current=False))
    if src is None:
        src = DataSource(key=key, dataset=info.key)
        session.add(src)
    src.release = release
    src.archive_name = archive.name if archive else csv_dir.name
    src.archive_sha256 = sha256_file(archive) if archive and archive.exists() else None
    src.url = BASE_URL + (archive.name if archive else info.archive)
    src.license = LICENSE
    src.citation = CITATION
    src.imported_at = datetime.now(timezone.utc)
    src.is_current = True
    session.flush()
    run.source_id = src.id

    # -- foods ------------------------------------------------------------------------------
    say("reading foods")
    foods_csv = [r for r in _rows(csv_dir / "food.csv") if r["data_type"] == info.data_type]
    if not foods_csv:
        raise ImportErrorFDC(f"no {info.data_type} rows in food.csv")
    ndb = {}
    for fname in ("sr_legacy_food.csv", "foundation_food.csv"):
        p = csv_dir / fname
        if p.exists():
            for r in _rows(p):
                ndb[int(r["fdc_id"])] = r.get("NDB_number") or r.get("ndb_number")

    existing = {f.fdc_id: f for f in session.scalars(select(Food).where(Food.data_type == info.data_type))}
    by_fdc: dict[int, Food] = {}
    added = updated = 0
    for r in foods_csv:
        fdc = int(r["fdc_id"])
        state, method = classify(r["description"])
        f = existing.get(fdc)
        if f is None:
            f = Food(fdc_id=fdc, data_type=info.data_type)
            session.add(f)
            added += 1
        else:
            updated += 1
        f.name = r["description"]
        f.category_id = _int(r.get("food_category_id"))
        f.source_id = src.id
        f.publication_date = r.get("publication_date") or None
        f.ndb_number = ndb.get(fdc)
        f.is_current = True
        if f.state_basis != "user":
            f.preparation_state, f.preparation_method, f.state_basis = state, method, "usda_description"
        by_fdc[fdc] = f
    session.flush()
    gone = [f for fdc, f in existing.items() if fdc not in by_fdc and f.is_current]
    for f in gone:
        f.is_current = False
    run.foods_added, run.foods_updated, run.foods_superseded = added, updated, len(gone)
    fid = {fdc: f.id for fdc, f in by_fdc.items()}
    ids = list(fid.values())

    # replace USDA-origin child rows for these foods (user rows are preserved)
    for chunk in _chunks(ids, 900):
        session.execute(delete(FoodNutrient).where(FoodNutrient.food_id.in_(chunk), FoodNutrient.origin == "usda"))
        session.execute(delete(FoodPortion).where(FoodPortion.food_id.in_(chunk), FoodPortion.origin == "usda"))
        session.execute(delete(FoodAlias).where(FoodAlias.food_id.in_(chunk), FoodAlias.origin == "usda_attribute"))
        session.execute(delete(FoodCanonical).where(FoodCanonical.food_id.in_(chunk)))

    # -- nutrient values --------------------------------------------------------------------
    say("reading nutrient values")
    known_nutrients = set(units)
    raw_by_food: dict[int, dict[int, float]] = {}
    batch: list[dict] = []
    values = 0
    for r in _rows(csv_dir / "food_nutrient.csv"):
        food_id = fid.get(_int(r.get("fdc_id")))
        if food_id is None:
            continue
        amount = _float(r["amount"])
        if amount is None:  # blank amount == not measured; never coerce to 0
            continue
        nid = int(r["nutrient_id"])
        if nid not in known_nutrients:
            continue
        raw = raw_by_food.setdefault(food_id, {})
        if nid in raw:  # duplicate measurement rows: keep the first published value
            continue
        raw[nid] = amount
        batch.append(dict(food_id=food_id, nutrient_id=nid, amount=amount, data_points=_int(r.get("data_points")),
                          derivation_id=_int(r.get("derivation_id")), min=_float(r.get("min")),
                          max=_float(r.get("max")), origin="usda"))
        values += 1
        if len(batch) >= 20000:
            session.execute(insert(FoodNutrient), batch)
            batch.clear()
    if batch:
        session.execute(insert(FoodNutrient), batch)
    src.value_count = values

    # user-origin raw rows (if a user corrected a USDA food) take precedence in resolution
    for fn in session.scalars(select(FoodNutrient).where(FoodNutrient.origin != "usda",
                                                         FoodNutrient.food_id.in_(ids))):
        raw_by_food.setdefault(fn.food_id, {})[fn.nutrient_id] = fn.amount

    say("resolving canonical nutrients")
    can_batch = []
    for f in by_fdc.values():
        raw = {k: v for k, v in raw_by_food.get(f.id, {}).items() if k not in blocked}
        res = catalog.resolve(raw)
        f.completeness_core = catalog.completeness(res.keys())
        for k, (v, prov, sids) in res.items():
            can_batch.append(dict(food_id=f.id, key=k, value=v, provenance=prov, source_nutrient_ids=sids))
    for chunk in _chunks(can_batch, 20000):
        session.execute(insert(FoodCanonical), chunk)

    # -- portions ---------------------------------------------------------------------------
    say("reading portions")
    pbatch = []
    for r in _rows(csv_dir / "food_portion.csv"):
        food_id = fid.get(_int(r.get("fdc_id")))
        gw = _float(r.get("gram_weight"))
        if food_id is None or gw is None or gw <= 0:
            continue
        mid = _int(r.get("measure_unit_id"))
        unit_name = mu.get(mid) if mid is not None else None
        if unit_name == "undetermined":
            unit_name = None
        modifier = (r.get("modifier") or "").strip() or None
        desc = (r.get("portion_description") or "").strip() or None
        amount = _float(r.get("amount")) or 1.0
        pbatch.append(dict(food_id=food_id, amount=amount, unit_name=unit_name, modifier=modifier,
                           description=desc, gram_weight=gw, seq=_int(r.get("seq_num")), origin="usda",
                           is_countable=_countable(unit_name, modifier, desc)))
    if pbatch:
        session.execute(insert(FoodPortion), pbatch)

    # -- aliases (USDA common names / FoodOn names) -----------------------------------------
    p = csv_dir / "food_attribute.csv"
    if p.exists():
        seen = set()
        abatch = []
        for r in _rows(p):
            food_id = fid.get(_int(r.get("fdc_id")))
            if food_id is None:
                continue
            is_common = r.get("food_attribute_type_id") == "1000"
            is_foodon = r.get("name") == "FoodOn Ontology Name For FDC Item"
            val = (r.get("value") or "").strip()
            if not (is_common or is_foodon) or not val or len(val) > 300:
                continue
            k = (food_id, val.lower())
            if k in seen:
                continue
            seen.add(k)
            abatch.append(dict(food_id=food_id, alias=val, origin="usda_attribute"))
        if abatch:
            session.execute(insert(FoodAlias).prefix_with("OR IGNORE") if session.bind.dialect.name == "sqlite"
                            else insert(FoodAlias), abatch)

    src.food_count = len(by_fdc)
    session.flush()
    from ..services.search import rebuild_index

    say("rebuilding search index")
    rebuild_index(session)
    say(f"done: {len(by_fdc)} foods, {values} nutrient values")


def _chunks(seq, n):
    for i in range(0, len(seq), n):
        yield seq[i:i + n]
