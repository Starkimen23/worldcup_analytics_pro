import pandas as pd

from src.enrichment_features.xg_features import build_xg_features, save_xg_features


def test_build_xg_features_computes_recent_score() -> None:
    xg = pd.DataFrame(
        {
            "team_name": ["France", "France", "Brazil"],
            "match_date": ["2026-01-01", "2026-02-01", "2026-01-15"],
            "xg_for": [2.1, 1.9, 1.2],
            "xg_against": [0.8, 1.0, 1.4],
        }
    )

    features = build_xg_features(xg)

    assert {"team_name", "recent_xg_score", "xg_coverage_score"}.issubset(features.columns)
    assert features.iloc[0]["team_name"] == "France"
    assert features.loc[features["team_name"] == "France", "matches_with_xg"].iloc[0] == 2


def test_build_xg_features_handles_empty_input() -> None:
    features = build_xg_features(pd.DataFrame())

    assert features.empty
    assert "recent_xg_score" in features.columns


def test_save_xg_features_writes_file(tmp_path) -> None:
    features = build_xg_features(
        pd.DataFrame({"team_name": ["France"], "xg_for": [2.0], "xg_against": [1.0]})
    )
    output = save_xg_features(features, tmp_path / "xg_features.csv")

    assert output.exists()
