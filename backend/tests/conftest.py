from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

import pytest

FIX = Path(__file__).parent / "fixtures"
SR_DIR = FIX / "FoodData_Central_sr_legacy_food_csv_2018-04"
FND_DIR = FIX / "FoodData_Central_foundation_food_csv_2026-10-29"


def make_zip(src_dir: Path, dest: Path, drop: tuple[str, ...] = ()) -> Path:
    """Zip a fixture folder the way USDA does (files nested in a top-level folder)."""
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(src_dir.iterdir()):
            if p.name not in drop:
                z.write(p, f"{src_dir.name}/{p.name}")
    return dest


@pytest.fixture()
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("NUTRIFORGE_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("NUTRIFORGE_ALLOW_DOWNLOAD", "false")
    monkeypatch.setenv("NUTRIFORGE_AUTO_IMPORT", "")
    monkeypatch.delenv("NUTRIFORGE_DATABASE_URL", raising=False)
    monkeypatch.delenv("NUTRIFORGE_STATIC_DIR", raising=False)
    from nutriforge import config

    config.get_settings.cache_clear()
    st = config.get_settings()
    from nutriforge import app_state

    app_state.bootstrap(st)
    yield st
    config.get_settings.cache_clear()


@pytest.fixture()
def loaded(settings, tmp_path):
    """Database with both fixture datasets imported from zip archives in the imports folder."""
    from nutriforge import app_state

    make_zip(SR_DIR, settings.imports_dir / f"{SR_DIR.name}.zip")
    make_zip(FND_DIR, settings.imports_dir / f"{FND_DIR.name}.zip")
    app_state.run_import(settings, "sr_legacy")
    app_state.run_import(settings, "foundation")
    return settings


@pytest.fixture()
def client(loaded):
    from fastapi.testclient import TestClient
    from nutriforge.main import create_app

    with TestClient(create_app(run_bootstrap=False)) as c:
        yield c


@pytest.fixture()
def session(loaded):
    from nutriforge import db

    with db.session_scope() as s:
        yield s


def food_id(client, fdc_id: int) -> int:
    from nutriforge import db
    from nutriforge.models import Food
    from sqlalchemy import select

    with db.session_scope() as s:
        return s.scalar(select(Food.id).where(Food.fdc_id == fdc_id))


@pytest.fixture()
def fid(client):
    return lambda fdc: food_id(client, fdc)


__all__ = ["make_zip", "SR_DIR", "FND_DIR", "shutil"]
