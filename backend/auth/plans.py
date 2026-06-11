"""Mock plan gating for beta monetization experiments."""

from __future__ import annotations

import os
from collections.abc import Callable
from typing import Any

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials

from backend.auth.dependencies import bearer, is_beta_auth_enabled
from backend.auth.security import decode_access_token
from backend.auth.supabase_users import is_user_access_active, public_user_from_token_payload
from backend.billing.repository import WORLD_CUP_PASS_PLAN, get_user_by_id, has_active_pro_access

PlanName = str

PLAN_ORDER: dict[PlanName, int] = {
    "free": 0,
    "premium": 1,
    "pro": 2,
    WORLD_CUP_PASS_PLAN: 2,
    "pro_world_cup_pass": 2,
    "admin": 3,
}

FEATURE_MIN_PLAN: dict[str, PlanName] = {
    "home": "free",
    "methodology": "free",
    "rankings_limited": "free",
    "predictor_demo": "free",
    "match_center": "premium",
    "simulator_full": "premium",
    "data_explorer": "premium",
    "players_explorer": "premium",
    "teams_explorer": "premium",
    "pdf_reports": "premium",
    "scenarios": "premium",
    "api_access": "pro",
    "batch_simulations": "pro",
    "exports": "pro",
    "custom_reports": "pro",
}


def get_active_plan(request: Request | None = None) -> PlanName:
    """Return the mock active plan for this beta session.

    The beta defaults to premium so existing private-beta users keep access.
    Tests and local demos can override it with X-Mock-Plan or MOCK_PLAN.
    """
    header_plan = request.headers.get("X-Mock-Plan") if request else None
    plan = (header_plan or os.getenv("MOCK_PLAN") or "premium").strip().lower()
    return plan if plan in PLAN_ORDER else "free"


def has_feature_access(plan: PlanName, feature: str) -> bool:
    """Return whether a plan can access a feature key."""
    required = FEATURE_MIN_PLAN.get(feature, "premium")
    return PLAN_ORDER.get(plan, 0) >= PLAN_ORDER[required]


def can_access_feature(plan: PlanName, feature: str) -> bool:
    """Compatibility alias for tests and product copy."""
    return has_feature_access(plan, feature)


def has_user_feature_access(user: dict[str, Any], feature: str) -> bool:
    """Return whether a JWT/Supabase user can access a feature."""
    required = FEATURE_MIN_PLAN.get(feature, "premium")
    if required == "free":
        return True
    role = str(user.get("role") or "").lower()
    plan = str(user.get("plan") or "free").lower()
    if role == "admin" or plan == "admin":
        return True
    if not is_user_access_active(user):
        return False
    if role == "beta":
        return True
    if has_active_pro_access(user):
        return True
    return has_feature_access(plan, feature)


def require_feature(feature: str) -> Callable[[Request, HTTPAuthorizationCredentials | None], None]:
    """FastAPI dependency factory for feature-level access checks."""

    def dependency(
        request: Request,
        credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    ) -> None:
        if not is_beta_auth_enabled():
            plan = get_active_plan(request)
            if has_feature_access(plan, feature):
                return
            required = FEATURE_MIN_PLAN.get(feature, "premium")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "message": f"Feature '{feature}' requires {required} plan.",
                    "feature": feature,
                    "required_plan": required,
                    "active_plan": plan,
                },
            )

        if credentials is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token.")

        try:
            payload = decode_access_token(credentials.credentials)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

        user = public_user_from_token_payload(payload)

        # Important:
        # The JWT may still contain plan="free" right after Stripe upgrades the user.
        # Refresh the user from Supabase before checking paid feature access.
        user_id = str(user.get("user_id") or "").strip()
        if user_id:
            try:
                current_user = get_user_by_id(user_id)
            except Exception:
                current_user = None
            if current_user:
                user = current_user

        if has_user_feature_access(user, feature):
            return

        required = FEATURE_MIN_PLAN.get(feature, "premium")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "message": f"Feature '{feature}' requires {required} plan.",
                "feature": feature,
                "required_plan": required,
                "active_plan": user.get("plan", "free"),
            },
        )

    return dependency
