import pandas as pd

from src.odds.international.competition_mapping import (
    exclude_club_rows,
    filter_by_competition_scope,
)


def test_domestic_league_rows_excluded_in_international_scope() -> None:
    frame = pd.DataFrame(
        [
            {
                "competition": "Premier League",
                "home_team_raw": "Manchester City",
                "away_team_raw": "Chelsea",
            },
            {
                "competition": "FIFA World Cup 2026",
                "home_team_raw": "Mexico",
                "away_team_raw": "Canada",
            },
        ]
    )

    scoped, warnings = filter_by_competition_scope(frame, scope="international")

    assert len(scoped) == 1
    assert scoped.iloc[0]["home_team_raw"] == "Mexico"
    assert any(item["warning"] == "domestic_rows_excluded" for item in warnings)


def test_obvious_club_rows_excluded_without_domestic_competition_label() -> None:
    frame = pd.DataFrame(
        [
            {"home_team_raw": "Arsenal", "away_team_raw": "Liverpool"},
            {"home_team_raw": "Brazil", "away_team_raw": "Argentina"},
        ]
    )

    filtered, warnings = exclude_club_rows(frame, scope="international")

    assert len(filtered) == 1
    assert filtered.iloc[0]["home_team_raw"] == "Brazil"
    assert warnings[0]["warning"] == "club_team_rows_excluded"
