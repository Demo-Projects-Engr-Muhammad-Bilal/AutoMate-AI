"""Grant (or revoke) admin-dashboard access for an existing Supabase Auth user.

The user must already exist in Supabase > Authentication > Users (created by the
showroom owner, with a password only they know). This script never handles passwords.

Usage (repo root, API virtualenv, DATABASE_URL in apps/api/.env):
    apps/api/.venv/Scripts/python scripts/grant_admin.py someone@example.com
    apps/api/.venv/Scripts/python scripts/grant_admin.py someone@example.com --revoke
    apps/api/.venv/Scripts/python scripts/grant_admin.py --list
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API_DIR = ROOT / "apps" / "api"
sys.path.insert(0, str(API_DIR))
os.chdir(API_DIR)

from sqlalchemy import text  # noqa: E402

from app.database.session import get_engine  # noqa: E402


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    with get_engine().begin() as conn:
        if "--list" in sys.argv:
            for email, created in conn.execute(text("select email, created_at from public.admin_users order by created_at")):
                print(f"{email}  (since {created:%Y-%m-%d})")
            return
        if len(args) != 1:
            sys.exit(__doc__)
        email = args[0].strip().lower()
        if "--revoke" in sys.argv:
            removed = conn.execute(text("delete from public.admin_users where lower(email) = :e"), {"e": email}).rowcount
            print(f"revoked admin access for {email}" if removed else f"{email} was not an admin")
            return
        user = conn.execute(
            text("select id, email, email_confirmed_at from auth.users where lower(email) = :e"), {"e": email}
        ).first()
        if user is None:
            sys.exit(f"No Supabase Auth user with email {email}. Create it in Authentication > Users first.")
        if user.email_confirmed_at is None:
            print("warning: this user's email is not confirmed yet; Supabase will refuse sign-in until it is.")
        conn.execute(
            text(
                "insert into public.admin_users (user_id, email) values (:id, :email) "
                "on conflict (user_id) do update set email = excluded.email"
            ),
            {"id": user.id, "email": user.email},
        )
        print(f"granted admin access to {user.email}")


if __name__ == "__main__":
    main()
