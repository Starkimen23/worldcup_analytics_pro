"""Auth dependencies for private beta mode."""

from __future__ import annotations

import os
from typing import Any

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.auth.security import decode_access_token
from backend.auth.supabase_users import is_user_access_active, public_user_from_token_payload

bearer = HTTPBearer(auto_error=False)


def is_beta_auth_enabled() -> bool:
    """Return whether beta auth is enabled for this process."""
    return os.getenv("BETA_AUTH_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}


def local_dev_user() -> dict[str, Any]:
    """Development user used only when beta auth is disabled."""
    return {
        "user_id": "local_dev",
        "username": "local_dev",
        "display_name": "Desarrollo Local",
        "role": "admin",
        "plan": "admin",
        "plan_status": "active",
        "access_expires_at": None,
    }


def require_beta_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> dict[str, Any]:
    """Require a valid beta JWT when beta auth is enabled."""
    if not is_beta_auth_enabled():
        return local_dev_user()
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token.")
    try:
        payload = decode_access_token(credentials.credentials)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
    user = public_user_from_token_payload(payload)
    if not user.get("username"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found.")
    if not is_user_access_active(user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User access is inactive or expired.")
    return user


def require_admin_user(user: dict[str, Any] = Depends(require_beta_user)) -> dict[str, Any]:
    """Require admin role when beta auth is enabled."""
    if user.get("role") != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin role required.")
    return user
