"""Idempotent future-benefit reservations for Draft Analytica users."""

from __future__ import annotations

import os
from datetime import UTC, datetime
from typing import Any

from backend.db.supabase_client import get_supabase_admin_client

USER_BENEFITS_TABLE = "user_benefits"
NEXT_PLATFORMS_BENEFIT = "first_month_free_next_platforms"
WORLD_CUP_PASS_SOURCE = "world_cup_pass_2026"
FUTURE_PLATFORM_BENEFIT_FLAG = "ENABLE_FUTURE_PLATFORM_BENEFIT"
TRUE_VALUES = {"1", "true", "yes", "on"}


def is_future_platform_benefit_enabled() -> bool:
    """Return whether future-platform benefit creation is explicitly enabled."""
    return os.getenv(FUTURE_PLATFORM_BENEFIT_FLAG, "false").strip().lower() in TRUE_VALUES


def reserve_world_cup_pass_benefit(
    user_id: str,
    *,
    metadata: dict[str, Any] | None = None,
    client: Any | None = None,
) -> dict[str, Any]:
    """Reserve the one-month future-platform benefit without duplicating it."""
    if not is_future_platform_benefit_enabled():
        return {"created": False, "disabled": True, "benefit": None}
    client = client or get_supabase_admin_client()
    existing = _find_benefit(client, user_id, NEXT_PLATFORMS_BENEFIT)
    if existing:
        return {"created": False, "benefit": existing}
    row = {
        "user_id": user_id,
        "benefit_key": NEXT_PLATFORMS_BENEFIT,
        "source": WORLD_CUP_PASS_SOURCE,
        "status": "reserved",
        "starts_when": "launch_ligamx_premier_laliga",
        "duration_months": 1,
        "metadata": {**(metadata or {}), "reserved_at": datetime.now(UTC).isoformat()},
    }
    try:
        response = client.table(USER_BENEFITS_TABLE).insert(row).execute()
    except Exception:
        existing = _find_benefit(client, user_id, NEXT_PLATFORMS_BENEFIT)
        if existing:
            return {"created": False, "benefit": existing}
        raise
    data = list(response.data or [])
    return {"created": True, "benefit": dict(data[0]) if data else row}


def _find_benefit(client: Any, user_id: str, benefit_key: str) -> dict[str, Any] | None:
    response = (
        client.table(USER_BENEFITS_TABLE)
        .select("*")
        .eq("user_id", user_id)
        .eq("benefit_key", benefit_key)
        .limit(1)
        .execute()
    )
    data = list(response.data or [])
    return dict(data[0]) if data else None
