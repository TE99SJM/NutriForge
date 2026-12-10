"""Startup and background-import coordination shared by the CLI and the web app."""
from __future__ import annotations

import logging
import threading
from datetime import datetime, timezone

from sqlalchemy import func, select

from . import db, migrate
from .config import Settings
from .importer import fdc
from .models import DriValue, Food
from .services.dri_seed import seed_dri
from .services.search import ensure_index

log = logging.getLogger(__name__)

_lock = threading.Lock()
job: dict = {"state": "idle", "dataset": None, "message": None, "started_at": None, "finished_at": None}


def bootstrap(settings: Settings) -> None:
    """Migrate the schema, seed reference data, and make sure the search index exists."""
    url = settings.resolved_database_url
    migrate.upgrade(url)
    db.init_engine(url)
    with db.session_scope() as s:
        ensure_index(s)
        if not s.scalar(select(func.count()).select_from(DriValue)):
            seed_dri(s)


def run_import(settings: Settings, dataset: str, path=None, allow_download: bool | None = None) -> dict:
    """Import one dataset. Raises RuntimeError if another import is running."""
    if dataset not in fdc.DATASETS:
        raise ValueError(f"dataset must be one of {sorted(fdc.DATASETS)}")
    if not _lock.acquire(blocking=False):
        raise RuntimeError("an import is already running")
    try:
        job.update(state="running", dataset=dataset, message="locating archive",
                   started_at=datetime.now(timezone.utc).isoformat(), finished_at=None)
        dl = settings.allow_download if allow_download is None else allow_download
        csv_dir, archive = fdc.locate(dataset, settings.imports_dir, path, dl)

        def progress(m: str) -> None:
            job["message"] = m
            log.info("[%s] %s", dataset, m)

        with db.session_scope() as s:
            run = fdc.import_dataset(s, dataset, csv_dir, archive, progress)
            result = {"dataset": dataset, "status": run.status, "foods_added": run.foods_added,
                      "foods_updated": run.foods_updated, "foods_superseded": run.foods_superseded}
        job.update(state="ok", message=f"imported {dataset}")
        return result
    except Exception as e:
        job.update(state="failed", message=str(e))
        _record_failure(dataset, str(e))
        raise
    finally:
        job["finished_at"] = datetime.now(timezone.utc).isoformat()
        _lock.release()


def _record_failure(dataset: str, message: str) -> None:
    from .models import ImportRun

    try:
        with db.session_scope() as s:
            s.add(ImportRun(dataset=dataset, status="failed", message=message[:2000],
                            finished_at=datetime.now(timezone.utc)))
    except Exception:  # pragma: no cover
        log.exception("could not record failed import")


def import_in_background(settings: Settings, datasets: list[str], allow_download: bool | None = None) -> threading.Thread:
    def work():
        for d in datasets:
            try:
                run_import(settings, d, allow_download=allow_download)
            except Exception:
                log.exception("import of %s failed", d)

    t = threading.Thread(target=work, name="fdc-import", daemon=True)
    t.start()
    return t


def maybe_auto_import(settings: Settings) -> threading.Thread | None:
    wanted = [d.strip() for d in settings.auto_import.split(",") if d.strip()]
    if not wanted:
        return None
    with db.session_scope() as s:
        have = set(s.scalars(select(Food.data_type).where(Food.is_custom.is_(False)).distinct()))
    todo = [d for d in wanted if d in fdc.DATASETS and fdc.DATASETS[d].data_type not in have]
    if not todo:
        return None
    log.info("auto-import: %s", ", ".join(todo))
    return import_in_background(settings, todo)
