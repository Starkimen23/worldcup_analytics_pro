"""Preview, test, or send Draft Analytica queued emails."""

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

from backend.services.email_queue_service import process_pending_emails, send_test_email
from backend.services.email_templates import (
    REGISTERED_WELCOME_CAMPAIGN,
    WORLD_CUP_PASS_THANK_YOU_CAMPAIGN,
)

CAMPAIGNS = (REGISTERED_WELCOME_CAMPAIGN, WORLD_CUP_PASS_THANK_YOU_CAMPAIGN)


def _merge(total: dict[str, Any], batch: dict[str, Any]) -> None:
    for key in ("found", "sent", "skipped", "failed", "pending"):
        total[key] = int(total.get(key, 0)) + int(batch.get(key, 0))
    total.setdefault("items", []).extend(batch.get("items", []))


def run_queue(
    *,
    send: bool,
    limit: int | None,
    campaign: str | None,
) -> dict[str, Any]:
    """Run one preview batch or live batches until the requested limit is reached."""
    if not send:
        return process_pending_emails(
            limit=limit or 500,
            dry_run=True,
            campaign=campaign,
        )

    total: dict[str, Any] = {
        "dry_run": False,
        "found": 0,
        "sent": 0,
        "skipped": 0,
        "failed": 0,
        "pending": 0,
        "items": [],
    }
    remaining = limit
    while remaining is None or remaining > 0:
        batch_limit = min(remaining, 100) if remaining is not None else 100
        batch = process_pending_emails(
            limit=batch_limit,
            dry_run=False,
            campaign=campaign,
        )
        _merge(total, batch)
        found = int(batch.get("found", 0))
        if found == 0:
            break
        if remaining is not None:
            remaining -= found
    return total


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Preview pending rows (default).")
    mode.add_argument("--send", action="store_true", help="Send queued emails.")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--campaign", choices=CAMPAIGNS, default=None)
    parser.add_argument("--test-to", default=None, help="Send one rendered template outside the queue.")
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be at least 1")
    if args.test_to:
        if not args.campaign:
            parser.error("--test-to requires --campaign")
        result = send_test_email(args.test_to, args.campaign)
    else:
        result = run_queue(
            send=bool(args.send),
            limit=args.limit,
            campaign=args.campaign,
        )
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
