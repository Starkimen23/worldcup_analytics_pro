import pandas as pd

from src.odds.matching import join_odds_to_feature_store
from src.odds.team_mapping import canonicalize_team


def test_manual_alias_canonicalization() -> None:
    aliases = {"man united": "manchester united"}

    assert canonicalize_team("Man United", aliases) == "manchester united"


def test_join_audit_keeps_unmatched_rows() -> None:
    odds = pd.DataFrame(
        [
            {
                "match_date": "2022-01-01",
                "home_team_norm": "unknown fc",
                "away_team_norm": "away",
                "bookmaker": "test",
                "odds_type": "snapshot",
                "source_file": "sample.csv",
            }
        ]
    )
    feature_store = pd.DataFrame(
        [
            {
                "match_id": 10,
                "match_date": "2022-01-01",
                "home_team": "Known",
                "away_team": "Away",
            }
        ]
    )

    joined, audit, ambiguous, unmatched = join_odds_to_feature_store(
        odds,
        feature_store,
        date_tolerance_days=1,
    )

    assert len(joined) == 1
    assert joined.iloc[0]["join_status"] == "unmatched"
    assert len(audit) == 1
    assert ambiguous.empty
    assert len(unmatched) == 1
