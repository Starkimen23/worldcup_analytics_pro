from pathlib import Path

import pandas as pd

from src.team_adjustments import (
    apply_manual_team_adjustments,
    compute_adjusted_match_context,
    load_team_form_data,
)


def test_apply_manual_team_adjustments_normalizes_probabilities() -> None:
    adjusted = apply_manual_team_adjustments(
        {
            "prob_team_a_win": 0.4,
            "prob_draw": 0.25,
            "prob_team_b_win": 0.35,
        },
        home_team_adjustment=10,
        away_team_adjustment=-5,
    )

    total = (
        adjusted["prob_team_a_win"]
        + adjusted["prob_draw"]
        + adjusted["prob_team_b_win"]
    )
    assert abs(total - 1) < 0.001
    assert adjusted["prob_team_a_win"] > 0.4


def test_compute_adjusted_match_context_reads_optional_form() -> None:
    form = pd.DataFrame(
        {
            "team_name": ["France", "Brazil"],
            "form_index": [90, 75],
            "squad_strength": [95, 88],
            "injury_risk": [10, 25],
            "manager_stability": [85, 80],
            "notes": ["Strong", "Watch injuries"],
        }
    )
    ratings = pd.DataFrame(
        {
            "model_team_name": ["France", "Brazil"],
            "model_score_v2": [96, 88],
        }
    )

    context = compute_adjusted_match_context("France", "Brazil", ratings, form)

    assert context["home_form_index"] == 90
    assert context["away_injury_risk"] == 25
    assert context["home_model_score_v2"] == 96


def test_load_team_form_data_missing_file_returns_empty_table(tmp_path: Path) -> None:
    df = load_team_form_data(tmp_path / "missing.csv")

    assert df.empty
    assert "team_name" in df.columns
