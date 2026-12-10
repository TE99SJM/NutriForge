from __future__ import annotations

from sqlalchemy import delete, insert
from sqlalchemy.orm import Session

from .. import dri
from ..models import DriValue


def seed_dri(s: Session) -> int:
    rows = dri.rows()
    s.execute(delete(DriValue))
    s.execute(insert(DriValue), [r.__dict__ for r in rows])
    return len(rows)
