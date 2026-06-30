"""Supabase-backed beta user authentication."""

from __future__ import annotations
import re
import secrets
from datetime import UTC, datetime
from typing import Any

from backend.auth.security import hash_password, password_needs_rehash, verify_password
from backend.db.supabase_client import SupabaseConfigError, get_supabase_admin_client

APP_USERS_TABLE = "app_users"
APP_USER_COLUMNS = (
    "id,username,email,display_name,role,plan,plan_status,access_expires_at,"
    "stripe_customer_id,stripe_session_id,password_hash,last_login_at,created_at,updated_at,"
    "marketing_opt_in,unsubscribed_at,email_unsubscribe_token"
)
ACTIVE_PLAN_STATUSES = {"active", "trialing"}


class AppUserAuthError(ValueError):
    """Raised when credentials are invalid."""


class AppUserAccessError(ValueError):
    """Raised when credentials are valid but access is inactive or expired."""

class AppUserAlreadyExistsError(ValueError):
    """Raised when trying to register an existing username or email."""


class AppUserRegistrationError(ValueError):
    """Raised when registration data is invalid."""


def update_app_user_password(user_id: str, new_password: str, client: Any | None = None) -> dict[str, Any]:
    """Update an app user's password_hash and return the public user payload."""
    user_id = str(user_id or "").strip()
    if not user_id:
        raise AppUserRegistrationError("Usuario invalido.")
    _validate_password(new_password)
    client = client or get_supabase_admin_client()
    now = datetime.now(UTC).isoformat()
    response = _execute(
        client.table(APP_USERS_TABLE)
        .update({"password_hash": hash_password(new_password), "updated_at": now})
        .eq("id", user_id)
    )
    data = list(response.data or [])
    if not data:
        raise AppUserAuthError("Usuario no encontrado.")
    return public_app_user(dict(data[0]))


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


def get_app_user_by_email(email: str, client: Any | None = None) -> dict[str, Any] | None:
    """Fetch an app user from public.app_users by email."""
    email = email.strip().lower()
    if not email:
        return None
    client = client or get_supabase_admin_client()
    response = _execute(
        client.table(APP_USERS_TABLE)
        .select(APP_USER_COLUMNS)
        .eq("email", email)
        .limit(1)
    )
    data = list(response.data or [])
    return dict(data[0]) if data else None


def get_app_user_by_identifier(identifier: str, client: Any | None = None) -> dict[str, Any] | None:
    """Fetch an app user by username or email."""
    value = str(identifier or "").strip()
    if not value:
        return None
    client = client or get_supabase_admin_client()
    if "@" in value:
        return get_app_user_by_email(value, client=client) or get_app_user_by_username(value, client=client)
    return get_app_user_by_username(value, client=client) or get_app_user_by_email(value, client=client)


def create_app_user(
    username: str,
    email: str,
    password: str,
    display_name: str | None = None,
) -> dict[str, Any]:
    """Create a Supabase app user and return the public user payload."""
    client = get_supabase_admin_client()

    normalized_username = _normalize_username(username)
    normalized_email = _normalize_email(email)
    clean_display_name = _normalize_display_name(display_name, normalized_username)
    _validate_registration_payload(normalized_username, normalized_email, password)

    if get_app_user_by_username(normalized_username, client=client):
        raise AppUserAlreadyExistsError("Ese nombre de usuario ya esta registrado.")

    if get_app_user_by_email(normalized_email, client=client):
        raise AppUserAlreadyExistsError("Ese correo ya esta registrado.")

    now = datetime.now(UTC).isoformat()
    payload = {
        "username": normalized_username,
        "email": normalized_email,
        "display_name": clean_display_name,
        "role": "user",
        "plan": "free",
        "plan_status": "active",
        "access_expires_at": None,
        "password_hash": hash_password(password),
        "marketing_opt_in": True,
        "email_unsubscribe_token": secrets.token_urlsafe(32),
        "created_at": now,
        "updated_at": now,
    }

    response = _execute(
        client.table(APP_USERS_TABLE)
        .insert(payload)
        .select(APP_USER_COLUMNS)
    )
    data = list(response.data or [])
    if not data:
        raise SupabaseConfigError("Supabase user registration failed: no user was returned.")

    return public_app_user(dict(data[0]))


def authenticate_app_user(identifier: str, password: str) -> dict[str, Any]:
    """Authenticate a Supabase app user and return the public user payload."""
    client = get_supabase_admin_client()
    user = get_app_user_by_identifier(identifier, client=client)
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


def _normalize_username(username: str) -> str:
    return str(username or "").strip().lower()


def _normalize_email(email: str) -> str:
    return str(email or "").strip().lower()


def _normalize_display_name(display_name: str | None, username: str) -> str:
    value = str(display_name or "").strip()
    return value if value else username


def _validate_registration_payload(username: str, email: str, password: str) -> None:
    if not re.fullmatch(r"[a-z0-9._-]{3,32}", username):
        raise AppUserRegistrationError(
            "El usuario debe tener entre 3 y 32 caracteres y solo puede usar letras, numeros, punto, guion o guion bajo."
        )

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise AppUserRegistrationError("Ingresa un correo valido.")

    _validate_password(password)
    

def _validate_password(password: str) -> None:
    if len(password) < 8:
        raise AppUserRegistrationError("La contrasena debe tener al menos 8 caracteres.")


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
