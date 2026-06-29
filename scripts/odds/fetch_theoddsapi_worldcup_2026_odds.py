"""Fetch The Odds API World Cup 2026 1X2 odds into local JSON exports.

The API key is read from an environment variable and is never written to the
manifest or raw output files.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.odds.international.public_sources.common import append_manifest_jsonl  # noqa: E402


DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "raw" / "odds" / "international" / "theoddsapi"
DEFAULT_SPORT_KEY = "soccer_fifa_world_cup"
API_BASE = "https://api.the-odds-api.com/v4"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch The Odds API World Cup 2026 h2h odds.")
    parser.add_argument("--sport-key", default=DEFAULT_SPORT_KEY)
    parser.add_argument("--regions", default="us,uk,eu,au")
    parser.add_argument("--markets", default="h2h")
    parser.add_argument("--odds-format", default="decimal")
    parser.add_argument("--date-format", default="iso")
    parser.add_argument("--api-key-env", default="THE_ODDS_API_KEY")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--dry-run", default="false")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    dry_run = _bool(args.dry_run)
    output_dir = _resolve(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    api_key = os.getenv(args.api_key_env, "").strip()
    if not api_key and not dry_run:
        raise RuntimeError(f"Missing API key env var: {args.api_key_env}")

    payload, manifest = fetch_theoddsapi_odds(
        api_key=api_key,
        sport_key=args.sport_key,
        regions=args.regions,
        markets=args.markets,
        odds_format=args.odds_format,
        date_format=args.date_format,
        dry_run=dry_run,
    )
    manifest_path = output_dir / "theoddsapi_fetch_manifest.jsonl"
    append_manifest_jsonl(manifest_path, [manifest])
    raw_path = output_dir / _raw_filename(args.sport_key, args.markets)
    if not dry_run:
        raw_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"written: {manifest_path}")
    print(f"written: {raw_path} events={len(payload) if isinstance(payload, list) else 0}")
    print(f"requests_remaining: {manifest.get('requests_remaining')}")
    return 0


def fetch_theoddsapi_odds(
    *,
    api_key: str,
    sport_key: str,
    regions: str,
    markets: str,
    odds_format: str,
    date_format: str,
    dry_run: bool,
) -> tuple[Any, dict[str, Any]]:
    """Fetch odds and return payload plus a sanitized manifest row."""

    params = {
        "apiKey": api_key,
        "regions": regions,
        "markets": markets,
        "oddsFormat": odds_format,
        "dateFormat": date_format,
    }
    sanitized_params = {key: value for key, value in params.items() if key != "apiKey"}
    manifest: dict[str, Any] = {
        "fetched_at_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "endpoint": f"/sports/{sport_key}/odds",
        "params": sanitized_params,
        "status_code": None,
        "event_count": 0,
        "requests_remaining": None,
        "requests_used": None,
        "warnings": [],
    }
    if dry_run:
        manifest["warnings"].append("dry_run_no_network_fetch")
        return [], manifest

    url = f"{API_BASE}/sports/{sport_key}/odds"
    response = requests.get(url, params=params, timeout=30)
    manifest["status_code"] = int(response.status_code)
    manifest["requests_remaining"] = response.headers.get("x-requests-remaining")
    manifest["requests_used"] = response.headers.get("x-requests-used")
    try:
        payload = response.json()
    except ValueError:
        payload = {"error": response.text[:500]}
    if response.status_code >= 400:
        manifest["warnings"].append(f"http_status_{response.status_code}")
        detail = payload.get("message") if isinstance(payload, dict) else None
        if detail:
            manifest["warnings"].append(str(detail))
    if isinstance(payload, list):
        manifest["event_count"] = len(payload)
    return payload, manifest


def _raw_filename(sport_key: str, markets: str) -> str:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    safe_markets = markets.replace(",", "_")
    return f"theoddsapi_{sport_key}_{safe_markets}_{timestamp}.json"


def _bool(value: object) -> bool:
    return str(value or "").strip().casefold() in {"1", "true", "yes", "y"}


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


if __name__ == "__main__":
    raise SystemExit(main())
