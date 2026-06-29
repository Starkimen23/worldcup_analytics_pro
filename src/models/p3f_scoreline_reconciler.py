"""P3F scoreline reconciliation against v4.1 1X2 probabilities."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Mapping

import numpy as np


BUCKET_LABELS = ("home_win", "draw", "away_win")
EPSILON = 1e-15


@dataclass(frozen=True)
class P3FReconciliationResult:
    matrix: np.ndarray
    raw_matrix: np.ndarray
    raw_buckets: dict[str, float]
    target_buckets: dict[str, float]
    reconciled_buckets: dict[str, float]
    factors: dict[str, float]
    alpha: float
    beta: float


def poisson_scoreline_matrix(lambda_home: float, lambda_away: float, *, max_goals: int = 10) -> np.ndarray:
    """Build a normalized independent Poisson scoreline matrix."""
    if max_goals < 1:
        raise ValueError("max_goals must be at least 1.")
    home_lambda = max(float(lambda_home), EPSILON)
    away_lambda = max(float(lambda_away), EPSILON)
    goals = np.arange(max_goals + 1)
    home = np.asarray([_poisson_pmf(int(goal), home_lambda) for goal in goals], dtype=float)
    away = np.asarray([_poisson_pmf(int(goal), away_lambda) for goal in goals], dtype=float)
    return normalize_matrix(np.outer(home, away))


def reconcile_scoreline_matrix(
    scoreline_matrix: np.ndarray,
    target_buckets: Mapping[str, float] | tuple[float, float, float] | list[float] | np.ndarray,
    *,
    alpha: float = 1.0,
    beta: float = 0.0,
    tolerance: float = 1e-10,
) -> P3FReconciliationResult:
    """Reweight scorelines by 1X2 buckets, optionally tilting total goals.

    The target is blended with the raw Poisson bucket distribution:
    ``alpha * v4_1 + (1 - alpha) * poisson``. With ``alpha=0`` and
    ``beta=0`` this returns the normalized raw matrix exactly.
    """
    if not 0.0 <= float(alpha) <= 1.0:
        raise ValueError("alpha must be in [0, 1].")
    if tolerance <= 0.0:
        raise ValueError("tolerance must be positive.")

    raw_matrix = normalize_matrix(scoreline_matrix)
    raw_vector = bucket_probabilities_vector(raw_matrix)
    v4_vector = normalize_bucket_vector(target_buckets)
    blended_target = normalize_bucket_vector(float(alpha) * v4_vector + (1.0 - float(alpha)) * raw_vector)

    factors = _bucket_factors(raw_vector, blended_target)
    reconciled = _allocate_bucket_mass(raw_matrix, blended_target)
    if abs(float(beta)) > 0.0:
        reconciled = _apply_total_goals_tilt_preserving_buckets(reconciled, blended_target, float(beta))

    reconciled = normalize_matrix(reconciled)
    final_vector = bucket_probabilities_vector(reconciled)
    if not math.isclose(float(reconciled.sum()), 1.0, abs_tol=tolerance, rel_tol=0.0):
        raise ValueError("Reconciled scoreline matrix does not sum to 1.")
    if not np.all(final_vector >= -tolerance):
        raise ValueError("Reconciled scoreline matrix contains negative bucket mass.")
    if not np.allclose(final_vector, blended_target, atol=tolerance, rtol=0.0):
        raise ValueError("Reconciled buckets do not match blended target.")

    return P3FReconciliationResult(
        matrix=reconciled,
        raw_matrix=raw_matrix,
        raw_buckets=bucket_probabilities(raw_matrix),
        target_buckets=_vector_to_buckets(blended_target),
        reconciled_buckets=_vector_to_buckets(final_vector),
        factors=factors,
        alpha=float(alpha),
        beta=float(beta),
    )


def normalize_matrix(scoreline_matrix: np.ndarray) -> np.ndarray:
    matrix = np.asarray(scoreline_matrix, dtype=float)
    if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or matrix.shape[0] < 2:
        raise ValueError("Scoreline matrix must be square with at least two states.")
    if not np.isfinite(matrix).all() or (matrix < 0.0).any():
        raise ValueError("Scoreline matrix must contain finite non-negative values.")
    total = float(matrix.sum())
    if total <= 0.0:
        raise ValueError("Scoreline matrix must contain positive probability mass.")
    return matrix / total


def normalize_bucket_vector(
    buckets: Mapping[str, float] | tuple[float, float, float] | list[float] | np.ndarray,
) -> np.ndarray:
    if isinstance(buckets, Mapping):
        values = np.asarray([buckets[label] for label in BUCKET_LABELS], dtype=float)
    else:
        values = np.asarray(buckets, dtype=float)
    if values.shape != (3,):
        raise ValueError("Bucket probabilities must contain home_win, draw, away_win.")
    if not np.isfinite(values).all() or (values < 0.0).any():
        raise ValueError("Bucket probabilities must be finite and non-negative.")
    total = float(values.sum())
    if total <= 0.0:
        raise ValueError("Bucket probabilities must contain positive mass.")
    return values / total


def bucket_masks(size: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    if size < 2:
        raise ValueError("At least two goal states are required.")
    home_goals, away_goals = np.indices((size, size))
    return home_goals > away_goals, home_goals == away_goals, home_goals < away_goals


def bucket_probabilities_vector(scoreline_matrix: np.ndarray) -> np.ndarray:
    matrix = normalize_matrix(scoreline_matrix)
    masks = bucket_masks(matrix.shape[0])
    return np.asarray([float(matrix[mask].sum()) for mask in masks], dtype=float)


def bucket_probabilities(scoreline_matrix: np.ndarray) -> dict[str, float]:
    return _vector_to_buckets(bucket_probabilities_vector(scoreline_matrix))


def expected_total_goals(scoreline_matrix: np.ndarray) -> float:
    matrix = normalize_matrix(scoreline_matrix)
    goals = np.arange(matrix.shape[0], dtype=float)
    home_expected = float(goals @ matrix.sum(axis=1))
    away_expected = float(goals @ matrix.sum(axis=0))
    return home_expected + away_expected


def over_probability(scoreline_matrix: np.ndarray, threshold_goals: int) -> float:
    matrix = normalize_matrix(scoreline_matrix)
    home_goals, away_goals = np.indices(matrix.shape)
    return float(matrix[(home_goals + away_goals) > threshold_goals].sum())


def score_probability(scoreline_matrix: np.ndarray, home_goals: int, away_goals: int) -> float:
    matrix = normalize_matrix(scoreline_matrix)
    if home_goals < 0 or away_goals < 0:
        return EPSILON
    if home_goals >= matrix.shape[0] or away_goals >= matrix.shape[1]:
        return EPSILON
    return float(matrix[int(home_goals), int(away_goals)])


def top_scoreline(scoreline_matrix: np.ndarray) -> str:
    matrix = normalize_matrix(scoreline_matrix)
    home_goals, away_goals = np.unravel_index(int(np.argmax(matrix)), matrix.shape)
    return f"{int(home_goals)}-{int(away_goals)}"


def _allocate_bucket_mass(source: np.ndarray, target_vector: np.ndarray) -> np.ndarray:
    masks = bucket_masks(source.shape[0])
    result = np.zeros_like(source, dtype=float)
    for mask, target_mass in zip(masks, target_vector):
        if float(target_mass) <= EPSILON:
            continue
        current_mass = float(source[mask].sum())
        if current_mass > EPSILON:
            result[mask] = source[mask] * (float(target_mass) / current_mass)
        else:
            result[mask] = float(target_mass) / int(mask.sum())
    return result


def _apply_total_goals_tilt_preserving_buckets(
    reconciled: np.ndarray,
    target_vector: np.ndarray,
    beta: float,
) -> np.ndarray:
    home_goals, away_goals = np.indices(reconciled.shape)
    tilted = reconciled * np.exp(float(beta) * (home_goals + away_goals))
    return _allocate_bucket_mass(tilted, target_vector)


def _bucket_factors(raw_vector: np.ndarray, target_vector: np.ndarray) -> dict[str, float]:
    factors: dict[str, float] = {}
    for label, raw, target in zip(BUCKET_LABELS, raw_vector, target_vector):
        factors[label] = float(target / raw) if float(raw) > EPSILON else math.inf
    return factors


def _vector_to_buckets(values: np.ndarray) -> dict[str, float]:
    return {label: float(value) for label, value in zip(BUCKET_LABELS, values)}


def _poisson_pmf(goals: int, expected_goals: float) -> float:
    value = max(float(expected_goals), EPSILON)
    return math.exp(goals * math.log(value) - value - math.lgamma(goals + 1))
