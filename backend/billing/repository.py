"""Supabase repository for World Cup Pass access."""

from __future__ import annotations

import os
from datetime import UTC, datetime, time
from typing import Any

from backend.auth.supabase_users import APP_USER_COLUMNS, APP_USERS_TABLE
from backend.db.supabase_client import get_supabase_admin_client

WORLD_CUP_PASS_PLAN = "pro"
WORLD_CUP_PASS_PRODUCT = "world_cup_pass"
BILLING_EVENTS_TABLE = "billing_events"
STRIPE_EVENT_LOGS_TABLE = "stripe_event_logs"
DEFAULT_PASS_END_DATE = "2026-07-20"
ACTIVE_PLAN_STATUSES = {"active", "trialing"}
PRO_ACCESS_PLANS = {"premium", "pro", "pro_world_cup_pass"}
PLAN_RANK = {
    "free": 0,
    "premium": 1,
    "pro": 2,
    "pro_world_cup_pass": 2,
    "admin": 3,
}


def get_world_cup_pass_end_date() -> str:
    """Return the configured pass date in YYYY-MM-DD form."""
    value = os.getenv("TOURNAMENT_PASS_END_DATE", DEFAULT_PASS_END_DATE).strip()
    return value[:10] if value else DEFAULT_PASS_END_DATE


def get_world_cup_pass_expires_at() -> str:
    """Return pass expiry as a timestamptz-compatible ISO value."""
    date_text = get_world_cup_pass_end_date()
    if "T" in date_text:
        return date_text
    return f"{date_text}T23:59:59+00:00"


def get_user_by_id(user_id: str, client: Any | None = None) -> dict[str, Any] | None:
    """Fetch one app user by UUID."""
    if not user_id:
        return None
    client = client or get_supabase_admin_client()
    response = (
        client.table(APP_USERS_TABLE)
        .select(APP_USER_COLUMNS)
        .eq("id", user_id)
        .limit(1)
        .execute()
    )
    data = list(response.data or [])
    return dict(data[0]) if data else None


def get_user_by_email(email: str, client: Any | None = None) -> dict[str, Any] | None:
    """Fetch one app user by email."""
    email = (email or "").strip().lower()
    if not email:
        return None
    client = client or get_supabase_admin_client()
    response = (
        client.table(APP_USERS_TABLE)
        .select(APP_USER_COLUMNS)
        .eq("email", email)
        .limit(1)
        .execute()
    )
    data = list(response.data or [])
    return dict(data[0]) if data else None


def get_user_by_stripe_customer_id(
    stripe_customer_id: str,
    client: Any | None = None,
) -> dict[str, Any] | None:
    """Fetch one app user by Stripe Customer ID."""
    return _get_user_by_field("stripe_customer_id", stripe_customer_id, client=client)


def get_user_by_stripe_session_id(
    stripe_session_id: str,
    client: Any | None = None,
) -> dict[str, Any] | None:
    """Fetch one app user by Stripe Checkout Session ID."""
    return _get_user_by_field("stripe_session_id", stripe_session_id, client=client)


def get_user_billing_status(user_id: str, client: Any | None = None) -> dict[str, Any]:
    """Return billing status for one app user."""
    user = get_user_by_id(user_id, client=client)
    if not user:
        return {
            "user_id": user_id,
            "plan": "free",
            "plan_status": "inactive",
            "has_pro_access": False,
            "access_expires_at": None,
            "billing_enabled": is_billing_enabled(),
        }
    return billing_status_from_user(user)


def billing_status_from_user(user: dict[str, Any]) -> dict[str, Any]:
    """Build a safe billing status payload from an app user."""
    return {
        "user_id": str(user.get("id") or user.get("user_id") or ""),
        "username": user.get("username"),
        "display_name": user.get("display_name"),
        "role": user.get("role") or "beta",
        "plan": user.get("plan") or "free",
        "plan_status": user.get("plan_status") or "inactive",
        "has_pro_access": has_active_pro_access(user),
        "access_expires_at": user.get("access_expires_at"),
        "billing_enabled": is_billing_enabled(),
    }


def has_active_pro_access(user: dict[str, Any] | None) -> bool:
    """Return whether a user has active premium/pro access."""
    if not user:
        return False
    role = str(user.get("role") or "").lower()
    plan = str(user.get("plan") or "").lower()
    if role == "admin" or plan == "admin":
        return True
    status = str(user.get("plan_status") or "").lower()
    if status not in ACTIVE_PLAN_STATUSES:
        return False
    expires_at = _parse_datetime(user.get("access_expires_at"))
    if expires_at and expires_at < datetime.now(UTC):
        return False
    if role == "beta":
        return True
    return plan in PRO_ACCESS_PLANS


def grant_world_cup_pass_access(
    user_id: str,
    stripe_data: dict[str, Any] | None = None,
    *,
    dry_run: bool = False,
    client: Any | None = None,
) -> dict[str, Any]:
    """Grant World Cup Pass access idempotently through public.app_users."""
    stripe_data = stripe_data or {}
    client = client or get_supabase_admin_client()
    user = get_user_by_id(user_id, client=client)
    if not user:
        raise ValueError("User not found.")

    duplicate_session = (
        bool(stripe_data.get("stripe_session_id"))
        and str(user.get("stripe_session_id") or "") == str(stripe_data.get("stripe_session_id"))
    )
    updates = {} if duplicate_session else build_world_cup_pass_updates(user, stripe_data)
    result = {
        "user_id": user_id,
        "dry_run": dry_run,
        "duplicate_session": duplicate_session,
        "updates": updates,
        "before": billing_status_from_user(user),
    }
    if not dry_run and updates:
        (
            client.table(APP_USERS_TABLE)
            .update(updates)
            .eq("id", user_id)
            .execute()
        )
        updated = dict(user)
        updated.update(updates)
        result["after"] = billing_status_from_user(updated)
    elif dry_run:
        updated = dict(user)
        updated.update(updates)
        result["after"] = billing_status_from_user(updated)
    else:
        result["after"] = result["before"]
    return result


def record_billing_event(
    event_id: str | None,
    event_type: str,
    status: str,
    payload: dict[str, Any] | None = None,
    *,
    client: Any | None = None,
) -> bool:
    """Record a Stripe billing event if a compatible billing_events table exists."""
    if not event_id:
        return False
    row = {
        "stripe_event_id": event_id,
        "event_type": event_type,
        "status": status,
        "payload": payload or {},
        "created_at": datetime.now(UTC).isoformat(),
    }
    try:
        client = client or get_supabase_admin_client()
        client.table(BILLING_EVENTS_TABLE).upsert(row, on_conflict="stripe_event_id").execute()
    except Exception:
        return False
    return True


def claim_stripe_event(
    event_id: str,
    event_type: str,
    *,
    client: Any | None = None,
) -> bool:
    """Atomically claim a Stripe event for processing.

    The database function permits retrying failed or stale processing claims while
    returning ``False`` for an event that is already processed or actively owned.
    """
    if not event_id:
        raise ValueError("Stripe event ID is required.")
    client = client or get_supabase_admin_client()
    response = client.rpc(
        "claim_stripe_event",
        {"event_id_input": event_id, "event_type_input": event_type},
    ).execute()
    data = response.data
    if isinstance(data, list):
        return bool(data[0]) if data else False
    return bool(data)


def get_stripe_event_status(
    event_id: str,
    *,
    client: Any | None = None,
) -> str | None:
    """Return the current durable processing status for a Stripe event."""
    if not event_id:
        return None
    client = client or get_supabase_admin_client()
    response = (
        client.table(STRIPE_EVENT_LOGS_TABLE)
        .select("status")
        .eq("stripe_event_id", event_id)
        .limit(1)
        .execute()
    )
    rows = list(response.data or [])
    return str(rows[0].get("status") or "") if rows else None


def finish_stripe_event(
    event_id: str,
    status: str,
    *,
    error: str | None = None,
    client: Any | None = None,
) -> None:
    """Finish a previously claimed Stripe event without storing sensitive data."""
    if status not in {"processed", "error"}:
        raise ValueError("Stripe event status must be processed or error.")
    client = client or get_supabase_admin_client()
    (
        client.table(STRIPE_EVENT_LOGS_TABLE)
        .update({
            "status": status,
            "error": (error or None),
            "processed_at": datetime.now(UTC).isoformat(),
        })
        .eq("stripe_event_id", event_id)
        .execute()
    )


def build_world_cup_pass_updates(user: dict[str, Any], stripe_data: dict[str, Any]) -> dict[str, Any]:
    """Return the app_users fields that should change for a pass grant."""
    now = datetime.now(UTC).isoformat()
    current_plan = str(user.get("plan") or "free").lower()
    current_rank = PLAN_RANK.get(current_plan, 0)
    pass_rank = PLAN_RANK[WORLD_CUP_PASS_PLAN]
    updates: dict[str, Any] = {
        "plan_status": "active",
        "access_expires_at": get_world_cup_pass_expires_at(),
        "updated_at": now,
    }
    if current_rank <= pass_rank and current_plan != "admin":
        updates["plan"] = WORLD_CUP_PASS_PLAN
    if stripe_data.get("stripe_customer_id"):
        updates["stripe_customer_id"] = stripe_data["stripe_customer_id"]
    if stripe_data.get("stripe_session_id"):
        updates["stripe_session_id"] = stripe_data["stripe_session_id"]
    return updates


def _get_user_by_field(
    field: str,
    value: str,
    *,
    client: Any | None = None,
) -> dict[str, Any] | None:
    value = str(value or "").strip()
    if not value:
        return None
    client = client or get_supabase_admin_client()
    response = (
        client.table(APP_USERS_TABLE)
        .select(APP_USER_COLUMNS)
        .eq(field, value)
        .limit(1)
        .execute()
    )
    rows = list(response.data or [])
    return dict(rows[0]) if rows else None


def is_billing_enabled() -> bool:
    """Return whether real Stripe billing is enabled."""
    return os.getenv("BILLING_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}


def _parse_datetime(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    text = str(value).strip()
    if not text:
        return None
    try:
        if len(text) == 10:
            parsed_date = datetime.fromisoformat(text).date()
            return datetime.combine(parsed_date, time.max, tzinfo=UTC)
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
