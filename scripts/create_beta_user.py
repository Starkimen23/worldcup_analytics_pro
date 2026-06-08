"""Create or update a private beta user."""

from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.auth.beta_users import BETA_USERS_PATH, load_beta_users, save_beta_users
from backend.auth.security import hash_password

VALID_ROLES = {"admin", "beta"}


def create_beta_user(username: str, display_name: str, role: str, password: str) -> dict:
    """Create or update a beta user record."""
    if role not in VALID_ROLES:
        raise ValueError("role must be one of: admin, beta.")
    users = load_beta_users()
    normalized = username.strip().lower()
    record = {
        "username": normalized,
        "display_name": display_name.strip() or normalized,
        "role": role,
        "password_hash": hash_password(password),
    }
    users = [user for user in users if str(user.get("username", "")).lower() != normalized]
    users.append(record)
    save_beta_users(users)
    return record


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--username", required=True)
    parser.add_argument("--display-name", required=True)
    parser.add_argument("--role", choices=sorted(VALID_ROLES), default="beta")
    args = parser.parse_args()
    password = getpass.getpass("Password: ")
    confirm = getpass.getpass("Confirm password: ")
    if password != confirm:
        raise SystemExit("Passwords do not match.")
    if len(password) < 8:
        raise SystemExit("Password must be at least 8 characters.")
    user = create_beta_user(args.username, args.display_name, args.role, password)
    print(f"User '{user['username']}' saved to {BETA_USERS_PATH}")
    print("Password was hashed and was not printed.")


if __name__ == "__main__":
    main()
