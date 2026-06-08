import pandas as pd

from src.enrichment_features.team_enrichment_features import build_team_enrichment_features


def test_build_team_enrichment_features_combines_xg_market_and_unmatched() -> None:
    model = pd.DataFrame({"model_team_name": ["France", "Brazil"]})
    xg = pd.DataFrame(
        {
            "team_name": ["France", "German DR"],
            "xg_for_per_match": [1.8, 1.0],
            "xg_against_per_match": [1.0, 1.1],
            "xg_diff_per_match": [0.8, -0.1],
            "matches_with_xg": [7, 3],
            "recent_xg_score": [80.0, 20.0],
            "xg_coverage_score": [100.0, 40.0],
        }
    )
    shots = pd.DataFrame(
        {
            "team_name": ["France", "France"],
            "match_id": [1, 1],
            "event_id": ["a", "b"],
            "shot_outcome": ["Goal", "Saved"],
        }
    )
    market = pd.DataFrame(
        {
            "team_name": ["France"],
            "squad_total_market_value": [1_000_000_000],
            "squad_avg_market_value": [40_000_000],
            "player_count_with_value": [25],
            "market_value_score": [90.0],
            "market_value_coverage_score": [95.0],
        }
    )
    players = pd.DataFrame(
        {
            "player_id": [1, 2, 3],
            "player_name": ["A", "B", "C"],
            "national_team": ["France", "France", "Brazil"],
            "market_value_eur": [100_000_000, 50_000_000, 20_000_000],
            "source": ["test", "test", "test"],
        }
    )

    result = build_team_enrichment_features(
        model,
        xg_features_df=xg,
        shots_xg_df=shots,
        team_market_value_df=market,
        player_market_value_df=players,
    )

    france = result.features[result.features["team"] == "France"].iloc[0]
    brazil = result.features[result.features["team"] == "Brazil"].iloc[0]
    assert bool(france["has_xg"]) is True
    assert france["shots_for_per_match"] == 2
    assert france["goals_for_per_match"] == 1
    assert france["top26_market_value_eur"] == 150_000_000
    assert brazil["top26_market_value_eur"] == 20_000_000
    assert "german dr" in set(result.unmatched["team_normalized"])
