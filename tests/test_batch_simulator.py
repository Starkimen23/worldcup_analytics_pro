from pathlib import Path

import pandas as pd
import pytest

from src.simulation.batch_simulator import (
    load_fixtures,
    save_batch_simulation_outputs,
    simulate_batch_fixtures,
    summarize_batch_simulations,
    validate_fixtures,
)


class MockSimulator:
    def run(self, team_a: str, team_b: str) -> dict:
        if team_a == "Broken":
            raise ValueError("Cannot simulate fixture")

        return {
            "summary": {
                "team_a": team_a,
                "team_b": team_b,
                "expected_goals_team_a_model": 1.2,
                "expected_goals_team_b_model": 1.1,
                "avg_goals_team_a_simulated": 1.2,
                "avg_goals_team_b_simulated": 1.1,
                "avg_total_goals_simulated": 2.3,
                "prob_team_a_win": 0.4,
                "prob_draw": 0.25,
                "prob_team_b_win": 0.35,
                "prob_over_2_5": 0.5,
                "prob_under_2_5": 0.5,
                "prob_both_teams_score": 0.55,
                "most_common_scoreline": "1-1",
                "top_scorelines": [{"scoreline": "1-1", "probability": 0.1}],
                "model_name": "MockPoisson",
                "model_version": "0.0",
                "simulation_note": "Mock simulation.",
                "disclaimer": "Mock disclaimer.",
            }
        }


def test_validate_fixtures_detects_missing_columns() -> None:
    validation = validate_fixtures(pd.DataFrame({"team_a": ["Brazil"]}))

    assert validation["is_valid"] is False
    assert "match_id" in validation["missing_columns"]
    assert "team_b" in validation["missing_columns"]


def test_validate_fixtures_accepts_minimal_valid_fixtures() -> None:
    fixtures = pd.DataFrame(
        {
            "match_id": ["M001"],
            "team_a": ["Brazil"],
            "team_b": ["Germany"],
        }
    )

    validation = validate_fixtures(fixtures)

    assert validation["is_valid"] is True
    assert validation["row_count"] == 1


def test_simulate_batch_fixtures_returns_one_row_per_fixture() -> None:
    fixtures = pd.DataFrame(
        {
            "match_id": ["M001", "M002"],
            "team_a": ["Brazil", "Argentina"],
            "team_b": ["Germany", "France"],
        }
    )

    results = simulate_batch_fixtures(fixtures, MockSimulator())

    assert len(results) == 2
    assert set(results["status"]) == {"success"}


def test_simulate_batch_fixtures_does_not_break_on_failed_fixture() -> None:
    fixtures = pd.DataFrame(
        {
            "match_id": ["M001", "M002"],
            "team_a": ["Brazil", "Broken"],
            "team_b": ["Germany", "France"],
        }
    )

    results = simulate_batch_fixtures(fixtures, MockSimulator())

    assert len(results) == 2
    assert "failed" in set(results["status"])


def test_summarize_batch_simulations_counts_total_fixtures() -> None:
    fixtures = pd.DataFrame(
        {
            "match_id": ["M001"],
            "team_a": ["Brazil"],
            "team_b": ["Germany"],
        }
    )
    results = simulate_batch_fixtures(fixtures, MockSimulator())

    summary = summarize_batch_simulations(results)

    assert summary["total_fixtures"] == 1
    assert summary["successful_simulations"] == 1


def test_save_batch_simulation_outputs_writes_files(tmp_path: Path) -> None:
    results = pd.DataFrame({"match_id": ["M001"], "status": ["success"]})
    summary = {"total_fixtures": 1}

    paths = save_batch_simulation_outputs(
        results,
        summary,
        output_dir=tmp_path,
        prefix="test_batch",
    )

    assert paths["results_csv"].exists()
    assert paths["summary_json"].exists()


def test_load_fixtures_raises_file_not_found(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_fixtures(tmp_path / "missing.csv")
