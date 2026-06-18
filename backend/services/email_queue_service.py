"""Supabase-backed email queue with safe retries and unsubscribe checks."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any, Callable

from backend.db.supabase_client import get_supabase_admin_client
from backend.services.email_service import send_email
from backend.services.email_templates import RenderedEmail, render_email

EMAIL_QUEUE_TABLE = "email_queue"
EMAIL_LOGS_TABLE = "email_send_logs"
APP_USERS_TABLE = "app_users"
MAX_EMAIL_ATTEMPTS = 5

logger = logging.getLogger(__name__)
EmailSender = Callable[..., dict[str, Any]]


class EmailQueueError(RuntimeError):
    """Raised when the persistent email queue cannot be read or updated."""


def enqueue_email(
    user_id: str | None,
    email: str,
    campaign_key: str,
    template_key: str,
    payload: dict[str, Any] | None = None,
    *,
    client: Any | None = None,
) -> dict[str, Any]:
    """Insert an email once per normalized email and campaign key."""
    normalized_email = str(email or "").strip().lower()
    if "@" not in normalized_email:
        raise EmailQueueError("A valid email is required to enqueue a campaign.")
    client = client or get_supabase_admin_client()
    existing = _find_queue_item(client, normalized_email, campaign_key)
    if existing:
        return {"created": False, "queue_item": existing}
    row = {
        "user_id": user_id or None,
        "email": normalized_email,
        "campaign_key": campaign_key,
        "template_key": template_key,
        "payload": payload or {},
        "status": "pending",
        "attempts": 0,
    }
    try:
        response = client.table(EMAIL_QUEUE_TABLE).insert(row).execute()
    except Exception as exc:
        existing = _find_queue_item(client, normalized_email, campaign_key)
        if existing:
            return {"created": False, "queue_item": existing}
        raise EmailQueueError("Could not enqueue email campaign.") from exc
    data = list(response.data or [])
    return {"created": True, "queue_item": dict(data[0]) if data else row}


def process_pending_emails(
    limit: int = 20,
    *,
    dry_run: bool = False,
    campaign: str | None = None,
    client: Any | None = None,
    sender: EmailSender = send_email,
) -> dict[str, Any]:
    """Preview or process pending emails, claiming live rows atomically."""
    safe_limit = max(1, min(int(limit or 20), 500))
    client = client or get_supabase_admin_client()
    rows = _pending_rows(client, safe_limit, campaign) if dry_run else _claim_rows(client, safe_limit, campaign)
    summary: dict[str, Any] = {
        "dry_run": dry_run,
        "found": len(rows),
        "sent": 0,
        "skipped": 0,
        "failed": 0,
        "pending": 0,
        "items": [],
    }
    for row in rows:
        item_result = _process_queue_item(row, dry_run=dry_run, client=client, sender=sender)
        summary["items"].append(item_result)
        status = item_result["status"]
        if status in summary:
            summary[status] += 1
    return summary


def send_test_email(
    to_email: str,
    template_key: str,
    *,
    sender: EmailSender = send_email,
) -> dict[str, Any]:
    """Send a rendered template to an explicit test recipient without queue mutation."""
    payload = {
        "display_name": "Harold",
        "username": "harold",
        "unsubscribe_token": "test-preview-token",
    }
    rendered = render_email(template_key, payload, to_email)
    return sender(
        to_email=to_email,
        subject=rendered.subject,
        text_body=rendered.text_body,
        html_body=rendered.html_body,
    )


def mark_unsubscribed(token: str, *, client: Any | None = None) -> bool:
    """Disable future product email for the user matching an opaque token."""
    token = str(token or "").strip()
    if not token:
        return False
    client = client or get_supabase_admin_client()
    response = (
        client.table(APP_USERS_TABLE)
        .select("id")
        .eq("email_unsubscribe_token", token)
        .limit(1)
        .execute()
    )
    rows = list(response.data or [])
    if not rows:
        return False
    (
        client.table(APP_USERS_TABLE)
        .update({
            "marketing_opt_in": False,
            "unsubscribed_at": datetime.now(UTC).isoformat(),
            "updated_at": datetime.now(UTC).isoformat(),
        })
        .eq("id", rows[0]["id"])
        .execute()
    )
    return True


def _process_queue_item(
    row: dict[str, Any],
    *,
    dry_run: bool,
    client: Any,
    sender: EmailSender,
) -> dict[str, Any]:
    queue_id = str(row.get("id") or "")
    user = _get_user_preferences(client, row.get("user_id"))
    skip_reason = _skip_reason(user)
    if skip_reason:
        if not dry_run:
            _update_queue(
                client,
                queue_id,
                {"status": "skipped", "last_error": skip_reason, "processing_started_at": None},
            )
            _insert_log_safely(client, row, "skipped", skip_reason)
        return {"id": queue_id, "email": row.get("email"), "status": "skipped", "reason": skip_reason}

    payload = dict(row.get("payload") or {})
    if user:
        payload.setdefault("display_name", user.get("display_name"))
        payload.setdefault("username", user.get("username"))
        payload.setdefault("unsubscribe_token", user.get("email_unsubscribe_token"))
    try:
        rendered: RenderedEmail = render_email(
            str(row.get("template_key") or ""),
            payload,
            str(row.get("email") or ""),
        )
        if dry_run:
            return {
                "id": queue_id,
                "email": row.get("email"),
                "campaign_key": row.get("campaign_key"),
                "subject": rendered.subject,
                "status": "pending",
            }
        sender(
            to_email=str(row.get("email") or ""),
            subject=rendered.subject,
            text_body=rendered.text_body,
            html_body=rendered.html_body,
        )
        _update_queue(
            client,
            queue_id,
            {
                "status": "sent",
                "sent_at": datetime.now(UTC).isoformat(),
                "last_error": None,
                "processing_started_at": None,
            },
        )
        _insert_log_safely(client, row, "sent", None)
        return {"id": queue_id, "email": row.get("email"), "status": "sent"}
    except Exception as exc:
        attempts = int(row.get("attempts") or 0)
        next_status = "error" if attempts >= MAX_EMAIL_ATTEMPTS else "pending"
        safe_error = _safe_error(exc)
        _update_queue(
            client,
            queue_id,
            {"status": next_status, "last_error": safe_error, "processing_started_at": None},
        )
        _insert_log_safely(client, row, next_status, safe_error)
        logger.warning("email_queue_delivery_failed queue_id=%s status=%s", queue_id, next_status)
        return {"id": queue_id, "email": row.get("email"), "status": "failed", "retry_status": next_status}


def _pending_rows(client: Any, limit: int, campaign: str | None) -> list[dict[str, Any]]:
    query = (
        client.table(EMAIL_QUEUE_TABLE)
        .select("*")
        .eq("status", "pending")
        .lt("attempts", MAX_EMAIL_ATTEMPTS)
        .order("created_at")
        .limit(limit)
    )
    if campaign:
        query = query.eq("campaign_key", campaign)
    response = query.execute()
    return [dict(row) for row in list(response.data or [])]


def _claim_rows(client: Any, limit: int, campaign: str | None) -> list[dict[str, Any]]:
    response = client.rpc(
        "claim_email_queue",
        {"batch_size": limit, "campaign_filter": campaign},
    ).execute()
    return [dict(row) for row in list(response.data or [])]


def _find_queue_item(client: Any, email: str, campaign_key: str) -> dict[str, Any] | None:
    response = (
        client.table(EMAIL_QUEUE_TABLE)
        .select("*")
        .eq("email", email)
        .eq("campaign_key", campaign_key)
        .limit(1)
        .execute()
    )
    data = list(response.data or [])
    return dict(data[0]) if data else None


def _get_user_preferences(client: Any, user_id: Any) -> dict[str, Any] | None:
    if not user_id:
        return None
    response = (
        client.table(APP_USERS_TABLE)
        .select("id,username,display_name,role,marketing_opt_in,unsubscribed_at,email_unsubscribe_token")
        .eq("id", str(user_id))
        .limit(1)
        .execute()
    )
    data = list(response.data or [])
    return dict(data[0]) if data else None


def _skip_reason(user: dict[str, Any] | None) -> str | None:
    if not user:
        return None
    if str(user.get("role") or "").lower() == "admin":
        return "admin_excluded"
    if user.get("marketing_opt_in") is False:
        return "marketing_opt_out"
    if user.get("unsubscribed_at"):
        return "unsubscribed"
    return None


def _update_queue(client: Any, queue_id: str, updates: dict[str, Any]) -> None:
    client.table(EMAIL_QUEUE_TABLE).update(updates).eq("id", queue_id).execute()


def _insert_log(client: Any, row: dict[str, Any], status: str, error: str | None) -> None:
    client.table(EMAIL_LOGS_TABLE).insert({
        "email_queue_id": row.get("id") or None,
        "user_id": row.get("user_id") or None,
        "email": row.get("email"),
        "campaign_key": row.get("campaign_key"),
        "status": status,
        "error": error,
        "provider": "zoho",
    }).execute()


def _insert_log_safely(
    client: Any,
    row: dict[str, Any],
    status: str,
    error: str | None,
) -> None:
    """Keep an audit-log outage from changing an already decided queue state."""
    try:
        _insert_log(client, row, status, error)
    except Exception:
        logger.exception(
            "email_send_log_write_failed queue_id=%s status=%s",
            row.get("id"),
            status,
        )


def _safe_error(exc: Exception) -> str:
    text = str(exc).strip() or exc.__class__.__name__
    return text[:1000]
