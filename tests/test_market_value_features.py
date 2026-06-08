import pandas as pd

from src.enrichment_features.market_value_features import build_market_value_features, save_market_value_features


def test_build_market_value_features_from_players() -> None:
    players = pd.DataFrame(
        {
            "team_name": ["France", "France", "Brazil"],
            "player_name": ["A", "B", "C"],
            "market_value_eur": [100_000_000, 80_000_000, 90_000_000],
        }
    )

    features = build_market_value_features(players, None)

    assert {"team_name", "market_value_score", "market_value_coverage_score"}.issubset(features.columns)
    assert features.iloc[0]["team_name"] == "France"
    assert features.loc[features["team_name"] == "France", "player_count_with_value"].iloc[0] == 2


def test_build_market_value_features_handles_empty_input() -> None:
    features = build_market_value_features(pd.DataFrame(), pd.DataFrame())

    assert features.empty
    assert "market_value_score" in features.columns


def test_save_market_value_features_writes_file(tmp_path) -> None:
    features = build_market_value_features(
        pd.DataFrame({"team_name": ["France"], "market_value_eur": [100_000_000]}),
        None,
    )
    output = save_market_value_features(features, tmp_path / "market_features.csv")

    assert output.exists()
