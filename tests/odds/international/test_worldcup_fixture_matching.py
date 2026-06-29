import pandas as pd

from src.odds.international.fixture_matching import match_odds_to_draft_matches


def test_swapped_neutral_fixture_matching_swaps_home_away_odds() -> None:
    draft = pd.DataFrame(
        [
            {
                "match_id": 10,
                "match_date": "2026-06-12",
                "home_team": "Mexico",
                "away_team": "United States",
                "competition": "FIFA World Cup 2026",
                "neutral": True,
            }
        ]
    )
    odds = pd.DataFrame(
        [
            {
                "source": "local_csv",
                "source_fixture_id": "abc",
                "match_date": "2026-06-12",
                "competition": "FIFA World Cup 2026",
                "home_team_raw": "United States",
                "away_team_raw": "Mexico",
                "bookmaker": "pinnacle",
                "market": "1x2",
                "odds_home": 2.50,
                "odds_draw": 3.10,
                "odds_away": 2.70,
            }
        ]
    )

    matched, audit, ambiguous, unmatched = match_odds_to_draft_matches(
        odds,
        draft,
        aliases={"united states": "united states"},
        date_tolerance_hours=24,
    )

    row = matched.iloc[0]
    assert row["internal_match_id"] == 10
    assert bool(row["swapped_teams"])
    assert row["home_team_raw"] == "Mexico"
    assert row["away_team_raw"] == "United States"
    assert row["odds_home"] == 2.70
    assert row["odds_away"] == 2.50
    assert audit.iloc[0]["join_status"] == "matched"
    assert ambiguous.empty
    assert unmatched.empty
