"""Apply supabase/migrations/*.sql to DATABASE_URL in filename order.

Usage (from repo root, with the API virtualenv):
    apps/api/.venv/Scripts/python scripts/apply_migrations.py

Records applied files in public.schema_migrations so each file runs once.
Reads DATABASE_URL from the environment or apps/api/.env.
"""

import os
import sys
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "supabase" / "migrations"


def database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    env_file = ROOT / "apps" / "api" / ".env"
    if not url and env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if line.startswith("DATABASE_URL="):
                url = line.split("=", 1)[1].strip().strip('"')
    if not url or not url.startswith(("postgres://", "postgresql")):
        sys.exit("DATABASE_URL must be set to a PostgreSQL URL")
    return url.replace("postgresql+psycopg://", "postgresql://")


def main() -> None:
    with psycopg.connect(database_url(), autocommit=True) as conn:
        conn.execute(
            "create table if not exists public.schema_migrations "
            "(filename text primary key, applied_at timestamptz not null default now())"
        )
        conn.execute("alter table public.schema_migrations enable row level security")
        applied = {row[0] for row in conn.execute("select filename from public.schema_migrations")}
        for path in sorted(MIGRATIONS.glob("*.sql")):
            if path.name in applied:
                print(f"skip   {path.name}")
                continue
            with conn.transaction():
                conn.execute(path.read_text(encoding="utf-8"))
                conn.execute("insert into public.schema_migrations (filename) values (%s)", (path.name,))
            print(f"apply  {path.name}")


if __name__ == "__main__":
    main()
