"""Apply supabase/migrations/*.sql to DATABASE_URL in filename order.

Usage (from repo root, with the API virtualenv):
    apps/api/.venv/Scripts/python scripts/apply_migrations.py

Uses the backend's own engine (same driver and TLS settings, DATABASE_URL from
the environment or apps/api/.env) and records applied files in
public.schema_migrations so each file runs once. Each file runs in one transaction.
Migration files must not use dollar-quoted bodies (statements are split on ';').
"""

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API_DIR = ROOT / "apps" / "api"
MIGRATIONS = ROOT / "supabase" / "migrations"

sys.path.insert(0, str(API_DIR))
os.chdir(API_DIR)  # so Settings finds apps/api/.env

from sqlalchemy import text  # noqa: E402

from app.database.session import get_engine  # noqa: E402


def statements(sql: str) -> list[str]:
    without_comments = re.sub(r"--[^\n]*", "", sql)
    return [s.strip() for s in without_comments.split(";") if s.strip()]


def main() -> None:
    engine = get_engine()
    if engine.dialect.name != "postgresql":
        sys.exit("DATABASE_URL must point to PostgreSQL")
    with engine.begin() as conn:
        conn.execute(text(
            "create table if not exists public.schema_migrations "
            "(filename text primary key, applied_at timestamptz not null default now())"
        ))
        conn.execute(text("alter table public.schema_migrations enable row level security"))
        applied = set(conn.execute(text("select filename from public.schema_migrations")).scalars())

    for path in sorted(MIGRATIONS.glob("*.sql")):
        if path.name in applied:
            print(f"skip   {path.name}")
            continue
        with engine.begin() as conn:
            for stmt in statements(path.read_text(encoding="utf-8")):
                conn.exec_driver_sql(stmt)
            conn.execute(text("insert into public.schema_migrations (filename) values (:f)"), {"f": path.name})
        print(f"apply  {path.name}")


if __name__ == "__main__":
    main()
