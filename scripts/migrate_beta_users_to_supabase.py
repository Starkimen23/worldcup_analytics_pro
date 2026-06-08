"""Migrate local beta users into Supabase public.app_users."""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:  # noqa: E402
    from dotenv import load_dotenv
except Exception:  # pragma: no cover
    load_dotenv = None

from backend.auth.beta_users import load_beta_users  # noqa: E402
from backend.auth.security import hash_password  # noqa: E402
from backend.db.supabase_client import get_supabase_admin_client  # noqa: E402

APP_USERS_TABLE = "app_users"
BETA_ACCESS_EXPIRES_AT = "2026-07-31T23:59:59+00:00"


def build_app_user_payload(user: dict[str, Any]) -> dict[str, Any]:
    """Build a Supabase app_users upsert payload without exposing secrets."""
    username = str(user.get("username") or "").strip().lower()
    if not username:
        raise ValueError("Beta user is missing username.")

    now = datetime.now(UTC).isoformat()
    payload: dict[str, Any] = {
        "username": username,
        "display_name": str(user.get("display_name") or username),
        "role": str(user.get("role") or "beta"),
        "plan": "pro",
        "plan_status": "active",
        "access_expires_at": BETA_ACCESS_EXPIRES_AT,
        "password_hash": _password_hash_from_source(user),
        "updated_at": now,
    }
    email = str(user.get("email") or "").strip().lower()
    if email:
        payload["email"] = email
    return payload


def migrate_beta_users(dry_run: bool = False) -> list[str]:
    """Upsert local beta users into Supabase and return migrated usernames."""
    users = load_beta_users()
    payloads = [build_app_user_payload(user) for user in users]
    if not dry_run:
        client = get_supabase_admin_client()
        for payload in payloads:
            client.table(APP_USERS_TABLE).upsert(payload, on_conflict="username").execute()
    return [payload["username"] for payload in payloads]


def _password_hash_from_source(user: dict[str, Any]) -> str:
    plain_password = user.get("password")
    if plain_password:
        return hash_password(str(plain_password))
    password_hash = str(user.get("password_hash") or "")
    if password_hash:
        return password_hash
    username = str(user.get("username") or "<missing>")
    raise ValueError(f"Beta user {username!r} has neither password nor password_hash.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Migrate beta users to Supabase app_users.")
    parser.add_argument("--dry-run", action="store_true", help="Validate and print usernames without writing.")
    args = parser.parse_args()

    if load_dotenv:
        load_dotenv(PROJECT_ROOT / ".env", override=False)

    for username in migrate_beta_users(dry_run=args.dry_run):
        print(username)


if __name__ == "__main__":
    main()

