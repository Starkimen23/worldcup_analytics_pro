"""Backfill Draft Analytica email campaigns and buyer benefits safely."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Iterable

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv  # noqa: E402

from backend.db.supabase_client import get_supabase_admin_client
from backend.services.benefits_service import (
    NEXT_PLATFORMS_BENEFIT,
    is_future_platform_benefit_enabled,
    reserve_world_cup_pass_benefit,
)
from backend.services.email_queue_service import enqueue_email
from backend.services.email_templates import (
    REGISTERED_WELCOME_CAMPAIGN,
    WORLD_CUP_PASS_THANK_YOU_CAMPAIGN,
)

CAMPAIGNS = (REGISTERED_WELCOME_CAMPAIGN, WORLD_CUP_PASS_THANK_YOU_CAMPAIGN)
PAID_PLANS = {"pro_world_cup_pass", "premium", "pro"}
USER_COLUMNS = (
    "id,email,username,display_name,role,plan,plan_status,stripe_session_id,"
    "marketing_opt_in,unsubscribed_at"
)


def is_purchaser(user: dict[str, Any]) -> bool:
    """Return whether historical app data indicates paid access."""
    plan = str(user.get("plan") or "").strip().lower()
    return plan in PAID_PLANS or bool(str(user.get("stripe_session_id") or "").strip())


def is_eligible(user: dict[str, Any], campaign: str) -> bool:
    """Apply common consent/admin rules and campaign-specific purchase rules."""
    email = str(user.get("email") or "").strip().lower()
    if not email or "@" not in email:
        return False
    if str(user.get("role") or "").strip().lower() == "admin":
        return False
    if user.get("marketing_opt_in") is False or user.get("unsubscribed_at"):
        return False
    purchased = is_purchaser(user)
    if campaign == REGISTERED_WELCOME_CAMPAIGN:
        return not purchased
    if campaign == WORLD_CUP_PASS_THANK_YOU_CAMPAIGN:
        return purchased
    raise ValueError(f"Unsupported campaign: {campaign}")


def run_backfill(
    campaign: str,
    *,
    enqueue: bool,
    limit: int | None = None,
    client: Any | None = None,
) -> dict[str, Any]:
    """Preview or enqueue one historical campaign."""
    if campaign not in CAMPAIGNS:
        raise ValueError(f"Unsupported campaign: {campaign}")
    client = client or get_supabase_admin_client()
    users = _fetch_users(client, limit)
    already_emailed = _existing_campaign_emails(client, campaign)
    future_benefit_enabled = (
        campaign == WORLD_CUP_PASS_THANK_YOU_CAMPAIGN
        and is_future_platform_benefit_enabled()
    )
    existing_benefits = (
        _existing_benefit_user_ids(client) if future_benefit_enabled else set()
    )
    summary: dict[str, Any] = {
        "campaign": campaign,
        "dry_run": not enqueue,
        "total_found": len(users),
        "eligible": 0,
        "already_existing": 0,
        "enqueued": 0,
        "would_enqueue": 0,
        "benefits_created": 0,
        "benefits_would_create": 0,
        "future_benefit_enabled": future_benefit_enabled,
        "future_benefit_note": (
            "not applicable to this campaign"
            if campaign != WORLD_CUP_PASS_THANK_YOU_CAMPAIGN
            else (
                "future benefit enabled"
                if future_benefit_enabled
                else "future benefit disabled; no benefits created"
            )
        ),
        "skipped": 0,
        "errors": 0,
    }

    for user in users:
        if not is_eligible(user, campaign):
            summary["skipped"] += 1
            continue
        summary["eligible"] += 1
        user_id = str(user.get("id") or "")
        email = str(user.get("email") or "").strip().lower()
        try:
            if (
                future_benefit_enabled
                and user_id not in existing_benefits
            ):
                if enqueue:
                    result = reserve_world_cup_pass_benefit(
                        user_id,
                        metadata={"backfill_campaign": campaign},
                        client=client,
                    )
                    if result.get("created"):
                        summary["benefits_created"] += 1
                    existing_benefits.add(user_id)
                else:
                    summary["benefits_would_create"] += 1

            if email in already_emailed:
                summary["already_existing"] += 1
                continue

            if enqueue:
                result = enqueue_email(
                    user_id or None,
                    email,
                    campaign,
                    campaign,
                    {
                        "display_name": user.get("display_name"),
                        "username": user.get("username"),
                        "plan": user.get("plan"),
                    },
                    client=client,
                )
                if result.get("created"):
                    summary["enqueued"] += 1
                else:
                    summary["already_existing"] += 1
                already_emailed.add(email)
            else:
                summary["would_enqueue"] += 1
        except Exception:
            summary["errors"] += 1

    return summary


def _fetch_users(client: Any, limit: int | None) -> list[dict[str, Any]]:
    page_size = min(max(int(limit or 1000), 1), 1000)
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        query = client.table("app_users").select(USER_COLUMNS).order("created_at")
        response = query.range(offset, offset + page_size - 1).execute()
        page = [dict(row) for row in list(response.data or [])]
        rows.extend(page)
        if len(page) < page_size or (limit is not None and len(rows) >= limit):
            break
        offset += page_size
    return rows[:limit] if limit is not None else rows


def _existing_campaign_emails(client: Any, campaign: str) -> set[str]:
    emails: set[str] = set()
    for table in ("email_queue", "email_send_logs"):
        response = (
            client.table(table)
            .select("email")
            .eq("campaign_key", campaign)
            .execute()
        )
        emails.update(
            str(row.get("email") or "").strip().lower()
            for row in list(response.data or [])
            if row.get("email")
        )
    return emails


def _existing_benefit_user_ids(client: Any) -> set[str]:
    response = (
        client.table("user_benefits")
        .select("user_id")
        .eq("benefit_key", NEXT_PLATFORMS_BENEFIT)
        .execute()
    )
    return {
        str(row.get("user_id") or "")
        for row in list(response.data or [])
        if row.get("user_id")
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign", choices=CAMPAIGNS, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Preview only (default).")
    mode.add_argument(
        "--enqueue",
        action="store_true",
        help="Create queue rows; benefits require ENABLE_FUTURE_PLATFORM_BENEFIT=true.",
    )
    parser.add_argument("--limit", type=int, default=None)
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    args = _build_parser().parse_args(argv)
    summary = run_backfill(
        args.campaign,
        enqueue=bool(args.enqueue),
        limit=args.limit,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 1 if summary["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
