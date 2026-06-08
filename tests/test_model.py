from __future__ import annotations

from itertools import islice, permutations
from pathlib import Path

import math

import pandas as pd

from scripts.build_v32_audit_outputs import summarize_calibration_candidates
from src.model_v32_pipeline import predict_match, simulate_wc2026, summary_probability
from src.wc2026_official_data import apply_team_aliases, load_official_groups

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROBABILITY_KEYS = ("home_win", "draw", "away_win")


def wc2026_teams() -> list[str]:
    groups = apply_team_aliases(load_official_groups(), "team_name")
    return groups["canonical_team_name"].tolist()


def probabilities(result: dict[str, object]) -> list[float]:
    return [float(result[key]) for key in PROBABILITY_KEYS]


def test_probabilities_sum_to_one() -> None:
    teams = wc2026_teams()
    for team_a, team_b in islice(permutations(teams, 2), 50):
        result = predict_match(team_a, team_b, "neutral", "2026-06-05")

        assert math.isclose(sum(probabilities(result)), 1.0, abs_tol=1e-6)


def test_no_nan_in_predictions_for_all_wc2026_pairs() -> None:
    teams = wc2026_teams()
    assert len(teams) == 48

    for team_a, team_b in permutations(teams, 2):
        result = predict_match(team_a, team_b, "neutral", "2026-06-05")

        assert all(not math.isnan(prob) for prob in probabilities(result))


def test_fallback_activates_for_unknown_team() -> None:
    result = predict_match("Atlantis XI", "France", "neutral", "2026-06-05")

    assert result["model_version"] == "v3.1_fallback_unknown_team"
    assert result["data_quality_a"] == "fallback"
    assert result["warnings"]
    assert math.isclose(sum(probabilities(result)), 1.0, abs_tol=1e-6)


def test_calibration_not_worse_than_baseline() -> None:
    path = PROJECT_ROOT / "validation" / "calibration_strategy_results.csv"
    if path.exists():
        summary = pd.read_csv(path)
    else:
        summary = summarize_calibration_candidates(
            pd.DataFrame(
                [
                    {
                        "split_id": "a",
                        "candidate": "v3_1_base",
                        "brier_score": 0.60,
                        "log_loss": 1.00,
                        "calibration_error": 0.06,
                    },
                    {
                        "split_id": "a",
                        "candidate": "unsafe_candidate",
                        "brier_score": 0.61,
                        "log_loss": 1.01,
                        "calibration_error": 0.07,
                    },
                ]
            )
        )

    baseline = summary[summary["candidate"] == "v3_1_base"].iloc[0]
    accepted = summary[summary["accepted"].astype(bool)]
    if accepted.empty:
        assert not (PROJECT_ROOT / "model" / "v3_2_calibrated.pkl").exists()
    else:
        best = accepted.sort_values(["delta_brier", "ece"]).iloc[0]
        assert float(best["brier"]) <= float(baseline["brier"])
        assert float(best["log_loss"]) <= float(baseline["log_loss"])
        assert float(best["ece"]) <= float(baseline["ece"])


def test_simulation_produces_valid_bracket() -> None:
    result = simulate_wc2026(n_simulations=20)

    assert summary_probability({"stage": {"United States": 0.75}}, "stage", ["USA", "United States"]) == 0.75
    assert len(result) == 48
    assert math.isclose(float(result["champion_prob"].sum()), 1.0, abs_tol=1e-6)
    assert ((result["champion_prob"] <= result["finalist_prob"]) & (result["finalist_prob"] <= result["semifinal_prob"])).all()
    assert ((result["semifinal_prob"] <= result["quarterfinal_prob"]) & (result["quarterfinal_prob"] <= result["r16_prob"])).all()
    assert ((result["r16_prob"] <= result["round_of_32_prob"]) & (result["round_of_32_prob"] <= 1.0)).all()
    assert ((result["group_exit_prob"] + result["round_of_32_prob"]).round(6) == 1.0).all()
    assert (PROJECT_ROOT / "simulations" / "wc2026_monte_carlo_N20.csv").exists()


def test_data_freshness_warning() -> None:
    result = predict_match("France", "Brazil", "neutral", "2030-01-01")

    assert result["data_freshness_warnings"]


def test_probabilities_bounded() -> None:
    teams = wc2026_teams()
    for team_a, team_b in islice(permutations(teams, 2), 50):
        result = predict_match(team_a, team_b, "neutral", "2026-06-05")

        assert all(0.0 <= prob <= 1.0 for prob in probabilities(result))


def test_uncertainty_metadata_present() -> None:
    result = predict_match("France", "Brazil", "neutral", "2026-06-05")

    assert result["uncertainty_tier"] in {"LOW", "MEDIUM", "HIGH", "VERY_HIGH"}
    assert set(result["probability_intervals"]) == set(PROBABILITY_KEYS)
    assert isinstance(result["high_uncertainty"], bool)
