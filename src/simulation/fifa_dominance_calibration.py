"""FIFA/Elo/V3 dominance calibration for official WC2026 simulations."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from src.fifa_ranking import normalize_team_name_for_fifa_merge

VALID_CALIBRATION_MODES = {"balanced", "fifa_strict", "favorite_path"}


def compute_competitive_gap(
    team_a: str,
    team_b: str,
    ratings_df: pd.DataFrame,
) -> dict[str, Any]:
    """Compute multi-signal competitive gap between two teams."""
    row_a = _find_team_row(ratings_df, team_a)
    row_b = _find_team_row(ratings_df, team_b)
    return _compute_competitive_gap_from_rows(team_a, team_b, row_a, row_b)


def build_competitive_gap_lookup(ratings_df: pd.DataFrame) -> dict[str, pd.Series]:
    """Build normalized team lookup once for fast matchup cache construction."""
    lookup: dict[str, pd.Series] = {}
    if ratings_df is None or ratings_df.empty:
        return lookup
    for _, row in ratings_df.iterrows():
        for column in ("model_team_name", "team_name", "fifa_team_name", "canonical_team_name"):
            if column not in row.index:
                continue
            key = normalize_team_name_for_fifa_merge(row.get(column))
            if key and key not in lookup:
                lookup[key] = row
    return lookup


def compute_competitive_gap_from_lookup(
    team_a: str,
    team_b: str,
    ratings_lookup: dict[str, pd.Series],
) -> dict[str, Any]:
    """Compute competitive gap from a prebuilt normalized lookup."""
    row_a = ratings_lookup.get(normalize_team_name_for_fifa_merge(team_a) or "")
    row_b = ratings_lookup.get(normalize_team_name_for_fifa_merge(team_b) or "")
    return _compute_competitive_gap_from_rows(team_a, team_b, row_a, row_b)


def _compute_competitive_gap_from_rows(
    team_a: str,
    team_b: str,
    row_a: pd.Series | None,
    row_b: pd.Series | None,
) -> dict[str, Any]:
    model_score_a = _first_number(row_a, "model_score_v3", "model_score_v2", "ranking_score", "adjusted_power_rating")
    model_score_b = _first_number(row_b, "model_score_v3", "model_score_v2", "ranking_score", "adjusted_power_rating")
    fifa_rank_a = _first_number(row_a, "fifa_rank")
    fifa_rank_b = _first_number(row_b, "fifa_rank")
    fifa_points_a = _first_number(row_a, "fifa_points")
    fifa_points_b = _first_number(row_b, "fifa_points")
    elo_a = _first_number(row_a, "elo_rating")
    elo_b = _first_number(row_b, "elo_rating")

    model_gap_signed = _safe_diff(model_score_a, model_score_b)
    fifa_points_gap_signed = _safe_diff(fifa_points_a, fifa_points_b)
    elo_gap_signed = _safe_diff(elo_a, elo_b)
    fifa_rank_gap_signed = _rank_gap(fifa_rank_a, fifa_rank_b)

    if _combined_strength(model_score_a, fifa_points_a, elo_a, fifa_rank_a) >= _combined_strength(model_score_b, fifa_points_b, elo_b, fifa_rank_b):
        favorite = team_a
        underdog = team_b
        favorite_side = "team_a"
        signed_multiplier = 1
    else:
        favorite = team_b
        underdog = team_a
        favorite_side = "team_b"
        signed_multiplier = -1

    model_score_gap = abs(model_gap_signed)
    fifa_rank_gap = abs(fifa_rank_gap_signed)
    fifa_points_gap = abs(fifa_points_gap_signed)
    elo_gap = abs(elo_gap_signed)
    dominance_score = _dominance_score(model_score_gap, fifa_rank_gap, fifa_points_gap, elo_gap)
    dominance_label = _dominance_label(dominance_score, model_score_gap, fifa_rank_gap)

    return {
        "team_a": team_a,
        "team_b": team_b,
        "fifa_rank_a": fifa_rank_a,
        "fifa_rank_b": fifa_rank_b,
        "fifa_rank_gap": fifa_rank_gap,
        "fifa_points_a": fifa_points_a,
        "fifa_points_b": fifa_points_b,
        "fifa_points_gap": fifa_points_gap,
        "elo_a": elo_a,
        "elo_b": elo_b,
        "elo_gap": elo_gap,
        "model_score_a": model_score_a,
        "model_score_b": model_score_b,
        "model_score_gap": model_score_gap,
        "favorite": favorite,
        "underdog": underdog,
        "favorite_side": favorite_side,
        "dominance_score": round(dominance_score, 3),
        "dominance_label": dominance_label,
        "signed_gap_towards_team_a": signed_multiplier * dominance_score,
        "warnings": _warnings(
            row_a,
            row_b,
            fifa_rank_a,
            fifa_rank_b,
            fifa_points_a,
            fifa_points_b,
            elo_a,
            elo_b,
        ),
    }


def adjust_lambdas_for_competitive_gap(
    lambda_a: float,
    lambda_b: float,
    team_a: str,
    team_b: str,
    competitive_gap: dict[str, Any],
    calibration_mode: str = "fifa_strict",
) -> dict[str, Any]:
    """Adjust expected goals for mismatches while preserving upset possibility."""
    _validate_calibration_mode(calibration_mode)
    original_a = float(lambda_a)
    original_b = float(lambda_b)
    if calibration_mode == "balanced":
        favorite_multiplier = 1.0
        underdog_multiplier = 1.0
    else:
        favorite_multiplier, underdog_multiplier = _lambda_multipliers(
            competitive_gap.get("dominance_label", "Parejo"),
            favorite_path=calibration_mode == "favorite_path",
        )

    favorite_side = competitive_gap.get("favorite_side")
    if favorite_side == "team_a":
        adjusted_a = min(original_a * favorite_multiplier, 3.20)
        adjusted_b = max(original_b * underdog_multiplier, 0.25)
    elif favorite_side == "team_b":
        adjusted_a = max(original_a * underdog_multiplier, 0.25)
        adjusted_b = min(original_b * favorite_multiplier, 3.20)
    else:
        adjusted_a = original_a
        adjusted_b = original_b

    return {
        "team_a": team_a,
        "team_b": team_b,
        "original_lambda_a": original_a,
        "original_lambda_b": original_b,
        "adjusted_lambda_a": round(adjusted_a, 6),
        "adjusted_lambda_b": round(adjusted_b, 6),
        "favorite_multiplier": favorite_multiplier,
        "underdog_multiplier": underdog_multiplier,
        "calibration_mode": calibration_mode,
        "applied": calibration_mode != "balanced",
    }


def suppress_unrealistic_draws(
    probabilities: dict[str, float],
    competitive_gap: dict[str, Any],
) -> dict[str, float]:
    """Cap draw probability in clear mismatches and redistribute mass."""
    label = competitive_gap.get("dominance_label", "Parejo")
    draw_caps = {
        "Favorito claro": 0.22,
        "Favorito fuerte": 0.18,
        "Favorito elite": 0.15,
        "Favorito élite": 0.15,
        "Mismatch extremo": 0.12,
    }
    cap = draw_caps.get(label)
    result = dict(probabilities)
    draw = float(result.get("draw_probability", result.get("draw", 0.0)))
    if cap is None or draw <= cap:
        return _normalize_probability_dict(result)

    removed = draw - cap
    favorite_side = competitive_gap.get("favorite_side")
    result[_prob_key(favorite_side)] = float(result.get(_prob_key(favorite_side), 0.0)) + removed * 0.80
    underdog_side = "team_b" if favorite_side == "team_a" else "team_a"
    result[_prob_key(underdog_side)] = float(result.get(_prob_key(underdog_side), 0.0)) + removed * 0.20
    result["draw_probability"] = cap
    return _normalize_probability_dict(result)


def calibrate_scoreline_distribution(
    score_matrix: np.ndarray,
    competitive_gap: dict[str, Any],
    favorite_side: str,
    calibration_mode: str = "fifa_strict",
) -> np.ndarray:
    """Reweight scoreline cells for clear favorite/underdog mismatches."""
    _validate_calibration_mode(calibration_mode)
    if calibration_mode == "balanced":
        return _normalize_matrix(score_matrix)

    label = competitive_gap.get("dominance_label", "Parejo")
    favorite_win, draw, underdog_win = _matrix_multipliers(label, calibration_mode == "favorite_path")
    if favorite_win == draw == underdog_win == 1.0:
        return _normalize_matrix(score_matrix)

    goals = np.arange(score_matrix.shape[0])
    a_goals, b_goals = np.meshgrid(goals, goals, indexing="ij")
    if favorite_side == "team_a":
        favorite_mask = a_goals > b_goals
        underdog_mask = a_goals < b_goals
    else:
        favorite_mask = a_goals < b_goals
        underdog_mask = a_goals > b_goals
    draw_mask = a_goals == b_goals

    calibrated = np.array(score_matrix, dtype=float, copy=True)
    calibrated[favorite_mask] *= favorite_win
    calibrated[draw_mask] *= draw
    calibrated[underdog_mask] *= underdog_win
    return _normalize_matrix(calibrated)


def _find_team_row(ratings_df: pd.DataFrame, team_name: str) -> pd.Series | None:
    if ratings_df is None or ratings_df.empty:
        return None
    key = normalize_team_name_for_fifa_merge(team_name)
    for column in ("model_team_name", "team_name", "fifa_team_name", "canonical_team_name"):
        if column not in ratings_df.columns:
            continue
        keys = ratings_df[column].map(normalize_team_name_for_fifa_merge)
        matches = ratings_df[keys == key]
        if not matches.empty:
            return matches.iloc[0]
    return None


def _first_number(row: pd.Series | None, *columns: str) -> float | None:
    if row is None:
        return None
    for column in columns:
        if column not in row.index:
            continue
        value = row.get(column)
        if pd.isna(value):
            continue
        try:
            parsed = float(value)
        except (TypeError, ValueError):
            continue
        if np.isfinite(parsed):
            return parsed
    return None


def _safe_diff(a: float | None, b: float | None) -> float:
    if a is None or b is None:
        return 0.0
    return float(a) - float(b)


def _rank_gap(rank_a: float | None, rank_b: float | None) -> float:
    if rank_a is None or rank_b is None:
        return 0.0
    return float(rank_b) - float(rank_a)


def _combined_strength(
    model_score: float | None,
    fifa_points: float | None,
    elo: float | None,
    fifa_rank: float | None,
) -> float:
    score = (model_score or 50.0) * 3.0
    score += ((fifa_points or 1200.0) - 1200.0) / 4.0
    score += ((elo or 1500.0) - 1500.0) / 20.0
    if fifa_rank is not None:
        score += max(0.0, 250.0 - fifa_rank) / 1.5
    return score


def _dominance_score(model_gap: float, rank_gap: float, points_gap: float, elo_gap: float) -> float:
    points_component = points_gap / 12.0
    elo_component = elo_gap / 18.0
    rank_component = rank_gap / 3.2
    return max(model_gap, rank_component, (model_gap * 0.65) + points_component + elo_component)


def _dominance_label(dominance_score: float, model_gap: float, rank_gap: float) -> str:
    if model_gap >= 38 or rank_gap >= 110:
        return "Mismatch extremo"
    if model_gap >= 32 or rank_gap >= 80:
        return "Favorito elite"
    if model_gap >= 18 or rank_gap >= 50 or dominance_score >= 24:
        return "Favorito fuerte"
    if model_gap >= 10 or rank_gap >= 30 or dominance_score >= 10:
        return "Favorito claro"
    if model_gap >= 5 or dominance_score >= 5:
        return "Ventaja ligera"
    return "Parejo"


def _lambda_multipliers(label: str, favorite_path: bool) -> tuple[float, float]:
    multipliers = {
        "Favorito claro": (1.06, 0.96),
        "Favorito fuerte": (1.12, 0.90),
        "Favorito elite": (1.18, 0.84),
        "Favorito élite": (1.18, 0.84),
        "Mismatch extremo": (1.25, 0.78),
    }
    favorite, underdog = multipliers.get(label, (1.0, 1.0))
    if favorite_path and label != "Parejo":
        favorite = min(favorite + 0.05, 1.32)
        underdog = max(underdog - 0.05, 0.70)
    return favorite, underdog


def _matrix_multipliers(label: str, favorite_path: bool) -> tuple[float, float, float]:
    multipliers = {
        "Favorito fuerte": (1.15, 0.80, 0.75),
        "Favorito elite": (1.25, 0.65, 0.60),
        "Favorito élite": (1.25, 0.65, 0.60),
        "Mismatch extremo": (1.35, 0.50, 0.45),
    }
    favorite, draw, underdog = multipliers.get(label, (1.0, 1.0, 1.0))
    if favorite_path and label != "Parejo":
        favorite += 0.10
        draw *= 0.75
        underdog *= 0.75
    return favorite, draw, underdog


def _prob_key(side: str | None) -> str:
    return "team_a_win_probability" if side == "team_a" else "team_b_win_probability"


def _normalize_probability_dict(probabilities: dict[str, float]) -> dict[str, float]:
    keys = ["team_a_win_probability", "draw_probability", "team_b_win_probability"]
    total = sum(float(probabilities.get(key, 0.0)) for key in keys)
    if total <= 0:
        return {
            "team_a_win_probability": 1 / 3,
            "draw_probability": 1 / 3,
            "team_b_win_probability": 1 / 3,
        }
    result = dict(probabilities)
    for key in keys:
        result[key] = float(result.get(key, 0.0)) / total
    return result


def _normalize_matrix(matrix: np.ndarray) -> np.ndarray:
    total = float(matrix.sum())
    if total <= 0:
        return np.full_like(matrix, 1 / matrix.size, dtype=float)
    return matrix / total


def _warnings(
    row_a: pd.Series | None,
    row_b: pd.Series | None,
    fifa_rank_a: float | None,
    fifa_rank_b: float | None,
    fifa_points_a: float | None,
    fifa_points_b: float | None,
    elo_a: float | None,
    elo_b: float | None,
) -> list[str]:
    warnings = []
    if row_a is None:
        warnings.append("Missing ratings for team_a")
    if row_b is None:
        warnings.append("Missing ratings for team_b")
    if fifa_rank_a is None or fifa_rank_b is None or fifa_points_a is None or fifa_points_b is None:
        warnings.append("Missing FIFA rank/points for at least one team")
    if elo_a is None or elo_b is None:
        warnings.append("Missing Elo rating for at least one team")
    return warnings


def _validate_calibration_mode(calibration_mode: str) -> None:
    if calibration_mode not in VALID_CALIBRATION_MODES:
        raise ValueError("calibration_mode must be one of: balanced, fifa_strict, favorite_path.")
