"""Local JSON storage for private beta users."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.paths import DATA_DIR

BETA_USERS_PATH = DATA_DIR / "beta_users.json"


def load_beta_users(path: Path | None = None) -> list[dict[str, Any]]:
    """Load beta users from local JSON file."""
    path = path or BETA_USERS_PATH
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def save_beta_users(users: list[dict[str, Any]], path: Path | None = None) -> Path:
    """Persist beta users to local JSON."""
    path = path or BETA_USERS_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(users, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def find_beta_user(username: str, path: Path | None = None) -> dict[str, Any] | None:
    """Find a beta user by username."""
    username = username.strip().lower()
    for user in load_beta_users(path):
        if str(user.get("username", "")).lower() == username:
            return user
    return None


def public_user(user: dict[str, Any]) -> dict[str, str]:
    """Remove sensitive fields from a user record."""
    return {
        "user_id": str(user.get("id") or user.get("user_id") or ""),
        "username": str(user.get("username", "")),
        "display_name": str(user.get("display_name") or user.get("username", "")),
        "role": str(user.get("role", "beta")),
        "plan": str(user.get("plan", "premium")),
        "plan_status": str(user.get("plan_status", "active")),
        "access_expires_at": str(user.get("access_expires_at") or ""),
    }
