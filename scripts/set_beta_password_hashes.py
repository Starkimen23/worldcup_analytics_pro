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
    raise RuntimeError(
        "Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY in .env"
    )

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Contraseñas beta que ya habían quedado definidas.
BETA_PASSWORDS = {
    "silvana": "dingo1234$",
    "laura": "laura123#",
    "alejandro": "ale1234#",
}


def main() -> int:
    dry_run = "--dry-run" in sys.argv

    sb = create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)

    print("Updating beta password hashes in public.app_users")
    print(f"dry_run={dry_run}")

    for username, plain_password in BETA_PASSWORDS.items():
        password_hash = pwd_context.hash(plain_password)

        existing = (
            sb.table("app_users")
            .select("id,username,role,plan,plan_status,access_expires_at")
            .eq("username", username)
            .limit(1)
            .execute()
        )

        if not existing.data:
            print(f"[WARN] user not found: {username}")
            continue

        user = existing.data[0]

        print(
            f"[OK] found {username} | "
            f"role={user.get('role')} | "
            f"plan={user.get('plan')} | "
            f"status={user.get('plan_status')}"
        )

        if dry_run:
            print(f"[DRY-RUN] would update password_hash for {username}")
            continue

        result = (
            sb.table("app_users")
            .update(
                {
                    "password_hash": password_hash,
                    "updated_at": "now()",
                }
            )
            .eq("username", username)
            .execute()
        )

        if not result.data:
            print(f"[WARN] update returned no data for {username}")
        else:
            print(f"[UPDATED] password_hash set for {username}")

    print("Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())