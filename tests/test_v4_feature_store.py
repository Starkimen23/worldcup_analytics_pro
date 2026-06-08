from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
V4_SCRIPT_DIR = PROJECT_ROOT / "scripts" / "v4"
if str(V4_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(V4_SCRIPT_DIR))

from build_v4_feature_store import dynamic_elo_form_probs, ensemble_probs, poisson_dynamic_probs  # noqa: E402


def test_v4_feature_store_marks_current_snapshots_not_leakage_safe() -> None:
    path = PROJECT_ROOT / "data" / "processed" / "v4" / "match_feature_store_asof.csv"
    df = pd.read_csv(path, low_memory=False)

    required = {
        "leakage_safe_core_features_available",
        "leakage_safe_feature",
        "current_snapshot_feature",
        "forecast_only_feature",
        "fifa_feature_status",
        "market_feature_status",
    }
    assert required.issubset(df.columns)

    current_snapshot = df["current_snapshot_feature"].astype(str).str.casefold().eq("true")
    leakage_safe = df["leakage_safe_feature"].astype(str).str.casefold().eq("true")
    assert not (current_snapshot & leakage_safe).any()


def test_v4_candidate_probabilities_sum_to_one() -> None:
    row = {
        "elo_diff_pre": 120,
        "last_10_points_home": 18,
        "last_10_points_away": 12,
        "goal_diff_last_10_home": 8,
        "goal_diff_last_10_away": 2,
    }

    for fn in (dynamic_elo_form_probs, poisson_dynamic_probs, ensemble_probs):
        probs = fn(row)
        assert len(probs) == 3
        assert abs(sum(probs) - 1.0) < 0.00001
        assert all(0.0 <= prob <= 1.0 for prob in probs)
