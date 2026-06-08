"""Fast scoreline sampling from analytical Poisson packages."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from src.simulation.knockout_probabilities import label_knockout_result_surprise

VALID_SAMPLING_MODES = {"monte_carlo", "most_likely", "favorite", "expected_score"}


def sample_scoreline_from_package(
    package: dict[str, Any],
    rng: np.random.Generator,
) -> dict[str, Any]:
    """Sample one scoreline using cumulative probabilities."""
    draw = float(rng.random())
    index = int(np.searchsorted(package["cumulative_probabilities"], draw, side="right"))
    index = min(index, len(package["flattened_scores"]) - 1)
    goals = package["flattened_scores"][index]
    return _build_outcome(package, int(goals[0]), int(goals[1]), "monte_carlo")


def sample_many_scorelines_from_package(
    package: dict[str, Any],
    n: int,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """Sample many scorelines from a package in one vectorized draw."""
    if n < 1:
        raise ValueError("n must be at least 1.")
    indexes = np.searchsorted(
        package["cumulative_probabilities"],
        rng.random(n),
        side="right",
    )
    indexes = np.clip(indexes, 0, len(package["flattened_scores"]) - 1)
    scores = package["flattened_scores"][indexes]
    return pd.DataFrame(
        {
            "team_a_goals": scores[:, 0].astype(int),
            "team_b_goals": scores[:, 1].astype(int),
        }
    )


def sample_match_outcome_mode(
    package: dict[str, Any],
    rng: np.random.Generator,
    mode: str = "monte_carlo",
    knockout: bool = False,
) -> dict[str, Any]:
    """Sample or deterministically select an outcome according to mode."""
    if mode not in VALID_SAMPLING_MODES:
        raise ValueError(f"Invalid sampling mode: {mode}.")
    if knockout and mode == "favorite":
        outcome = _advance_favorite_outcome(package)
    elif mode == "monte_carlo":
        outcome = sample_scoreline_from_package(package, rng)
    elif mode == "most_likely":
        outcome = _most_likely_outcome(package)
    elif mode == "favorite":
        outcome = _favorite_outcome(package, knockout=knockout)
    else:
        outcome = _expected_score_outcome(package)

    if knockout and outcome["result_type"] == "draw":
        outcome = _resolve_knockout_draw(package, outcome, rng)
    outcome["sampling_mode"] = mode
    _attach_advance_fields(package, outcome)
    outcome["upset_label"] = (
        label_knockout_result_surprise(
            outcome.get("winner"),
            package["team_a"],
            package["team_b"],
            package.get("advance_probabilities", {}),
        )
        if knockout
        else classify_outcome_surprise(outcome)
    )
    return outcome


def classify_outcome_surprise(outcome: dict[str, Any]) -> str:
    """Classify whether the simulated result was expected or an upset."""
    result_type = outcome.get("result_type")
    probabilities = {
        "team_a_win": float(outcome["team_a_win_probability"]),
        "draw": float(outcome["draw_probability"]),
        "team_b_win": float(outcome["team_b_win_probability"]),
    }
    actual_probability = probabilities.get(result_type, 0.0)
    if actual_probability >= max(probabilities.values()):
        return "Resultado esperado"
    if actual_probability < 0.20:
        return "Alta sorpresa"
    return "Sorpresa"


def _most_likely_outcome(package: dict[str, Any]) -> dict[str, Any]:
    index = int(np.argmax(package["flattened_probabilities"]))
    goals = package["flattened_scores"][index]
    return _build_outcome(package, int(goals[0]), int(goals[1]), "most_likely")


def _favorite_outcome(package: dict[str, Any], knockout: bool) -> dict[str, Any]:
    probabilities = {
        "team_a_win": float(package["team_a_win_probability"]),
        "draw": float(package["draw_probability"]),
        "team_b_win": float(package["team_b_win_probability"]),
    }
    if not knockout and probabilities["draw"] >= max(probabilities["team_a_win"], probabilities["team_b_win"]):
        return _best_scoreline_for_result(package, "draw", "favorite")
    if probabilities["team_a_win"] >= probabilities["team_b_win"]:
        return _best_scoreline_for_result(package, "team_a_win", "favorite")
    return _best_scoreline_for_result(package, "team_b_win", "favorite")


def _advance_favorite_outcome(package: dict[str, Any]) -> dict[str, Any]:
    advance = package.get("advance_probabilities", {})
    team_a_advance = float(advance.get("team_a_advance_probability", package["team_a_win_probability"]))
    team_b_advance = float(advance.get("team_b_advance_probability", package["team_b_win_probability"]))
    if team_a_advance >= team_b_advance:
        return _best_scoreline_for_result(package, "team_a_win", "favorite")
    return _best_scoreline_for_result(package, "team_b_win", "favorite")


def _expected_score_outcome(package: dict[str, Any]) -> dict[str, Any]:
    goals_a = max(0, int(round(float(package["expected_goals_team_a"]))))
    goals_b = max(0, int(round(float(package["expected_goals_team_b"]))))
    max_goals = int(package.get("max_goals", 10))
    return _build_outcome(package, min(goals_a, max_goals), min(goals_b, max_goals), "expected_score")


def _best_scoreline_for_result(package: dict[str, Any], result_type: str, mode: str) -> dict[str, Any]:
    scores = package["flattened_scores"]
    probs = package["flattened_probabilities"]
    if result_type == "team_a_win":
        mask = scores[:, 0] > scores[:, 1]
    elif result_type == "team_b_win":
        mask = scores[:, 0] < scores[:, 1]
    else:
        mask = scores[:, 0] == scores[:, 1]
    masked_indexes = np.where(mask)[0]
    if len(masked_indexes) == 0:
        return _most_likely_outcome(package)
    best_index = int(masked_indexes[np.argmax(probs[masked_indexes])])
    goals = scores[best_index]
    return _build_outcome(package, int(goals[0]), int(goals[1]), mode)


def _resolve_knockout_draw(
    package: dict[str, Any],
    outcome: dict[str, Any],
    rng: np.random.Generator,
) -> dict[str, Any]:
    advance = package.get("advance_probabilities", {})
    team_a_prob = float(advance.get("team_a_extra_time_penalty_probability", 0.5))
    winner = package["team_a"] if float(rng.random()) <= team_a_prob else package["team_b"]
    loser = package["team_b"] if winner == package["team_a"] else package["team_a"]
    resolved = dict(outcome)
    resolved["winner"] = winner
    resolved["loser"] = loser
    resolved["decided_by"] = "extra_time_or_penalties"
    return resolved


def _attach_advance_fields(package: dict[str, Any], outcome: dict[str, Any]) -> None:
    advance = package.get("advance_probabilities", {})
    outcome["team_a_regular_win_probability"] = advance.get(
        "team_a_regular_win_probability",
        package.get("team_a_win_probability"),
    )
    outcome["team_b_regular_win_probability"] = advance.get(
        "team_b_regular_win_probability",
        package.get("team_b_win_probability"),
    )
    outcome["team_a_advance_probability"] = advance.get("team_a_advance_probability")
    outcome["team_b_advance_probability"] = advance.get("team_b_advance_probability")
    outcome["team_a_extra_time_penalty_probability"] = advance.get("team_a_extra_time_penalty_probability")
    outcome["team_b_extra_time_penalty_probability"] = advance.get("team_b_extra_time_penalty_probability")
    outcome["dominance_label"] = package.get("competitive_gap", {}).get("dominance_label")
    outcome["favorite"] = package.get("competitive_gap", {}).get("favorite")


def _build_outcome(
    package: dict[str, Any],
    goals_a: int,
    goals_b: int,
    sampling_mode: str,
) -> dict[str, Any]:
    if goals_a > goals_b:
        winner = package["team_a"]
        loser = package["team_b"]
        result_type = "team_a_win"
    elif goals_b > goals_a:
        winner = package["team_b"]
        loser = package["team_a"]
        result_type = "team_b_win"
    else:
        winner = None
        loser = None
        result_type = "draw"
    return {
        "team_a": package["team_a"],
        "team_b": package["team_b"],
        "team_a_goals": goals_a,
        "team_b_goals": goals_b,
        "winner": winner,
        "loser": loser,
        "result_type": result_type,
        "decided_by": "regular_time",
        "sampling_mode": sampling_mode,
        "team_a_win_probability": package["team_a_win_probability"],
        "draw_probability": package["draw_probability"],
        "team_b_win_probability": package["team_b_win_probability"],
        "expected_goals_team_a": package["expected_goals_team_a"],
        "expected_goals_team_b": package["expected_goals_team_b"],
    }
