from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from scripts.v4.build_dynamic_elo_asof import (
    build_dynamic_elo,
    validate_no_temporal_leakage,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
V4_DIR = PROJECT_ROOT / "data" / "processed" / "v4"


def test_dynamic_elo_pre_state_is_validated_before_each_update() -> None:
    matches = pd.DataFrame(
        [
            {
                "match_date": "2020-01-01",
                "home_team": "A",
                "away_team": "B",
                "home_score": 1,
                "away_score": 0,
                "tournament": "Friendly",
                "neutral": True,
                "match_importance": "friendly",
            },
            {
                "match_date": "2020-01-02",
                "home_team": "A",
                "away_team": "C",
                "home_score": 0,
                "away_score": 0,
                "tournament": "Qualifier",
                "neutral": True,
                "match_importance": "qualifier",
            },
            {
                "match_date": "2020-01-03",
                "home_team": "B",
                "away_team": "A",
                "home_score": 2,
                "away_score": 1,
                "tournament": "Copa America",
                "neutral": True,
                "match_importance": "major_tournament",
            },
        ]
    )

    history = build_dynamic_elo(matches)
    validate_no_temporal_leakage(history)

    tampered = history.copy()
    tampered.loc[1, "elo_pre_home"] = 9999.0
    with pytest.raises(ValueError, match="pre-state"):
        validate_no_temporal_leakage(tampered)


def test_repository_dynamic_elo_has_no_temporal_leakage() -> None:
    path = V4_DIR / "team_dynamic_elo_asof.csv"
    assert path.exists(), "Run scripts/update_dynamic_elo.py before temporal leakage tests."

    elo = pd.read_csv(path, low_memory=False)
    validate_no_temporal_leakage(elo)


def test_match_feature_store_uses_pre_match_elo() -> None:
    elo_path = V4_DIR / "team_dynamic_elo_asof.csv"
    feature_path = V4_DIR / "match_feature_store_asof.csv"
    assert elo_path.exists(), "Missing team_dynamic_elo_asof.csv"
    assert feature_path.exists(), "Missing match_feature_store_asof.csv"

    elo = pd.read_csv(elo_path, low_memory=False)
    features = pd.read_csv(feature_path, low_memory=False)

    assert len(features) == len(elo)
    assert features["match_id"].tolist() == list(range(1, len(features) + 1))
    identity_columns = ["match_date", "home_team", "away_team", "home_score", "away_score"]
    pd.testing.assert_frame_equal(
        features[identity_columns].astype(str).reset_index(drop=True),
        elo[identity_columns].astype(str).reset_index(drop=True),
    )
    pd.testing.assert_series_equal(
        pd.to_numeric(features["elo_pre_home"], errors="coerce").round(4),
        pd.to_numeric(elo["elo_pre_home"], errors="coerce").round(4),
        check_names=False,
    )
    pd.testing.assert_series_equal(
        pd.to_numeric(features["elo_pre_away"], errors="coerce").round(4),
        pd.to_numeric(elo["elo_pre_away"], errors="coerce").round(4),
        check_names=False,
    )
