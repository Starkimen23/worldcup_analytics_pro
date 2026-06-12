"""API-Football client foundation for live World Cup data updates.

The client supports dry-run and strict request budgets so local beta testing
does not accidentally consume paid API quota.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import requests

from src.config import DEFAULT_ENCODING

DEFAULT_API_FOOTBALL_BASE_URL = "https://v3.football.api-sports.io"
MATCH_COLUMNS = [
    "fixture_id",
    "match_date",
    "status",
    "team_a",
    "team_b",
    "team_a_goals",
    "team_b_goals",
    "league_id",
    "league_name",
    "season",
    "source",
    "source_updated_at",
]
STANDINGS_COLUMNS = [
    "rank",
    "team_name",
    "points",
    "goals_difference",
    "group_name",
    "form",
    "league_id",
    "league_name",
    "season",
    "source",
    "source_updated_at",
]


@dataclass
class ApiFootballClient:
    """Small, budget-aware API-Football adapter."""

    api_key: str | None = None
    base_url: str | None = None
    max_requests: int = 20
    dry_run: bool = False
    request_count: int = 0
    planned_requests: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.api_key = self.api_key or os.getenv("API_FOOTBALL_KEY")
        self.base_url = (self.base_url or os.getenv("API_FOOTBALL_BASE_URL") or DEFAULT_API_FOOTBALL_BASE_URL).rstrip("/")

    def ensure_budget(self, endpoint: str) -> None:
        """Record a planned request and enforce max request budget."""
        if len(self.planned_requests) >= self.max_requests:
            raise RuntimeError(f"API-Football request budget exceeded ({self.max_requests}).")
        self.planned_requests.append(endpoint)

    def request(self, endpoint: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        """Execute one API-Football request or return dry-run metadata."""
        self.ensure_budget(endpoint)
        if self.dry_run:
            return {
                "dry_run": True,
                "endpoint": endpoint,
                "params": params or {},
                "message": "No external request executed.",
            }
        if not self.api_key:
            raise RuntimeError("API_FOOTBALL_KEY is not configured.")
        self.request_count += 1
        response = requests.get(
            f"{self.base_url}{endpoint}",
            params=params or {},
            headers={"x-apisports-key": self.api_key},
            timeout=20,
        )
        response.raise_for_status()
        return response.json()

    def fetch_fixtures(self, **params: Any) -> dict[str, Any]:
        return self.request("/fixtures", params)

    def fetch_events(self, fixture_id: int | str) -> dict[str, Any]:
        return self.request("/fixtures/events", {"fixture": fixture_id})

    def fetch_standings(self, **params: Any) -> dict[str, Any]:
        return self.request("/standings", params)

    def fetch_injuries(self, **params: Any) -> dict[str, Any]:
        return self.request("/injuries", params)

    def fetch_sidelined(self, **params: Any) -> dict[str, Any]:
        return self.request("/sidelined", params)


def save_api_football_raw(payload: dict[str, Any], output_path: Path) -> Path:
    """Save raw API-Football JSON without exposing secrets."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding=DEFAULT_ENCODING)
    return output_path


def normalize_fixtures_to_matches(payload: dict[str, Any]) -> pd.DataFrame:
    """Normalize API-Football fixtures into a live matches table."""
    rows = []
    for item in payload.get("response", []) if isinstance(payload, dict) else []:
        fixture = item.get("fixture", {}) or {}
        league = item.get("league", {}) or {}
        teams = item.get("teams", {}) or {}
        goals = item.get("goals", {}) or {}
        rows.append(
            {
                "fixture_id": fixture.get("id"),
                "match_date": fixture.get("date"),
                "status": (fixture.get("status") or {}).get("short"),
                "team_a": (teams.get("home") or {}).get("name"),
                "team_b": (teams.get("away") or {}).get("name"),
                "team_a_goals": goals.get("home"),
                "team_b_goals": goals.get("away"),
                "league_id": league.get("id"),
                "league_name": league.get("name"),
                "season": league.get("season"),
                "source": "api_football",
                "source_updated_at": datetime.now(timezone.utc).isoformat(),
            }
        )
    return pd.DataFrame(rows, columns=MATCH_COLUMNS)


def normalize_events_to_goals(payload: dict[str, Any]) -> pd.DataFrame:
    """Normalize API-Football fixture events into a live goals/events table."""
    rows = []
    for item in payload.get("response", []) if isinstance(payload, dict) else []:
        rows.append(
            {
                "fixture_id": item.get("fixture"),
                "team_name": (item.get("team") or {}).get("name"),
                "player_name": (item.get("player") or {}).get("name"),
                "event_type": item.get("type"),
                "event_detail": item.get("detail"),
                "minute": (item.get("time") or {}).get("elapsed"),
                "source": "api_football",
                "source_updated_at": datetime.now(timezone.utc).isoformat(),
            }
        )
    return pd.DataFrame(rows)


def normalize_standings(payload: dict[str, Any]) -> pd.DataFrame:
    """Normalize API-Football standings into a live group standings table."""
    rows = []
    for league in payload.get("response", []) if isinstance(payload, dict) else []:
        league_payload = league.get("league") or {}
        standings_blocks = league_payload.get("standings") or []
        for block in standings_blocks:
            for row in block:
                team = row.get("team") or {}
                rows.append(
                    {
                        "rank": row.get("rank"),
                        "team_name": team.get("name"),
                        "points": row.get("points"),
                        "goals_difference": row.get("goalsDiff"),
                        "group_name": row.get("group"),
                        "form": row.get("form"),
                        "league_id": league_payload.get("id"),
                        "league_name": league_payload.get("name"),
                        "season": league_payload.get("season"),
                        "source": "api_football",
                        "source_updated_at": datetime.now(timezone.utc).isoformat(),
                    }
                )
    return pd.DataFrame(rows, columns=STANDINGS_COLUMNS)


def normalize_injuries_and_suspensions(payload: dict[str, Any]) -> pd.DataFrame:
    """Normalize API-Football injuries endpoint into player availability rows."""
    rows = []
    for item in payload.get("response", []) if isinstance(payload, dict) else []:
        fixture = item.get("fixture") or {}
        league = item.get("league") or {}
        team = item.get("team") or {}
        player = item.get("player") or {}
        rows.append(
            {
                "fixture_id": fixture.get("id"),
                "fixture_date": fixture.get("date"),
                "league_id": league.get("id"),
                "league_name": league.get("name"),
                "season": league.get("season"),
                "team_id": team.get("id"),
                "team_name": team.get("name"),
                "player_id": player.get("id"),
                "player_name": player.get("name"),
                "availability_type": item.get("type"),
                "reason": item.get("reason"),
                "source": "api_football",
                "source_updated_at": datetime.now(timezone.utc).isoformat(),
            }
        )
    return pd.DataFrame(rows)
