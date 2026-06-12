"""Check API-Football configuration without spending quota by default."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any

from dotenv import dotenv_values

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.data_ingestion.api_football_client import ApiFootballClient  # noqa: E402


def _script_env(include_env_files: bool = False) -> dict[str, Any]:
    """Read API config without mutating the caller process environment."""
    file_env: dict[str, Any] = {}
    if include_env_files:
        file_env = {
            **dotenv_values(PROJECT_ROOT / ".env"),
            **dotenv_values(PROJECT_ROOT / "backend" / ".env"),
        }
    return {**file_env, **os.environ}


def check_api_football_config(ping: bool = False, include_env_files: bool = False) -> dict:
    """Return API-Football config status. Ping is opt-in."""
    env = _script_env(include_env_files=include_env_files)
    api_key = env.get("API_FOOTBALL_KEY")
    base_url = env.get("API_FOOTBALL_BASE_URL") or "https://v3.football.api-sports.io"
    status = {
        "api_key_configured": bool(api_key),
        "base_url": base_url,
        "ping_executed": False,
        "ping_status": "not_requested",
        "message": "API_FOOTBALL_KEY configured." if api_key else "API_FOOTBALL_KEY is missing.",
    }
    if ping:
        client = ApiFootballClient(api_key=api_key, base_url=base_url, max_requests=1, dry_run=False)
        try:
            client.fetch_fixtures(date="2026-06-11")
            status["ping_executed"] = True
            status["ping_status"] = "ok"
        except Exception as error:
            status["ping_executed"] = True
            status["ping_status"] = f"failed: {error}"
    return status


def main() -> None:
    parser = argparse.ArgumentParser(description="Check API-Football config.")
    parser.add_argument("--ping", action="store_true", help="Make one lightweight request. This may spend quota.")
    args = parser.parse_args()
    status = check_api_football_config(ping=args.ping, include_env_files=True)
    print("API-Football config")
    for key, value in status.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
