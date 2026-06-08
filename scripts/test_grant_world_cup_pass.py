"""Dry-run a World Cup Pass grant by email."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:  # noqa: E402
    from dotenv import load_dotenv
except Exception:  # pragma: no cover
    load_dotenv = None

from backend.billing.repository import get_user_by_email, grant_world_cup_pass_access  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Dry-run grant of World Cup Pass access.")
    parser.add_argument("--email", required=True, help="Existing app_users email to inspect.")
    parser.add_argument("--write", action="store_true", help="Actually write the grant. Defaults to dry-run.")
    args = parser.parse_args()

    if load_dotenv:
        load_dotenv(PROJECT_ROOT / ".env", override=False)

    user = get_user_by_email(args.email)
    if not user:
        raise SystemExit("User not found.")

    result = grant_world_cup_pass_access(
        str(user["id"]),
        {
            "stripe_session_id": "dry_run_session",
            "stripe_customer_id": user.get("stripe_customer_id"),
        },
        dry_run=not args.write,
    )
    safe = {
        "email": args.email,
        "dry_run": not args.write,
        "user_id": str(user["id"]),
        "updates": result["updates"],
        "before": result["before"],
        "after": result["after"],
    }
    print(json.dumps(safe, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

