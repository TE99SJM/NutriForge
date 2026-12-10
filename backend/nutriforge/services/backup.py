"""SQLite backup and restore using the online backup API (safe while the app is running)."""
from __future__ import annotations

import shutil
import sqlite3
from datetime import datetime
from pathlib import Path


class BackupError(RuntimeError):
    pass


def sqlite_path(url: str) -> Path:
    if not url.startswith("sqlite:///"):
        raise BackupError("built-in backup supports SQLite only; use pg_dump for PostgreSQL")
    return Path(url.removeprefix("sqlite:///"))


def create_backup(db_url: str, backups_dir: Path, label: str = "") -> Path:
    src = sqlite_path(db_url)
    if not src.exists():
        raise BackupError(f"database not found: {src}")
    backups_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    dest = backups_dir / f"nutriforge-{stamp}{('-' + label) if label else ''}.db"
    with sqlite3.connect(src) as s, sqlite3.connect(dest) as d:
        s.backup(d)
    verify(dest)
    return dest


def verify(path: Path) -> dict:
    try:
        with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as c:
            ok = c.execute("PRAGMA integrity_check").fetchone()[0]
            if ok != "ok":
                raise BackupError(f"integrity check failed: {ok}")
            tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not {"food", "alembic_version"} <= tables:
                raise BackupError("file is not a NutriForge database")
            rev = c.execute("SELECT version_num FROM alembic_version").fetchone()
            foods = c.execute("SELECT count(*) FROM food").fetchone()[0]
            custom = c.execute("SELECT count(*) FROM food WHERE is_custom = 1").fetchone()[0]
    except sqlite3.DatabaseError as e:
        raise BackupError(f"not a valid SQLite database: {e}") from e
    return {"revision": rev[0] if rev else None, "foods": foods, "custom_foods": custom}


def list_backups(backups_dir: Path) -> list[dict]:
    out = []
    for p in sorted(backups_dir.glob("*.db"), reverse=True):
        out.append({"name": p.name, "bytes": p.stat().st_size,
                    "modified": datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds")})
    return out


def restore_backup(db_url: str, backup_file: Path, backups_dir: Path) -> dict:
    """Replace the live database with a backup. Stop the web app first.

    A safety backup of the current database is taken before anything is overwritten.
    """
    info = verify(backup_file)
    dest = sqlite_path(db_url)
    safety = None
    if dest.exists():
        safety = create_backup(db_url, backups_dir, label="pre-restore")
    for suffix in ("-wal", "-shm"):
        side = Path(str(dest) + suffix)
        if side.exists():
            side.unlink()
    tmp = dest.with_suffix(".restoring")
    shutil.copy2(backup_file, tmp)
    tmp.replace(dest)
    return {**info, "safety_backup": str(safety) if safety else None}
