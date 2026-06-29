"""Analytical Poisson probability cache for fast tournament simulation."""

from __future__ import annotations

import math
from itertools import product
from typing import Any

import numpy as np
import pandas as pd

from src.fifa_ranking import normalize_team_name_for_fifa_merge
from src.match_distribution import MatchDistribution
from src.prediction_modes import CANONICAL_GOAL_MODEL_VERSION, CANONICAL_POISSON_BASELINE_MODEL_VERSION
from src.simulation.fifa_dominance_calibration import (
    adjust_lambdas_for_competitive_gap,
    build_competitive_gap_lookup,
    calibrate_scoreline_distribution,
    compute_competitive_gap_from_lookup,
)
from src.simulation.knockout_probabilities import compute_knockout_advance_probabilities

V4_PROBABILITY_MODEL_VERSIONS = {"v4_trained_softmax_elo_form", "v4_1_weighted_softmax_elo_form"}
P3H_SCORELINE_MODEL_VERSIONS = {CANONICAL_GOAL_MODEL_VERSION}
GOAL_DERIVED_1X2_USAGE = "diagnostic_only_not_principal"


def poisson_score_matrix(
    lambda_a: float,
    lambda_b: float,
    max_goals: int = 10,
) -> np.ndarray:
    """Return a normalized scoreline probability matrix."""
    goals = np.arange(max_goals + 1)
    probs_a = np.asarray([_poisson_pmf(int(goal), lambda_a) for goal in goals], dtype=float)
    probs_b = np.asarray([_poisson_pmf(int(goal), lambda_b) for goal in goals], dtype=float)
    matrix = np.outer(probs_a, probs_b)
    total = float(matrix.sum())
    if total <= 0:
        return np.full((max_goals + 1, max_goals + 1), 1 / ((max_goals + 1) ** 2))
    return matrix / total


def compute_match_probability_package(
    team_a: str,
    team_b: str,
    lambda_a: float,
    lambda_b: float,
    max_goals: int = 10,
    competitive_gap: dict[str, Any] | None = None,
    calibration_mode: str = "balanced",
) -> dict[str, Any]:
    """Build all analytical probabilities needed for one directed matchup."""
    lambda_adjustment = adjust_lambdas_for_competitive_gap(
        lambda_a,
        lambda_b,
        team_a,
        team_b,
        competitive_gap or {},
        calibration_mode=calibration_mode,
    )
    adjusted_lambda_a = float(lambda_adjustment["adjusted_lambda_a"])
    adjusted_lambda_b = float(lambda_adjustment["adjusted_lambda_b"])
    matrix = poisson_score_matrix(adjusted_lambda_a, adjusted_lambda_b, max_goals=max_goals)
    if competitive_gap:
        matrix = calibrate_scoreline_distribution(
            matrix,
            competitive_gap,
            favorite_side=str(competitive_gap.get("favorite_side") or "team_a"),
            calibration_mode=calibration_mode,
        )
    pairs = np.asarray(list(product(range(max_goals + 1), repeat=2)), dtype=np.int16)
    probabilities = matrix.reshape(-1)
    probabilities = probabilities / probabilities.sum()
    cumulative = np.cumsum(probabilities)
    team_a_goals = pairs[:, 0]
    team_b_goals = pairs[:, 1]
    team_a_win_probability = float(probabilities[team_a_goals > team_b_goals].sum())
    draw_probability = float(probabilities[team_a_goals == team_b_goals].sum())
    team_b_win_probability = float(probabilities[team_a_goals < team_b_goals].sum())
    top_index = int(np.argmax(probabilities))
    most_likely = pairs[top_index]

    return {
        "team_a": team_a,
        "team_b": team_b,
        "lambda_a": adjusted_lambda_a,
        "lambda_b": adjusted_lambda_b,
        "original_lambda_a": float(lambda_a),
        "original_lambda_b": float(lambda_b),
        "lambda_adjustment": lambda_adjustment,
        "competitive_gap": competitive_gap or {},
        "calibration_mode": calibration_mode,
        "score_matrix": matrix,
        "flattened_scores": pairs,
        "flattened_probabilities": probabilities,
        "cumulative_probabilities": cumulative,
        "team_a_win_probability": round(team_a_win_probability, 6),
        "draw_probability": round(draw_probability, 6),
        "team_b_win_probability": round(team_b_win_probability, 6),
        "expected_goals_team_a": float(lambda_a),
        "expected_goals_team_b": float(lambda_b),
        "most_likely_scoreline": f"{int(most_likely[0])}-{int(most_likely[1])}",
        "max_goals": max_goals,
    }


def build_match_probability_cache(
    teams: list[str],
    ratings_df: pd.DataFrame | None = None,
    model_version: str = "ensemble_v3",
    max_goals: int = 10,
    calibration_mode: str = "fifa_strict",
    prediction_mode: str = "pre_match",
    as_of: str | None = None,
) -> dict[str, Any]:
    """Precompute analytical packages for all directed team matchups."""
    from backend.services.model_service import get_poisson_model_for_mode, load_team_model_ratings

    poisson_model_version = (
        CANONICAL_POISSON_BASELINE_MODEL_VERSION
        if model_version in V4_PROBABILITY_MODEL_VERSIONS or _uses_p3h_goal_model(model_version)
        else model_version
    )
    model = get_poisson_model_for_mode(poisson_model_version, prediction_mode=prediction_mode)
    ratings_df = ratings_df.copy() if ratings_df is not None else load_team_model_ratings().copy()
    if prediction_mode == "pre_tournament_frozen" and "model_score_v31_pre_wc2026_live" in ratings_df.columns:
        ratings_df["model_score_v31"] = pd.to_numeric(
            ratings_df["model_score_v31_pre_wc2026_live"], errors="coerce"
        ).combine_first(pd.to_numeric(ratings_df.get("model_score_v31"), errors="coerce"))
    team_lookup = _build_model_team_lookup(model)
    clean_teams = sorted({_resolve_model_team_name(team_lookup, str(team)) for team in teams if team})
    cache: dict[str, Any] = {
        "packages": {},
        "teams": clean_teams,
        "team_name_lookup": team_lookup,
        "model_version": model.model_version,
        "requested_model_version": model_version,
        "max_goals": max_goals,
        "calibration_mode": calibration_mode,
        "prediction_mode": prediction_mode,
        "as_of": as_of,
        "model": model,
        "scoreline_model_version": (
            CANONICAL_GOAL_MODEL_VERSION
            if model_version in V4_PROBABILITY_MODEL_VERSIONS or _uses_p3h_goal_model(model_version)
            else model.model_version
        ),
        "team_strengths": {},
        "ratings_df": ratings_df,
        "ratings_lookup": build_competitive_gap_lookup(ratings_df),
        "ratings_rows": len(ratings_df) if ratings_df is not None else None,
    }
    for team in clean_teams:
        try:
            cache["team_strengths"][team] = model.get_team_strength(team)
        except ValueError:
            cache["team_strengths"][team] = {"rating_value": 50.0}
    for team_a in clean_teams:
        for team_b in clean_teams:
            if team_a == team_b:
                continue
            _compute_and_store(cache, team_a, team_b)
    return cache


def get_match_package_from_cache(
    cache: dict[str, Any],
    team_a: str,
    team_b: str,
) -> dict[str, Any]:
    """Return a cached matchup package, computing it once if missing."""
    team_a = _resolve_model_team_name(cache.get("team_name_lookup", {}), team_a)
    team_b = _resolve_model_team_name(cache.get("team_name_lookup", {}), team_b)
    key = _cache_key(team_a, team_b)
    if key not in cache["packages"]:
        _compute_and_store(cache, team_a, team_b)
    return cache["packages"][key]


def _compute_and_store(cache: dict[str, Any], team_a: str, team_b: str) -> None:
    model = cache["model"]
    expected = model.predict_expected_goals(team_a, team_b)
    competitive_gap = compute_competitive_gap_from_lookup(
        expected["team_a"],
        expected["team_b"],
        cache.get("ratings_lookup", {}),
    )
    lambda_a = expected["expected_goals_team_a"]
    lambda_b = expected["expected_goals_team_b"]
    scoreline_model_version = model.model_version
    goal_model_version = None
    scoreline_source = f"poisson_{model.model_version}"
    goal_payload: dict[str, Any] | None = None
    if _uses_p3h_goal_model(str(cache.get("requested_model_version") or "")):
        try:
            from backend.services.p3h_goal_service import predict_p3h_goal_distribution

            goal_payload = predict_p3h_goal_distribution(
                expected["team_a"],
                expected["team_b"],
                prediction_mode=str(cache.get("prediction_mode") or "pre_match"),
                as_of=cache.get("as_of"),
                neutral=True,
                match_importance="major_tournament",
                max_goals=int(cache.get("max_goals", 10)),
            )
            lambda_a = float(goal_payload["expected_goals_team_a"])
            lambda_b = float(goal_payload["expected_goals_team_b"])
            scoreline_model_version = str(goal_payload.get("scoreline_model_version") or CANONICAL_GOAL_MODEL_VERSION)
            goal_model_version = goal_payload.get("goal_model_version")
            scoreline_source = str(goal_payload.get("scoreline_matrix_source") or "p3h_stabilized_lambda_model")
        except Exception as error:
            goal_payload = {
                "warnings": [
                    {
                        "code": "p3h_tournament_cache_fallback",
                        "severity": "medium",
                        "message": f"P3H cache build failed; Poisson v3.1 used: {type(error).__name__}.",
                    }
                ]
            }
    package = compute_match_probability_package(
        expected["team_a"],
        expected["team_b"],
        lambda_a,
        lambda_b,
        max_goals=int(cache.get("max_goals", 10)),
        competitive_gap=competitive_gap,
        calibration_mode=str(cache.get("calibration_mode", "fifa_strict")),
    )
    if goal_payload and goal_payload.get("score_matrix"):
        package = _replace_score_matrix(
            package,
            _matrix_from_score_rows(goal_payload["score_matrix"], max_goals=int(cache.get("max_goals", 10))),
            competitive_gap=competitive_gap,
            calibration_mode=str(cache.get("calibration_mode", "fifa_strict")),
        )
    package["scoreline_model_version"] = scoreline_model_version
    package["goal_model_version"] = goal_model_version
    package["base_poisson_model_version"] = model.model_version
    package["scoreline_matrix_source"] = scoreline_source
    package["goal_derived_1x2"] = {
        "home_win": round(float(package["team_a_win_probability"]), 6),
        "draw": round(float(package["draw_probability"]), 6),
        "away_win": round(float(package["team_b_win_probability"]), 6),
    }
    package["goal_derived_1x2_usage"] = GOAL_DERIVED_1X2_USAGE
    if goal_payload:
        package["goal_warnings"] = list(goal_payload.get("warnings") or [])
        package["over_under"] = goal_payload.get("over_under")
        package["p3h_parameters"] = goal_payload.get("p3h_parameters")
    package["requested_model_version"] = cache.get("requested_model_version")
    package["prediction_mode"] = cache.get("prediction_mode")
    package["as_of"] = cache.get("as_of")
    if cache.get("requested_model_version") in V4_PROBABILITY_MODEL_VERSIONS:
        package = _apply_v4_probabilities_to_score_matrix(package)
        if scoreline_source.startswith("p3h"):
            package["scoreline_matrix_source"] = f"{scoreline_source}_reweighted_to_v4_1x2"
    package["rating_value_team_a"] = expected.get("rating_value_team_a")
    package["rating_value_team_b"] = expected.get("rating_value_team_b")
    package["rating_column_used"] = expected.get("rating_column_used")
    package["advance_probabilities"] = compute_knockout_advance_probabilities(
        package["team_a"],
        package["team_b"],
        {
            "team_a_win_probability": package["team_a_win_probability"],
            "draw_probability": package["draw_probability"],
            "team_b_win_probability": package["team_b_win_probability"],
        },
        rating_a=package.get("rating_value_team_a") or 50.0,
        rating_b=package.get("rating_value_team_b") or 50.0,
        competitive_gap=competitive_gap,
    )
    package["match_distribution"] = MatchDistribution(
        home_team=package["team_a"],
        away_team=package["team_b"],
        as_of=str(cache.get("as_of") or "unspecified"),
        model_version=str(package.get("model_version") or model.model_version),
        prediction_mode=str(cache.get("prediction_mode") or "pre_match"),
        p_home_win=float(package["team_a_win_probability"]),
        p_draw=float(package["draw_probability"]),
        p_away_win=float(package["team_b_win_probability"]),
        expected_goals_home=float(package["expected_goals_team_a"]),
        expected_goals_away=float(package["expected_goals_team_b"]),
        scoreline_matrix=[
            {
                "team_a_goals": int(score[0]),
                "team_b_goals": int(score[1]),
                "probability": float(probability),
            }
            for score, probability in zip(
                package["flattened_scores"],
                package["flattened_probabilities"],
            )
        ],
        scoreline_source=str(package.get("scoreline_matrix_source") or f"poisson_{model.model_version}"),
        knockout_advance_probs=package["advance_probabilities"],
        features={"competitive_gap": competitive_gap},
        sources={
            "1x2_model_version": cache.get("requested_model_version"),
            "scoreline_model_version": package.get("scoreline_model_version"),
            "goal_model_version": package.get("goal_model_version"),
            "base_poisson_model_version": package.get("base_poisson_model_version"),
            "scoreline_matrix_source": package.get("scoreline_matrix_source"),
            "goal_derived_1x2": package.get("goal_derived_1x2"),
            "goal_derived_1x2_usage": package.get("goal_derived_1x2_usage"),
            "over_under": package.get("over_under"),
            "p3h_parameters": package.get("p3h_parameters"),
            "data_cutoff": cache.get("as_of"),
        },
        postprocessed_probs={
            "home_win": float(package["team_a_win_probability"]),
            "draw": float(package["draw_probability"]),
            "away_win": float(package["team_b_win_probability"]),
        },
    ).to_dict()
    cache["packages"][_cache_key(team_a, team_b)] = package


def _uses_p3h_goal_model(model_version: str) -> bool:
    return str(model_version) in P3H_SCORELINE_MODEL_VERSIONS or str(model_version) in V4_PROBABILITY_MODEL_VERSIONS


def _matrix_from_score_rows(rows: list[dict[str, Any]], *, max_goals: int) -> np.ndarray:
    matrix = np.zeros((max_goals + 1, max_goals + 1), dtype=float)
    for row in rows:
        goals_a = int(row.get("team_a_goals", 0))
        goals_b = int(row.get("team_b_goals", 0))
        if 0 <= goals_a <= max_goals and 0 <= goals_b <= max_goals:
            matrix[goals_a, goals_b] += float(row.get("probability", 0.0) or 0.0)
    total = float(matrix.sum())
    if total <= 0.0:
        return np.full((max_goals + 1, max_goals + 1), 1 / ((max_goals + 1) ** 2))
    return matrix / total


def _replace_score_matrix(
    package: dict[str, Any],
    matrix: np.ndarray,
    *,
    competitive_gap: dict[str, Any] | None,
    calibration_mode: str,
) -> dict[str, Any]:
    adjusted = np.asarray(matrix, dtype=float)
    total = float(adjusted.sum())
    adjusted = adjusted / total if total > 0.0 else adjusted
    if competitive_gap:
        adjusted = calibrate_scoreline_distribution(
            adjusted,
            competitive_gap,
            favorite_side=str(competitive_gap.get("favorite_side") or "team_a"),
            calibration_mode=calibration_mode,
        )
    total = float(adjusted.sum())
    if total <= 0.0:
        adjusted = np.full_like(adjusted, 1 / adjusted.size, dtype=float)
    else:
        adjusted = adjusted / total
    max_goals = int(adjusted.shape[0] - 1)
    pairs = np.asarray(list(product(range(max_goals + 1), repeat=2)), dtype=np.int16)
    probabilities = adjusted.reshape(-1)
    probabilities = probabilities / probabilities.sum()
    team_a_goals = pairs[:, 0]
    team_b_goals = pairs[:, 1]
    top_index = int(np.argmax(probabilities))
    most_likely = pairs[top_index]
    package["score_matrix"] = adjusted
    package["flattened_scores"] = pairs
    package["flattened_probabilities"] = probabilities
    package["cumulative_probabilities"] = probabilities.cumsum()
    package["team_a_win_probability"] = round(float(probabilities[team_a_goals > team_b_goals].sum()), 6)
    package["draw_probability"] = round(float(probabilities[team_a_goals == team_b_goals].sum()), 6)
    package["team_b_win_probability"] = round(float(probabilities[team_a_goals < team_b_goals].sum()), 6)
    package["most_likely_scoreline"] = f"{int(most_likely[0])}-{int(most_likely[1])}"
    package["max_goals"] = max_goals
    package.setdefault("lambda_adjustment", {})["score_matrix_base"] = "p3h_stabilized_lambda_model"
    return package


def _cache_key(team_a: str, team_b: str) -> tuple[str, str]:
    return (str(team_a), str(team_b))


def resolve_team_name_from_cache(cache: dict[str, Any], team_name: str) -> str:
    """Resolve an official/canonical name to the model team name used by cache."""
    return _resolve_model_team_name(cache.get("team_name_lookup", {}), team_name)


def _build_model_team_lookup(model: Any) -> dict[str, str]:
    lookup: dict[str, str] = {}
    table = getattr(model, "team_table", pd.DataFrame())
    if table.empty:
        return lookup
    for row in table.to_dict("records"):
        model_name = row.get("model_team_name")
        if not model_name or pd.isna(model_name):
            continue
        for column in ("model_team_name", "team_name", "fifa_team_name"):
            value = row.get(column)
            key = normalize_team_name_for_fifa_merge(value)
            if key and key not in lookup:
                lookup[key] = str(model_name)
    _add_alias_lookup(lookup)
    return lookup


def _add_alias_lookup(lookup: dict[str, str]) -> None:
    try:
        from src.wc2026_official_data import load_team_aliases

        aliases = load_team_aliases()
    except Exception:
        return
    if aliases.empty:
        return
    for row in aliases.to_dict("records"):
        source_key = normalize_team_name_for_fifa_merge(row.get("source_name"))
        canonical_key = normalize_team_name_for_fifa_merge(row.get("canonical_name"))
        canonical_name = lookup.get(canonical_key) or row.get("canonical_name")
        if source_key and canonical_name:
            lookup[source_key] = str(canonical_name)


def _resolve_model_team_name(lookup: dict[str, str], team_name: str) -> str:
    key = normalize_team_name_for_fifa_merge(team_name)
    return lookup.get(key, str(team_name))


def _poisson_pmf(goals: int, expected_goals: float) -> float:
    return math.exp(-expected_goals) * (expected_goals**goals) / math.factorial(goals)


def _apply_v4_probabilities_to_score_matrix(package: dict[str, Any]) -> dict[str, Any]:
    """Use Draft Analytica v4 1X2 probabilities while preserving scoreline shape."""
    from backend.services.v4_prediction_service import predict_match_v4

    try:
        v4 = predict_match_v4(
            package["team_a"],
            package["team_b"],
            neutral=True,
            match_importance="major_tournament",
            model_version=str(package.get("requested_model_version") or "v4_1_weighted_softmax_elo_form"),
            prediction_mode=str(package.get("prediction_mode") or "pre_match"),
            forecast_date=package.get("as_of"),
            live_overlay_enabled=False if package.get("prediction_mode") == "pre_tournament_frozen" else None,
        )
    except Exception:
        package["model_version"] = package.get("model_version", "ensemble_v3_1")
        package["probability_source"] = "poisson_fallback"
        return package

    target = {
        "team_a_win": float(v4["prob_team_a_win"]),
        "draw": float(v4["prob_draw"]),
        "team_b_win": float(v4["prob_team_b_win"]),
    }

    scores = package["flattened_scores"]
    probs = package["flattened_probabilities"].astype(float).copy()

    masks = {
        "team_a_win": scores[:, 0] > scores[:, 1],
        "draw": scores[:, 0] == scores[:, 1],
        "team_b_win": scores[:, 0] < scores[:, 1],
    }

    for result_type, mask in masks.items():
        current_sum = float(probs[mask].sum())
        if current_sum > 0:
            probs[mask] *= target[result_type] / current_sum

    probs = probs / probs.sum()

    package["flattened_probabilities"] = probs
    package["cumulative_probabilities"] = probs.cumsum()
    max_goals = int(package.get("max_goals", 10))
    matrix = np.zeros((max_goals + 1, max_goals + 1), dtype=float)
    for score, probability in zip(scores, probs):
        matrix[int(score[0]), int(score[1])] = float(probability)
    package["score_matrix"] = matrix
    top_index = int(np.argmax(probs))
    most_likely = scores[top_index]
    package["most_likely_scoreline"] = f"{int(most_likely[0])}-{int(most_likely[1])}"
    package["team_a_win_probability"] = round(target["team_a_win"], 6)
    package["draw_probability"] = round(target["draw"], 6)
    package["team_b_win_probability"] = round(target["team_b_win"], 6)
    package["model_version"] = v4.get("model_version", "v4_1_weighted_softmax_elo_form")
    package["probability_source"] = "draft_analytica_v4_1x2"
    package["v4_temperature"] = v4.get("temperature")
    package["v4_argmax_confidence"] = v4.get("argmax_confidence")
    package["v4_uncertainty_label"] = v4.get("uncertainty_label")

    return package
