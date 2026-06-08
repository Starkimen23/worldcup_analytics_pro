from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from passlib.context import CryptContext
from supabase import create_client


PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY")

if not SUPABASE_URL or not SUPABASE_SERVICE_ROLE_KEY:
    raise RuntimeError("Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY in .env")

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


FREE_USER = {
    "username": "testfree",
    "email": "testfree@draftanalytica.com",
    "display_name": "Usuario Free Test",
    "password": "free1234$",
    "role": "user",
    "plan": "free",
    "plan_status": "active",
    "access_expires_at": None,
}


def main() -> int:
    dry_run = "--dry-run" in sys.argv

    sb = create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)

    existing = (
        sb.table("app_users")
        .select("id,username,email,plan,plan_status,access_expires_at")
        .or_(f"username.eq.{FREE_USER['username']},email.eq.{FREE_USER['email']}")
        .limit(1)
        .execute()
    )

    password_hash = pwd_context.hash(FREE_USER["password"])

    payload = {
        "username": FREE_USER["username"],
        "email": FREE_USER["email"],
        "display_name": FREE_USER["display_name"],
        "password_hash": password_hash,
        "role": FREE_USER["role"],
        "plan": FREE_USER["plan"],
        "plan_status": FREE_USER["plan_status"],
        "access_expires_at": FREE_USER["access_expires_at"],
    }

    print("Free test user:")
    print(f"username={FREE_USER['username']}")
    print(f"email={FREE_USER['email']}")
    print(f"password={FREE_USER['password']}")
    print(f"dry_run={dry_run}")

    if dry_run:
        if existing.data:
            print("[DRY-RUN] User exists. Would update to Free.")
        else:
            print("[DRY-RUN] User does not exist. Would create Free user.")
        return 0

    if existing.data:
        user_id = existing.data[0]["id"]
        result = (
            sb.table("app_users")
            .update(
                {
                    **payload,
                    "updated_at": "now()",
                }
            )
            .eq("id", user_id)
            .execute()
        )
        print(f"[UPDATED] Existing user converted to Free: {result.data}")
    else:
        result = (
            sb.table("app_users")
            .insert(payload)
            .execute()
        )
        print(f"[CREATED] Free user created: {result.data}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())