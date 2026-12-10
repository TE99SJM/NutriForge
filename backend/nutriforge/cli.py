"""Command-line interface: `nutriforge <command>`.

  serve                     run the web app (uvicorn)
  init-db                   create/upgrade the schema and seed DRI reference values
  import-fdc DATASET        import sr_legacy or foundation (from DATA_DIR/imports, a --path, or download)
  backup                    write a verified SQLite backup to DATA_DIR/backups
  restore FILE              replace the database with a backup (stop the web app first)
  verify-backup FILE        check a backup file without restoring it
  rebuild-search            rebuild the full-text search index
  stats                     print food and nutrient counts
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from sqlalchemy import func, select

from . import app_state, db
from .config import get_settings
from .services import backup as backup_svc


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="nutriforge", description="NutriForge command-line tools")
    sub = p.add_subparsers(dest="cmd", required=True)
    sv = sub.add_parser("serve")
    sv.add_argument("--host", default="0.0.0.0")
    sv.add_argument("--port", type=int, default=8090)
    sub.add_parser("init-db")
    imp = sub.add_parser("import-fdc")
    imp.add_argument("dataset", choices=["sr_legacy", "foundation", "all"])
    imp.add_argument("--path", type=Path, help="zip archive or extracted folder")
    imp.add_argument("--download", action="store_true", help="download from fdc.nal.usda.gov if not found locally")
    sub.add_parser("backup")
    r = sub.add_parser("restore")
    r.add_argument("file", type=Path)
    r.add_argument("--yes", action="store_true", help="do not ask for confirmation")
    v = sub.add_parser("verify-backup")
    v.add_argument("file", type=Path)
    sub.add_parser("rebuild-search")
    sub.add_parser("stats")
    a = p.parse_args(argv)
    st = get_settings()

    if a.cmd == "serve":
        import uvicorn

        uvicorn.run("nutriforge.main:app", host=a.host, port=a.port, log_level=st.log_level)
        return 0
    if a.cmd == "restore":
        f = a.file if a.file.is_absolute() or a.file.exists() else st.backups_dir / a.file
        if not a.yes:
            ans = input(f"Replace the current database with {f.name}? A safety backup is taken first. [y/N] ")
            if ans.strip().lower() != "y":
                print("cancelled")
                return 1
        print(json.dumps(backup_svc.restore_backup(st.resolved_database_url, f, st.backups_dir), indent=2))
        return 0
    if a.cmd == "verify-backup":
        print(json.dumps(backup_svc.verify(a.file), indent=2))
        return 0

    app_state.bootstrap(st)
    if a.cmd == "init-db":
        print("database ready:", st.resolved_database_url)
    elif a.cmd == "import-fdc":
        ds = ["sr_legacy", "foundation"] if a.dataset == "all" else [a.dataset]
        for d in ds:
            res = app_state.run_import(st, d, a.path if len(ds) == 1 else None,
                                       allow_download=a.download or st.allow_download)
            print(json.dumps(res))
    elif a.cmd == "backup":
        out = backup_svc.create_backup(st.resolved_database_url, st.backups_dir)
        print(out)
    elif a.cmd == "rebuild-search":
        from .services.search import rebuild_index

        with db.session_scope() as s:
            rebuild_index(s)
        print("search index rebuilt")
    elif a.cmd == "stats":
        from .models import Food, FoodCanonical, FoodNutrient

        with db.session_scope() as s:
            print(json.dumps({
                "foods": dict(s.execute(select(Food.data_type, func.count()).group_by(Food.data_type)).all()),
                "nutrient_values": s.scalar(select(func.count()).select_from(FoodNutrient)),
                "canonical_values": s.scalar(select(func.count()).select_from(FoodCanonical)),
            }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
