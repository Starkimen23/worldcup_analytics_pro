"""Billing routes for Stripe Checkout and pass status."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Request

from backend.auth.dependencies import require_beta_user
from backend.billing.repository import is_billing_enabled
from backend.services.stripe_service import (
    StripeBillingConfigError,
    StripeBillingError,
    StripeBillingProcessingError,
    construct_webhook_event,
    create_checkout_session,
    get_user_checkout_status,
    handle_stripe_event,
)

router = APIRouter(prefix="/billing", tags=["billing"])


@router.post("/create-checkout-session")
def create_checkout_session_route(user: dict[str, Any] = Depends(require_beta_user)) -> dict[str, str]:
    """Create a Stripe Checkout Session for the authenticated user."""
    if not is_billing_enabled():
        raise HTTPException(
            status_code=503,
            detail="Billing is disabled. Set BILLING_ENABLED=true to create real Stripe Checkout Sessions.",
        )
    try:
        session = create_checkout_session(user)
    except (StripeBillingConfigError, StripeBillingError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {"url": str(session["url"]), "session_id": str(session["id"])}


@router.post("/webhook")
async def stripe_webhook_route(
    request: Request,
    stripe_signature: str | None = Header(default=None, alias="Stripe-Signature"),
) -> dict[str, Any]:
    """Receive Stripe webhooks. This route intentionally does not require JWT."""
    payload = await request.body()
    try:
        event = construct_webhook_event(payload, stripe_signature)
        result = handle_stripe_event(event)
    except StripeBillingProcessingError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except StripeBillingError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except StripeBillingConfigError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {"received": True, **result}


@router.get("/status")
def billing_status_route(user: dict[str, Any] = Depends(require_beta_user)) -> dict[str, Any]:
    """Return safe billing and entitlement status for the authenticated user."""
    try:
        return get_user_checkout_status(user)
    except (StripeBillingConfigError, StripeBillingError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
