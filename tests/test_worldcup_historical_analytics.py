import pandas as pd

from src.worldcup_historical_analytics import (
    build_discipline_analytics,
    build_goal_analytics,
    build_team_historical_profile,
    build_tournament_overview,
)


def _matches() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "tournament_id": ["T1", "T1"],
            "tournament_name": ["1930 Test Cup", "1930 Test Cup"],
            "match_id": ["M1", "M2"],
            "match_date": ["1930-07-01", "1930-07-02"],
            "home_team_name": ["France", "Brazil"],
            "away_team_name": ["Brazil", "France"],
            "home_team_score": [2, 1],
            "away_team_score": [1, 1],
            "group_stage": [True, False],
            "knockout_stage": [False, True],
        }
    )


def test_build_tournament_overview_generates_summary() -> None:
    tournaments = pd.DataFrame(
        {
            "tournament_id": ["T1"],
            "tournament_name": ["1930 Test Cup"],
            "year": [1930],
            "host_country": ["Uruguay"],
            "count_teams": [2],
        }
    )

    overview = build_tournament_overview(_matches(), tournaments)

    assert overview.iloc[0]["matches_count"] == 2
    assert overview.iloc[0]["goals_total"] == 5
    assert overview.iloc[0]["goals_per_match"] == 2.5


def test_build_team_historical_profile_generates_team_rows() -> None:
    profile = build_team_historical_profile(_matches())

    assert set(profile["team_name"]) == {"France", "Brazil"}
    france = profile[profile["team_name"] == "France"].iloc[0]
    assert france["matches_played"] == 2
    assert france["goals_for"] == 3


def test_build_goal_analytics_returns_expected_outputs() -> None:
    goals = pd.DataFrame(
        {
            "goal_id": ["G1", "G2"],
            "tournament_name": ["1930 Test Cup", "1930 Test Cup"],
            "team_name": ["France", "Brazil"],
            "player_id": ["P1", "P2"],
            "given_name": ["A", "B"],
            "family_name": ["One", "Two"],
            "minute_regulation": [12, 76],
            "own_goal": [False, False],
            "penalty": [False, True],
        }
    )

    result = build_goal_analytics(goals)

    assert "top_scorers" in result
    assert len(result["goals_by_team"]) == 2
    assert not result["minute_distribution"].empty


def test_build_discipline_analytics_tolerates_missing_columns() -> None:
    bookings = pd.DataFrame(
        {
            "match_id": ["M1"],
            "match_name": ["France v Brazil"],
            "tournament_name": ["1930 Test Cup"],
            "team_name": ["France"],
            "yellow_card": [True],
        }
    )

    result = build_discipline_analytics(bookings)

    assert result["cards_by_team"].iloc[0]["total_cards"] == 1
    assert "red_cards" in result
