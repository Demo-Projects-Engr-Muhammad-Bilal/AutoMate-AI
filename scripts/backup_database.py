"""Back up or restore the application tables as JSON lines (Supabase's free plan has no backups).

    apps/api/.venv/Scripts/python scripts/backup_database.py backup            # -> backups/<UTC time>/
    apps/api/.venv/Scripts/python scripts/backup_database.py restore <folder>  # into EMPTY tables

DATABASE_URL comes from the environment or apps/api/.env. Restore into a database that already has
the migrations applied (scripts/apply_migrations.py) and, on Supabase, the same auth users.
Backups hold customer data: keep them private. `backups/` is ignored by git.
Not included: uploaded PDFs (Supabase Storage), vehicle photos (Cloudinary) and auth users.
"""

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API_DIR = ROOT / "apps" / "api"
sys.path.insert(0, str(API_DIR))
invoked_from = Path.cwd()
os.chdir(API_DIR)  # so Settings finds apps/api/.env

from sqlalchemy import text  # noqa: E402

import app.models  # noqa: E402,F401  (registers every table)
from app.database.session import Base, get_engine  # noqa: E402

# parents before children; request counters are not worth keeping
TABLES = [t.name for t in Base.metadata.sorted_tables if t.name != "rate_limits"]


def backup(folder: Path) -> None:
    folder.mkdir(parents=True)
    # one repeatable-read transaction, so the tables agree with each other
    with get_engine().connect().execution_options(isolation_level="REPEATABLE READ") as conn:
        for table in TABLES:
            rows = conn.execute(text(f"select row_to_json(t)::text from public.{table} t")).scalars().all()
            (folder / f"{table}.jsonl").write_text("".join(f"{row}\n" for row in rows), encoding="utf-8")
            print(f"{table}: {len(rows)}")
    print(f"Saved to {folder}")


def restore(folder: Path) -> None:
    with get_engine().begin() as conn:  # all or nothing
        for table in TABLES:
            if conn.execute(text(f"select exists(select 1 from public.{table})")).scalar():
                sys.exit(f"public.{table} is not empty; restore only into a new database")
        for table in TABLES:
            rows = (folder / f"{table}.jsonl").read_text(encoding="utf-8").split("\n")
            rows = [row for row in rows if row]
            columns = ", ".join(f'"{c}"' for c in conn.execute(text(
                "select column_name from information_schema.columns where table_schema = 'public' "
                "and table_name = :t and is_generated = 'NEVER' order by ordinal_position"), {"t": table}).scalars())
            insert = text(f"insert into public.{table} ({columns}) select {columns} "
                          f"from json_populate_record(null::public.{table}, cast(:row as json))")
            for row in rows:
                conn.execute(insert, {"row": row})
            print(f"{table}: {len(rows)}")


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in ("backup", "restore"):
        sys.exit(__doc__)
    if get_engine().dialect.name != "postgresql":
        sys.exit("DATABASE_URL must point to PostgreSQL")
    if sys.argv[1] == "backup":
        backup(ROOT / "backups" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
    else:
        restore((invoked_from / sys.argv[2]).resolve())
