"""Stripe Checkout service for the World Cup Pass."""

from __future__ import annotations

import os
import logging
from typing import Any

try:  # pragma: no cover - import availability covered by config checks.
    import stripe
except Exception:  # pragma: no cover
    stripe = None  # type: ignore[assignment]

from backend.billing.repository import (
    WORLD_CUP_PASS_PLAN,
    WORLD_CUP_PASS_PRODUCT,
    billing_status_from_user,
    get_user_by_id,
    get_world_cup_pass_end_date,
    grant_world_cup_pass_access,
    record_billing_event,
)

PRODUCTION_APP_BASE_URL = "https://wc2026.draftanalytica.com"
PRICE_ENV_CANDIDATES = (
    "STRIPE_PRICE_WORLD_CUP_PASS",
    "STRIPE_PRICE_PRO",
    "STRIPE_PRICE_WORLD_CUP_PASS_ID",
    "STRIPE_PRICE_ID",
)

logger = logging.getLogger(__name__)


class StripeBillingConfigError(RuntimeError):
    """Raised when Stripe billing is not configured."""


class StripeBillingError(RuntimeError):
    """Raised when a Stripe event or operation fails safely."""


class StripeBillingProcessingError(RuntimeError):
    """Raised when a verified Stripe event cannot be applied safely."""


def create_checkout_session(user: dict[str, Any]) -> dict[str, Any]:
    """Create a real Stripe Checkout Session for the authenticated user."""
    stripe_module = _stripe()
    stripe_module.api_key = _required_env("STRIPE_SECRET_KEY")
    price_id = get_world_cup_pass_price_id()
    app_base_url = get_app_base_url()
    user_id = str(user.get("user_id") or user.get("id") or "")
    if not user_id:
        raise StripeBillingError("Authenticated user is missing user_id.")

    app_user = get_user_by_id(user_id)
    if not app_user:
        raise StripeBillingError("Authenticated user was not found in app_users.")

    metadata = {
        "user_id": user_id,
        "email": str(app_user.get("email") or user.get("email") or ""),
        "product": WORLD_CUP_PASS_PRODUCT,
        "plan": WORLD_CUP_PASS_PLAN,
        "expires_at": get_world_cup_pass_end_date(),
    }
    checkout_params: dict[str, Any] = {
        "mode": "payment",
        "line_items": [{"price": price_id, "quantity": 1}],
        "success_url": f"{app_base_url}/billing/success?session_id={{CHECKOUT_SESSION_ID}}",
        "cancel_url": f"{app_base_url}/pricing",
        "metadata": metadata,
        "client_reference_id": user_id,
        "allow_promotion_codes": False,
    }
    stripe_customer_id = app_user.get("stripe_customer_id")
    email = app_user.get("email") or user.get("email")
    if stripe_customer_id:
        checkout_params["customer"] = stripe_customer_id
    elif email:
        checkout_params["customer_email"] = email

    session = stripe_module.checkout.Session.create(**checkout_params)
    return {
        "id": _get_attr(session, "id"),
        "url": _get_attr(session, "url"),
        "raw": session,
    }


def construct_webhook_event(payload: bytes, sig_header: str | None) -> Any:
    """Construct and verify a Stripe webhook event."""
    stripe_module = _stripe()
    secret = _required_env("STRIPE_WEBHOOK_SECRET")
    if not sig_header:
        raise StripeBillingError("Missing Stripe-Signature header.")
    try:
        return stripe_module.Webhook.construct_event(payload, sig_header, secret)
    except Exception as exc:
        raise StripeBillingError("Invalid Stripe webhook signature.") from exc


def handle_stripe_event(event: Any) -> dict[str, Any]:
    """Dispatch known Stripe webhook event types."""
    event_type = _get_attr(event, "type")
    if event_type == "checkout.session.completed":
        return handle_checkout_session_completed(event)
    if event_type == "payment_intent.payment_failed":
        return handle_payment_failed(event)
    if event_type == "payment_intent.succeeded":
        return {"status": "ignored", "event_type": event_type}
    return {"status": "ignored", "event_type": event_type}


def handle_checkout_session_completed(event: Any) -> dict[str, Any]:
    """Grant pass access after a paid checkout.session.completed event."""
    session = _event_object(event)
    event_id = _get_attr(event, "id")
    session_id = _get_attr(session, "id")
    payment_status = str(_get_attr(session, "payment_status") or "").lower()
    metadata = _stripe_object_to_dict(_get_attr(session, "metadata"))
    email = str(metadata.get("email") or _get_attr(session, "customer_email") or "")
    user_id = str(metadata.get("user_id") or _get_attr(session, "client_reference_id") or "")
    logger.info(
        "stripe.checkout.session.completed received: event_id=%s session_id=%s "
        "payment_status=%s metadata_keys=%s user_id=%s email_present=%s",
        event_id,
        session_id,
        payment_status or "unknown",
        sorted(metadata.keys()),
        user_id or "<missing>",
        bool(email),
    )
    if payment_status and payment_status != "paid":
        return {"status": "ignored_unpaid", "payment_status": payment_status}

    if not user_id:
        logger.warning(
            "stripe.checkout.session.completed missing user_id: event_id=%s session_id=%s metadata_keys=%s",
            event_id,
            session_id,
            sorted(metadata.keys()),
        )
        raise StripeBillingError("checkout.session.completed is missing metadata.user_id.")

    try:
        grant = grant_world_cup_pass_access(
            user_id,
            {
                "stripe_event_id": event_id,
                "stripe_session_id": session_id,
                "stripe_customer_id": _get_attr(session, "customer"),
                "stripe_payment_intent_id": _get_attr(session, "payment_intent"),
                "amount_total": _get_attr(session, "amount_total"),
                "currency": _get_attr(session, "currency"),
            },
        )
    except Exception as exc:
        logger.exception(
            "stripe.checkout.session.completed Supabase update failed: event_id=%s session_id=%s user_id=%s",
            event_id,
            session_id,
            user_id,
        )
        raise StripeBillingProcessingError("Could not grant World Cup Pass access.") from exc
    after = grant.get("after") if isinstance(grant, dict) else None
    logger.info(
        "stripe.checkout.session.completed Supabase update result: event_id=%s session_id=%s "
        "user_id=%s duplicate_session=%s has_pro_access=%s",
        event_id,
        session_id,
        user_id,
        grant.get("duplicate_session") if isinstance(grant, dict) else None,
        after.get("has_pro_access") if isinstance(after, dict) else None,
    )
    record_billing_event(
        event_id,
        str(_get_attr(event, "type") or "checkout.session.completed"),
        "access_granted",
        {"session_id": session_id, "user_id": user_id},
    )
    return {"status": "access_granted", "event_type": _get_attr(event, "type"), "grant": grant}


def handle_payment_failed(event: Any) -> dict[str, Any]:
    """Handle failed payments without granting access."""
    record_billing_event(
        _get_attr(event, "id"),
        str(_get_attr(event, "type") or "payment_intent.payment_failed"),
        "payment_failed",
        {},
    )
    return {"status": "payment_failed_recorded", "event_type": _get_attr(event, "type")}


def get_user_checkout_status(user: dict[str, Any]) -> dict[str, Any]:
    """Return billing status for an authenticated user."""
    user_id = str(user.get("user_id") or user.get("id") or "")
    if not user_id:
        status = billing_status_from_user(user)
    else:
        app_user = get_user_by_id(user_id)
        status = billing_status_from_user(app_user or user)
    return status


def get_world_cup_pass_price_id() -> str:
    """Return the configured Stripe Price ID using the existing env name."""
    for name in PRICE_ENV_CANDIDATES:
        value = os.getenv(name, "").strip()
        if value:
            return value
    raise StripeBillingConfigError(
        "Stripe World Cup Pass price is not configured. Expected one of: "
        + ", ".join(PRICE_ENV_CANDIDATES)
        + "."
    )


def get_configured_price_env_name() -> str | None:
    """Return which accepted price env var is currently configured."""
    for name in PRICE_ENV_CANDIDATES:
        if os.getenv(name, "").strip():
            return name
    return None


def get_app_base_url() -> str:
    """Return the frontend app base URL used in Checkout redirects."""
    return (
        os.getenv("APP_BASE_URL")
        or os.getenv("NEXT_PUBLIC_APP_BASE_URL")
        or PRODUCTION_APP_BASE_URL
    ).rstrip("/")


def _stripe() -> Any:
    if stripe is None:
        raise StripeBillingConfigError("Stripe SDK is not installed. Install `stripe`.")
    return stripe


def _required_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise StripeBillingConfigError(f"{name} is required for Stripe billing.")
    return value


def _event_object(event: Any) -> Any:
    data = _get_attr(event, "data") or {}
    return _get_attr(data, "object") or {}


def _get_attr(value: Any, key: str) -> Any:
    if isinstance(value, dict):
        return value.get(key)
    return getattr(value, key, None)


def _stripe_object_to_dict(value: Any) -> dict[str, Any]:
    """Convert Stripe dict-like objects to a plain dict without iterating them."""
    if isinstance(value, dict):
        return value
    for method_name in ("to_dict_recursive", "to_dict"):
        method = getattr(value, method_name, None)
        if callable(method):
            try:
                result = method()
            except Exception:
                return {}
            return result if isinstance(result, dict) else {}
    return {}
