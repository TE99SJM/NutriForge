"""Full-text ingredient search.

SQLite: an FTS5 index over name, aliases and category (rowid == food.id), ranked with bm25
plus a boost for names that start with the query. Other databases: a LIKE fallback.
"""
from __future__ import annotations

import re

from sqlalchemy import text
from sqlalchemy.orm import Session

FTS_DDL = ("CREATE VIRTUAL TABLE IF NOT EXISTS food_fts USING fts5("
           "name, aliases, category, tokenize='unicode61 remove_diacritics 2')")

_INDEX_SQL = """
INSERT INTO food_fts(rowid, name, aliases, category)
SELECT f.id, f.name,
       COALESCE((SELECT group_concat(a.alias, ' ; ') FROM food_alias a WHERE a.food_id = f.id), ''),
       COALESCE(c.description, '')
FROM food f LEFT JOIN food_category c ON c.id = f.category_id
"""


def fts_available(session: Session) -> bool:
    if session.bind.dialect.name != "sqlite":
        return False
    row = session.execute(text("SELECT name FROM sqlite_master WHERE name='food_fts'")).first()
    return row is not None


def ensure_index(session: Session) -> None:
    if session.bind.dialect.name == "sqlite":
        session.execute(text(FTS_DDL))


def rebuild_index(session: Session) -> None:
    if session.bind.dialect.name != "sqlite":
        return
    ensure_index(session)
    session.execute(text("DELETE FROM food_fts"))
    session.execute(text(_INDEX_SQL))


def reindex_food(session: Session, food_id: int) -> None:
    if not fts_available(session):
        return
    session.execute(text("DELETE FROM food_fts WHERE rowid = :i"), {"i": food_id})
    session.execute(text(_INDEX_SQL + " WHERE f.id = :i"), {"i": food_id})


def remove_food(session: Session, food_id: int) -> None:
    if fts_available(session):
        session.execute(text("DELETE FROM food_fts WHERE rowid = :i"), {"i": food_id})


_TOKEN = re.compile(r"[\w]+", re.UNICODE)


def tokens(q: str) -> list[str]:
    return [t.lower() for t in _TOKEN.findall(q)][:12]


def fts_query(q: str) -> str | None:
    """Turn user text into a safe FTS5 query: every token must match as a prefix."""
    toks = tokens(q)
    if not toks:
        return None
    return " AND ".join(f'"{t}"*' for t in toks)
