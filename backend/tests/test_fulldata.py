"""Optional: import the complete USDA archives. Run with NUTRIFORGE_FULL_FDC_DIR=/path/to/dir."""
from __future__ import annotations

import os
from pathlib import Path

import pytest
from sqlalchemy import func, select

FULL = os.environ.get("NUTRIFORGE_FULL_FDC_DIR")
pytestmark = [pytest.mark.fulldata, pytest.mark.skipif(not FULL, reason="NUTRIFORGE_FULL_FDC_DIR not set")]


def test_full_import(settings):
    from nutriforge import app_state, db
    from nutriforge.models import Food

    root = Path(FULL)
    for ds, pat in (("sr_legacy", "*sr_legacy*"), ("foundation", "*foundation*")):
        d = next(p for p in sorted(root.glob(pat)) if p.is_dir())
        app_state.run_import(settings, ds, path=d)
    with db.session_scope() as s:
        counts = dict(s.execute(select(Food.data_type, func.count()).group_by(Food.data_type)).all())
    assert counts["sr_legacy_food"] == 7793
    assert counts["foundation_food"] > 300
