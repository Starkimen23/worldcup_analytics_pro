import pytest

from src.data_ingestion.api_football_client import (
    ApiFootballClient,
    normalize_fixtures_to_matches,
    normalize_injuries_and_suspensions,
)


def test_api_football_dry_run_does_not_require_key() -> None:
    client = ApiFootballClient(api_key=None, dry_run=True, max_requests=2)

    payload = client.fetch_fixtures(date="2026-06-11")

    assert payload["dry_run"] is True
    assert client.request_count == 0
    assert client.planned_requests == ["/fixtures"]


def test_api_football_request_budget_is_enforced() -> None:
    client = ApiFootballClient(api_key="secret", dry_run=True, max_requests=1)

    client.fetch_fixtures()
    with pytest.raises(RuntimeError):
        client.fetch_standings()


def test_normalize_fixtures_to_matches() -> None:
    payload = {
        "response": [
            {
                "fixture": {"id": 1, "date": "2026-06-11", "status": {"short": "FT"}},
                "teams": {"home": {"name": "Mexico"}, "away": {"name": "South Africa"}},
                "goals": {"home": 2, "away": 1},
            }
        ]
    }

    matches = normalize_fixtures_to_matches(payload)

    assert matches.loc[0, "team_a"] == "Mexico"
    assert matches.loc[0, "team_b_goals"] == 1


def test_normalize_injuries_and_suspensions() -> None:
    payload = {
        "response": [
            {
                "fixture": {"id": 1, "date": "2026-06-11T20:00:00+00:00"},
                "league": {"id": 1, "name": "World Cup", "season": 2026},
                "team": {"id": 10, "name": "Mexico"},
                "player": {"id": 99, "name": "Example Player"},
                "type": "Missing Fixture",
                "reason": "Suspended",
            }
        ]
    }

    rows = normalize_injuries_and_suspensions(payload)

    assert rows.loc[0, "player_name"] == "Example Player"
    assert rows.loc[0, "availability_type"] == "Missing Fixture"
    assert rows.loc[0, "reason"] == "Suspended"
