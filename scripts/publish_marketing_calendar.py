"""Dry-run friendly webhook publisher for the WC2026 marketing calendar."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

import requests

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CALENDAR_PATH = PROJECT_ROOT / "data" / "marketing" / "wc2026_campaign_calendar.json"

WEBHOOK_ENV_BY_PLATFORM = {
    "x": "MARKETING_WEBHOOK_X",
    "linkedin": "MARKETING_WEBHOOK_LINKEDIN",
    "instagram": "MARKETING_WEBHOOK_INSTAGRAM",
    "tiktok": "MARKETING_WEBHOOK_TIKTOK",
    "youtube": "MARKETING_WEBHOOK_YOUTUBE",
    "reddit": "MARKETING_WEBHOOK_REDDIT",
    "substack": "MARKETING_WEBHOOK_SUBSTACK",
    "medium": "MARKETING_WEBHOOK_MEDIUM",
    "default": "MARKETING_WEBHOOK_DEFAULT",
}


def main() -> int:
    parser = argparse.ArgumentParser(description="Publish marketing calendar entries to configured webhooks.")
    parser.add_argument("--calendar", type=Path, default=DEFAULT_CALENDAR_PATH)
    parser.add_argument("--platform", help="Optional platform substring filter.")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    entries = load_calendar(args.calendar)
    if args.platform:
        entries = [entry for entry in entries if args.platform.lower() in str(entry.get("platform", "")).lower()]

    for entry in entries:
        webhook = resolve_webhook(str(entry.get("platform", "")))
        safe_payload = {
            "platform": entry.get("platform"),
            "scheduled_for": entry.get("scheduled_for"),
            "copy": entry.get("copy"),
            "hashtags": entry.get("hashtags", []),
            "asset_notes": entry.get("asset_notes"),
        }
        if args.dry_run or not webhook:
            print(json.dumps({"dry_run": True, "webhook_configured": bool(webhook), **safe_payload}, ensure_ascii=True))
            continue
        response = requests.post(webhook, json=safe_payload, timeout=15)
        response.raise_for_status()
        print(json.dumps({"posted": True, "platform": entry.get("platform"), "status_code": response.status_code}))
    return 0


def load_calendar(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("Marketing calendar must be a JSON list.")
    return [entry for entry in data if isinstance(entry, dict)]


def resolve_webhook(platform: str) -> str | None:
    normalized = platform.lower()
    for token, env_name in WEBHOOK_ENV_BY_PLATFORM.items():
        if token != "default" and token in normalized:
            value = os.getenv(env_name)
            if value:
                return value
    return os.getenv(WEBHOOK_ENV_BY_PLATFORM["default"])


if __name__ == "__main__":
    raise SystemExit(main())
