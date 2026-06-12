"""Password reset workflow for Supabase-backed app users.

The current product stores users in public.app_users instead of Supabase Auth.
Since the table does not include reset-token columns, this module keeps short
lived, hashed reset tokens in a backend-only local store and updates only
password_hash in Supabase after token confirmation.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import secrets
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import quote

import requests

from backend.auth.supabase_users import (
    AppUserAuthError,
    AppUserRegistrationError,
    get_app_user_by_email,
    get_app_user_by_username,
    public_app_user,
    update_app_user_password,
)
from src.config import DEFAULT_ENCODING
from src.paths import DATA_DIR

logger = logging.getLogger(__name__)

RESET_STORE_PATH = DATA_DIR / "auth" / "password_reset_tokens.json"
DEFAULT_RESET_TOKEN_MINUTES = 30
GENERIC_RESET_MESSAGE = (
    "Si existe una cuenta con esos datos, enviaremos instrucciones para restablecer la contrasena."
)


class PasswordResetError(ValueError):
    """Raised when a password reset token cannot be used."""


def request_password_reset(identifier: str) -> dict[str, Any]:
    """Create a reset token for a known user and deliver it if configured."""
    expires_minutes = _reset_token_minutes()
    user = _find_user(identifier)
    response: dict[str, Any] = {
        "message": GENERIC_RESET_MESSAGE,
        "expires_minutes": expires_minutes,
    }
    if not user:
        return response

    token = secrets.token_urlsafe(32)
    expires_at = datetime.now(UTC) + timedelta(minutes=expires_minutes)
    records = _active_records()
    records.append(
        {
            "token_hash": _hash_token(token),
            "user_id": str(user.get("id") or user.get("user_id") or ""),
            "username": str(user.get("username") or ""),
            "email": str(user.get("email") or ""),
            "created_at": datetime.now(UTC).isoformat(),
            "expires_at": expires_at.isoformat(),
            "used_at": None,
        }
    )
    _write_records(records)
    _deliver_reset_token(user, token, expires_minutes)

    if _allow_debug_token():
        response["debug_reset_token"] = token
    return response


def confirm_password_reset(token: str, new_password: str) -> dict[str, Any]:
    """Validate a reset token and replace the user's password hash."""
    token_hash = _hash_token(token)
    records = _active_records()
    now = datetime.now(UTC)
    match_index = None
    match = None
    for index, record in enumerate(records):
        if record.get("token_hash") == token_hash and not record.get("used_at"):
            expires_at = _parse_datetime(record.get("expires_at"))
            if not expires_at or expires_at < now:
                break
            match_index = index
            match = record
            break
    if match_index is None or match is None:
        raise PasswordResetError("Token invalido o expirado.")

    try:
        safe_user = update_app_user_password(str(match.get("user_id") or ""), new_password)
    except AppUserRegistrationError:
        raise
    except AppUserAuthError as exc:
        raise PasswordResetError("No se pudo actualizar la contrasena.") from exc

    records[match_index]["used_at"] = now.isoformat()
    _write_records(records)
    return {"message": "Contrasena actualizada. Ya puedes iniciar sesion.", "user": safe_user}


def _find_user(identifier: str) -> dict[str, Any] | None:
    value = str(identifier or "").strip()
    if not value:
        return None
    if "@" in value:
        return get_app_user_by_email(value)
    user = get_app_user_by_username(value)
    if user:
        return user
    return get_app_user_by_email(value)


def _deliver_reset_token(user: dict[str, Any], token: str, expires_minutes: int) -> None:
    webhook_url = os.getenv("PASSWORD_RESET_WEBHOOK_URL", "").strip()
    if not webhook_url:
        return
    reset_url = _reset_url(token)
    payload = {
        "event": "password_reset_requested",
        "username": public_app_user(user)["username"],
        "email": public_app_user(user).get("email"),
        "display_name": public_app_user(user)["display_name"],
        "reset_url": reset_url,
        "reset_token": token,
        "expires_minutes": expires_minutes,
    }
    try:
        requests.post(webhook_url, json=payload, timeout=8).raise_for_status()
    except Exception:  # pragma: no cover - depends on external email automation.
        logger.warning("password_reset_webhook_failed", exc_info=True)


def _reset_url(token: str) -> str:
    base_url = os.getenv("FRONTEND_PUBLIC_URL") or os.getenv("APP_PUBLIC_URL") or "http://localhost:3000"
    return f"{base_url.rstrip('/')}/login?reset_token={quote(token)}"


def _active_records() -> list[dict[str, Any]]:
    records = _read_records()
    now = datetime.now(UTC)
    return [
        record
        for record in records
        if record.get("used_at") or ((_parse_datetime(record.get("expires_at")) or now) >= now)
    ]


def _read_records() -> list[dict[str, Any]]:
    if not RESET_STORE_PATH.exists() or RESET_STORE_PATH.stat().st_size == 0:
        return []
    try:
        data = json.loads(RESET_STORE_PATH.read_text(encoding=DEFAULT_ENCODING))
    except json.JSONDecodeError:
        return []
    return data if isinstance(data, list) else []


def _write_records(records: list[dict[str, Any]]) -> None:
    RESET_STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    temp_path = RESET_STORE_PATH.with_suffix(".tmp")
    temp_path.write_text(json.dumps(records, indent=2, ensure_ascii=True), encoding=DEFAULT_ENCODING)
    temp_path.replace(RESET_STORE_PATH)


def _hash_token(token: str) -> str:
    secret = os.getenv("JWT_SECRET_KEY", "local-reset-secret")
    return hashlib.sha256(f"{secret}:{token}".encode("utf-8")).hexdigest()


def _reset_token_minutes() -> int:
    try:
        return max(5, min(240, int(os.getenv("PASSWORD_RESET_TOKEN_MINUTES", str(DEFAULT_RESET_TOKEN_MINUTES)))))
    except ValueError:
        return DEFAULT_RESET_TOKEN_MINUTES


def _allow_debug_token() -> bool:
    return os.getenv("PASSWORD_RESET_ALLOW_DEBUG_TOKEN", "false").strip().lower() in {"1", "true", "yes", "on"}


def _parse_datetime(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
