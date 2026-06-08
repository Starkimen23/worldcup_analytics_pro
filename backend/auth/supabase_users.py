"""Supabase-backed beta user authentication."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from backend.auth.security import hash_password, password_needs_rehash, verify_password
from backend.db.supabase_client import SupabaseConfigError, get_supabase_admin_client

APP_USERS_TABLE = "app_users"
APP_USER_COLUMNS = (
    "id,username,email,display_name,role,plan,plan_status,access_expires_at,"
    "stripe_customer_id,stripe_session_id,password_hash,last_login_at,created_at,updated_at"
)
ACTIVE_PLAN_STATUSES = {"active", "trialing"}


class AppUserAuthError(ValueError):
    """Raised when credentials are invalid."""


class AppUserAccessError(ValueError):
    """Raised when credentials are valid but access is inactive or expired."""


def get_app_user_by_username(username: str, client: Any | None = None) -> dict[str, Any] | None:
    """Fetch an app user from public.app_users by username."""
    username = username.strip()
    if not username:
        return None
    client = client or get_supabase_admin_client()
    response = _execute(
        client.table(APP_USERS_TABLE)
        .select(APP_USER_COLUMNS)
        .eq("username", username)
        .limit(1)
    )
    data = list(response.data or [])
    if not data and username != username.lower():
        response = _execute(
            client.table(APP_USERS_TABLE)
            .select(APP_USER_COLUMNS)
            .eq("username", username.lower())
            .limit(1)
        )
        data = list(response.data or [])
    return dict(data[0]) if data else None


def authenticate_app_user(username: str, password: str) -> dict[str, Any]:
    """Authenticate a Supabase app user and return the public user payload."""
    client = get_supabase_admin_client()
    user = get_app_user_by_username(username, client=client)
    if not user or not verify_password(password, str(user.get("password_hash") or "")):
        raise AppUserAuthError("Usuario o contrasena incorrectos.")

    if not is_user_access_active(user):
        raise AppUserAccessError("Tu acceso no esta activo o ya expiro.")

    updates = _successful_login_updates(user, password)
    _execute(client.table(APP_USERS_TABLE).update(updates).eq("id", user["id"]))
    user.update(updates)
    return public_app_user(user)


def public_app_user(user: dict[str, Any]) -> dict[str, Any]:
    """Return a frontend-safe user payload."""
    username = str(user.get("username") or "").strip()
    return {
        "user_id": str(user.get("id") or user.get("user_id") or ""),
        "username": username,
        "email": _optional_str(user.get("email")),
        "display_name": str(user.get("display_name") or username),
        "role": str(user.get("role") or "beta"),
        "plan": str(user.get("plan") or "premium"),
        "plan_status": str(user.get("plan_status") or "active"),
        "access_expires_at": _optional_str(user.get("access_expires_at")),
    }


def public_user_from_token_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Build the public user shape from the JWT payload."""
    username = str(payload.get("username") or payload.get("sub") or "").strip()
    return {
        "user_id": _optional_str(payload.get("user_id")),
        "username": username,
        "email": _optional_str(payload.get("email")),
        "display_name": str(payload.get("display_name") or username),
        "role": str(payload.get("role") or "beta"),
        "plan": str(payload.get("plan") or "premium"),
        "plan_status": str(payload.get("plan_status") or "active"),
        "access_expires_at": _optional_str(payload.get("access_expires_at")),
    }


def is_user_access_active(user: dict[str, Any]) -> bool:
    """Return whether plan status and beta expiry allow login."""
    status = str(user.get("plan_status") or "").strip().lower()
    if status and status not in ACTIVE_PLAN_STATUSES:
        return False
    expires_at = _parse_datetime(user.get("access_expires_at"))
    if expires_at and expires_at < datetime.now(UTC):
        return False
    return True


def _successful_login_updates(user: dict[str, Any], plain_password: str) -> dict[str, Any]:
    now = datetime.now(UTC).isoformat()
    updates: dict[str, Any] = {
        "last_login_at": now,
        "updated_at": now,
    }
    current_hash = str(user.get("password_hash") or "")
    if password_needs_rehash(current_hash):
        updates["password_hash"] = hash_password(plain_password)
    return updates


def _execute(query: Any) -> Any:
    try:
        return query.execute()
    except SupabaseConfigError:
        raise
    except Exception as exc:
        raise SupabaseConfigError(
            "Supabase auth query failed. Check SUPABASE_URL, "
            "SUPABASE_SERVICE_ROLE_KEY and public.app_users permissions."
        ) from exc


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


def _optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value)
    return text if text else None

