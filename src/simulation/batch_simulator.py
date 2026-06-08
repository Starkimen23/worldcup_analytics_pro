"""Batch simulation utilities for scenario fixture files."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from src.config import DEFAULT_ENCODING
from src.paths import REPORTS_DIR
from src.simulation.match_simulator import MonteCarloMatchSimulator

REQUIRED_FIXTURE_COLUMNS = ["match_id", "team_a", "team_b"]
OPTIONAL_FIXTURE_COLUMNS = [
    "tournament_name",
    "stage_name",
    "group_name",
    "neutral_site",
]
FIXTURE_METADATA_COLUMNS = REQUIRED_FIXTURE_COLUMNS + OPTIONAL_FIXTURE_COLUMNS


def load_fixtures(fixtures_path: Path) -> pd.DataFrame:
    """Load fixtures from a CSV file."""
    if not fixtures_path.exists():
        raise FileNotFoundError(f"Fixtures file not found: {fixtures_path}")

    return pd.read_csv(fixtures_path, encoding=DEFAULT_ENCODING)


def validate_fixtures(fixtures_df: pd.DataFrame) -> dict:
    """Validate required fixture columns and basic team completeness."""
    missing_columns = [
        column for column in REQUIRED_FIXTURE_COLUMNS if column not in fixtures_df.columns
    ]
    warnings: list[str] = []

    for team_column in ("team_a", "team_b"):
        if team_column in fixtures_df.columns and fixtures_df[team_column].isna().any():
            warnings.append(f"Column {team_column} contains missing values.")

    return {
        "is_valid": len(missing_columns) == 0,
        "missing_columns": missing_columns,
        "row_count": int(len(fixtures_df)),
        "warnings": warnings,
    }


def _fixture_value(fixture_row: pd.Series, column: str) -> Any:
    if column not in fixture_row.index:
        return None

    value = fixture_row[column]
    if pd.isna(value):
        return None

    return value


def simulate_fixture_row(
    fixture_row: pd.Series,
    simulator: MonteCarloMatchSimulator,
) -> dict:
    """Simulate one fixture row and return a flat result record."""
    base_record = {
        column: _fixture_value(fixture_row, column)
        for column in FIXTURE_METADATA_COLUMNS
    }
    team_a = base_record["team_a"]
    team_b = base_record["team_b"]

    try:
        result = simulator.run(str(team_a), str(team_b))
        summary = result["summary"]
        return {
            **base_record,
            "status": "success",
            "error_message": None,
            "expected_goals_team_a_model": summary["expected_goals_team_a_model"],
            "expected_goals_team_b_model": summary["expected_goals_team_b_model"],
            "avg_goals_team_a_simulated": summary["avg_goals_team_a_simulated"],
            "avg_goals_team_b_simulated": summary["avg_goals_team_b_simulated"],
            "avg_total_goals_simulated": summary["avg_total_goals_simulated"],
            "prob_team_a_win": summary["prob_team_a_win"],
            "prob_draw": summary["prob_draw"],
            "prob_team_b_win": summary["prob_team_b_win"],
            "prob_over_2_5": summary["prob_over_2_5"],
            "prob_under_2_5": summary["prob_under_2_5"],
            "prob_both_teams_score": summary["prob_both_teams_score"],
            "most_common_scoreline": summary["most_common_scoreline"],
            "top_scorelines": json.dumps(
                summary["top_scorelines"],
                ensure_ascii=False,
            ),
            "model_name": summary["model_name"],
            "model_version": summary["model_version"],
            "simulation_note": summary["simulation_note"],
            "disclaimer": summary["disclaimer"],
        }
    except Exception as error:  # noqa: BLE001 - batch rows should fail independently.
        return {
            **base_record,
            "status": "failed",
            "error_message": str(error),
            "expected_goals_team_a_model": None,
            "expected_goals_team_b_model": None,
            "avg_goals_team_a_simulated": None,
            "avg_goals_team_b_simulated": None,
            "avg_total_goals_simulated": None,
            "prob_team_a_win": None,
            "prob_draw": None,
            "prob_team_b_win": None,
            "prob_over_2_5": None,
            "prob_under_2_5": None,
            "prob_both_teams_score": None,
            "most_common_scoreline": None,
            "top_scorelines": None,
            "model_name": None,
            "model_version": None,
            "simulation_note": None,
            "disclaimer": None,
        }


def simulate_batch_fixtures(
    fixtures_df: pd.DataFrame,
    simulator: MonteCarloMatchSimulator,
) -> pd.DataFrame:
    """Simulate every fixture row, preserving row-level failures."""
    records = [
        simulate_fixture_row(fixture_row, simulator)
        for _, fixture_row in fixtures_df.iterrows()
    ]
    return pd.DataFrame(records)


def summarize_batch_simulations(results_df: pd.DataFrame) -> dict:
    """Summarize batch simulation results."""
    if results_df.empty:
        return {
            "total_fixtures": 0,
            "successful_simulations": 0,
            "failed_simulations": 0,
            "average_prob_team_a_win": 0.0,
            "average_prob_draw": 0.0,
            "average_prob_team_b_win": 0.0,
            "average_total_expected_goals": 0.0,
            "highest_confidence_match": None,
            "failed_matches": [],
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    successful = results_df[results_df["status"] == "success"].copy()
    failed = results_df[results_df["status"] == "failed"].copy()

    highest_confidence_match = None
    if not successful.empty:
        confidence = successful[["prob_team_a_win", "prob_draw", "prob_team_b_win"]].max(
            axis=1
        )
        top_index = confidence.idxmax()
        top_row = successful.loc[top_index]
        highest_confidence_match = {
            "match_id": top_row["match_id"],
            "team_a": top_row["team_a"],
            "team_b": top_row["team_b"],
            "max_probability": round(float(confidence.loc[top_index]), 4),
        }

    return {
        "total_fixtures": int(len(results_df)),
        "successful_simulations": int(len(successful)),
        "failed_simulations": int(len(failed)),
        "average_prob_team_a_win": round(float(successful["prob_team_a_win"].mean()), 4)
        if not successful.empty
        else 0.0,
        "average_prob_draw": round(float(successful["prob_draw"].mean()), 4)
        if not successful.empty
        else 0.0,
        "average_prob_team_b_win": round(float(successful["prob_team_b_win"].mean()), 4)
        if not successful.empty
        else 0.0,
        "average_total_expected_goals": round(
            float(successful["avg_total_goals_simulated"].mean()),
            4,
        )
        if not successful.empty
        else 0.0,
        "highest_confidence_match": highest_confidence_match,
        "failed_matches": failed[
            ["match_id", "team_a", "team_b", "error_message"]
        ].to_dict("records")
        if not failed.empty
        else [],
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


def save_batch_simulation_outputs(
    results_df: pd.DataFrame,
    summary: dict,
    output_dir: Path | None = None,
    prefix: str = "batch_match_simulation",
) -> dict[str, Path]:
    """Save batch simulation results and summary."""
    resolved_output_dir = output_dir or REPORTS_DIR / "simulations"
    resolved_output_dir.mkdir(parents=True, exist_ok=True)

    results_path = resolved_output_dir / f"{prefix}_results.csv"
    summary_path = resolved_output_dir / f"{prefix}_summary.json"
    results_df.to_csv(results_path, index=False, encoding=DEFAULT_ENCODING)
    summary_path.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False),
        encoding=DEFAULT_ENCODING,
    )
    return {
        "results_csv": results_path,
        "summary_json": summary_path,
    }
