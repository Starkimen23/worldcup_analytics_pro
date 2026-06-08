"""Build simple tabular report structures from API/service outputs."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pandas as pd


def build_match_prediction_report(prediction: dict) -> tuple[pd.DataFrame, dict]:
    team_a = prediction.get("team_a", "Team A")
    team_b = prediction.get("team_b", "Team B")
    rows = [
        ("matchup", f"{team_a} vs {team_b}"),
        ("expected_goals_team_a", prediction.get("expected_goals_team_a")),
        ("expected_goals_team_b", prediction.get("expected_goals_team_b")),
        ("total_expected_goals", prediction.get("total_expected_goals")),
        ("prob_team_a_win", prediction.get("prob_team_a_win")),
        ("prob_draw", prediction.get("prob_draw")),
        ("prob_team_b_win", prediction.get("prob_team_b_win")),
        ("most_likely_score", prediction.get("most_likely_score")),
        ("model_name", prediction.get("model_name")),
        ("model_version", prediction.get("model_version")),
        ("disclaimer", prediction.get("disclaimer")),
    ]
    metadata = _metadata("match_prediction_report", {"team_a": team_a, "team_b": team_b})
    return pd.DataFrame(rows, columns=["metric", "value"]), metadata


def build_match_simulation_report(simulation_summary: dict) -> tuple[dict[str, pd.DataFrame], dict]:
    top_scorelines = simulation_summary.get("top_scorelines", [])
    summary_items = {
        key: value
        for key, value in simulation_summary.items()
        if key != "top_scorelines" and not isinstance(value, (dict, list))
    }
    tables = {
        "summary": pd.DataFrame(
            [{"metric": key, "value": value} for key, value in summary_items.items()]
        ),
        "top_scorelines": pd.DataFrame(top_scorelines),
    }
    metadata = _metadata(
        "match_simulation_report",
        {
            "team_a": simulation_summary.get("team_a"),
            "team_b": simulation_summary.get("team_b"),
            "n_simulations": simulation_summary.get("n_simulations"),
        },
    )
    return tables, metadata


def build_rankings_report(rankings: list[dict] | pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    df = pd.DataFrame(rankings).copy()
    if "ranking_score" in df.columns:
        df["ranking_score"] = pd.to_numeric(df["ranking_score"], errors="coerce")
        df = df.sort_values("ranking_score", ascending=False, na_position="last")
    df = df.reset_index(drop=True)
    df.insert(0, "rank", range(1, len(df) + 1))

    preferred_columns = [
        "rank",
        "model_team_name",
        "matches_played",
        "sample_size_label",
        "rating_tier",
        "model_score_v2",
        "model_tier_v2",
        "model_score_v2_status",
        "ranking_score",
        "adjusted_power_rating",
        "reliability_score",
        "fifa_current_strength_score",
        "historical_strength_score",
        "fifa_rank",
        "fifa_points",
        "fifa_team_name",
        "fifa_match_status",
    ]
    columns = [column for column in preferred_columns if column in df.columns]
    metadata = _metadata("rankings_report", {"team_count": len(df)})
    return df[columns], metadata


def build_world_cup_simulation_report(summary: dict) -> tuple[dict[str, pd.DataFrame], dict]:
    probability_keys = [
        "champion_probabilities",
        "final_appearance_probabilities",
        "semifinal_appearance_probabilities",
        "quarterfinal_appearance_probabilities",
        "round_of_16_probabilities",
        "round_of_32_probabilities",
    ]
    tables = {
        key: _probabilities_to_frame(summary.get(key, {}), key)
        for key in probability_keys
        if summary.get(key)
    }
    metadata = _metadata(
        "world_cup_2026_sample_simulation_report",
        {
            "n_tournaments": summary.get("n_tournaments"),
            "most_common_champion": summary.get("most_common_champion"),
            "disclaimer": summary.get("disclaimer"),
        },
    )
    return tables, metadata


def _probabilities_to_frame(probabilities: dict[str, float], column_name: str) -> pd.DataFrame:
    df = pd.DataFrame(
        [{"team": team, column_name: probability} for team, probability in probabilities.items()]
    )
    return df.sort_values(column_name, ascending=False).reset_index(drop=True)


def _metadata(report_type: str, extra: dict[str, Any] | None = None) -> dict:
    metadata = {
        "report_type": report_type,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "disclaimer": "Probabilistic analytics, not betting advice. Predictions are model estimates, not guarantees.",
    }
    if extra:
        metadata.update(extra)
    return metadata
