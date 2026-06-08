from __future__ import annotations

import pandas as pd

from src.reporting.report_builders import (
    build_match_prediction_report,
    build_match_simulation_report,
    build_rankings_report,
    build_world_cup_simulation_report,
)


def test_build_match_prediction_report():
    report_df, metadata = build_match_prediction_report(
        {
            "team_a": "Brazil",
            "team_b": "Germany",
            "expected_goals_team_a": 1.8,
            "expected_goals_team_b": 1.6,
            "prob_team_a_win": 0.42,
            "prob_draw": 0.22,
            "prob_team_b_win": 0.36,
            "most_likely_score": "1-1",
            "model_name": "PoissonGoalModel",
            "model_version": "0.1.0",
            "disclaimer": "Test disclaimer",
        }
    )

    assert {"metric", "value"}.issubset(report_df.columns)
    assert metadata["report_type"] == "match_prediction_report"


def test_build_match_simulation_report():
    tables, metadata = build_match_simulation_report(
        {
            "team_a": "Brazil",
            "team_b": "Germany",
            "n_simulations": 100,
            "prob_team_a_win": 0.4,
            "top_scorelines": [{"scoreline": "1-1", "probability": 0.1}],
        }
    )

    assert "summary" in tables
    assert "top_scorelines" in tables
    assert metadata["report_type"] == "match_simulation_report"


def test_build_rankings_report_orders_and_adds_rank():
    report_df, metadata = build_rankings_report(
        [
            {"model_team_name": "Germany", "ranking_score": 80, "matches_played": 100},
            {"model_team_name": "Brazil", "ranking_score": 90, "matches_played": 110},
        ]
    )

    assert report_df.iloc[0]["rank"] == 1
    assert report_df.iloc[0]["model_team_name"] == "Brazil"
    assert metadata["team_count"] == 2


def test_build_rankings_report_accepts_dataframe():
    report_df, _ = build_rankings_report(
        pd.DataFrame(
            [{"model_team_name": "Brazil", "ranking_score": 90, "matches_played": 110}]
        )
    )

    assert report_df.iloc[0]["model_team_name"] == "Brazil"


def test_build_world_cup_simulation_report():
    tables, metadata = build_world_cup_simulation_report(
        {
            "n_tournaments": 10,
            "most_common_champion": "Brazil",
            "champion_probabilities": {"Brazil": 0.3, "Germany": 0.2},
            "final_appearance_probabilities": {"Brazil": 0.5},
            "disclaimer": "Sample only",
        }
    )

    assert "champion_probabilities" in tables
    assert tables["champion_probabilities"].iloc[0]["team"] == "Brazil"
    assert metadata["report_type"] == "world_cup_2026_sample_simulation_report"
