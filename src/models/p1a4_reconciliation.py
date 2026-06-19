"""Pure scoreline reconciliation against an authoritative 1X2 distribution."""

from __future__ import annotations

import math

import numpy as np


DEFAULT_TOLERANCE = 1e-10
ZERO_BUCKET_EPSILON = 1e-15


def reconcile_scoreline_matrix_to_1x2(
    scoreline_matrix: np.ndarray,
    target_home_prob: float,
    target_draw_prob: float,
    target_away_prob: float,
    *,
    tolerance: float = DEFAULT_TOLERANCE,
    zero_bucket_epsilon: float = ZERO_BUCKET_EPSILON,
) -> np.ndarray:
    """Rescale home/draw/away scoreline buckets to an authoritative 1X2 target.

    Relative scoreline probabilities are preserved inside every bucket with
    positive source mass. If a bucket is empty, its target mass is distributed
    uniformly over the scorelines belonging to that bucket.
    """
    matrix = np.asarray(scoreline_matrix, dtype=float)
    if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or matrix.shape[0] < 2:
        raise ValueError("Scoreline matrix must be square with at least two goal states.")
    if not np.isfinite(matrix).all() or (matrix < 0.0).any():
        raise ValueError("Scoreline matrix must contain finite non-negative values.")
    source_total = float(matrix.sum())
    if source_total <= 0.0:
        raise ValueError("Scoreline matrix must contain positive probability mass.")
    if tolerance <= 0.0 or zero_bucket_epsilon < 0.0:
        raise ValueError("Tolerance must be positive and zero-bucket epsilon non-negative.")

    targets = np.asarray(
        [target_home_prob, target_draw_prob, target_away_prob],
        dtype=float,
    )
    if not np.isfinite(targets).all() or (targets < 0.0).any():
        raise ValueError("Target 1X2 probabilities must be finite and non-negative.")
    target_total = float(targets.sum())
    if target_total <= 0.0:
        raise ValueError("Target 1X2 probabilities must have positive mass.")
    targets /= target_total

    normalized = matrix / source_total
    home_mask, draw_mask, away_mask = scoreline_bucket_masks(matrix.shape[0])
    reconciled = np.zeros_like(normalized)
    for mask, target in zip((home_mask, draw_mask, away_mask), targets):
        bucket_mass = float(normalized[mask].sum())
        if target <= zero_bucket_epsilon:
            continue
        if bucket_mass > zero_bucket_epsilon:
            reconciled[mask] = normalized[mask] * (float(target) / bucket_mass)
        else:
            cell_count = int(mask.sum())
            if cell_count == 0:
                raise ValueError("Cannot allocate target mass to an empty scoreline bucket.")
            reconciled[mask] = float(target) / cell_count

    reconciled_total = float(reconciled.sum())
    if not math.isfinite(reconciled_total) or reconciled_total <= 0.0:
        raise ValueError("Reconciled scoreline matrix has invalid mass.")
    reconciled /= reconciled_total

    final_buckets = scoreline_bucket_probabilities(reconciled)
    if not math.isclose(float(reconciled.sum()), 1.0, abs_tol=tolerance, rel_tol=0.0):
        raise ValueError("Reconciled scoreline matrix does not sum to one.")
    if not np.allclose(final_buckets, targets, atol=tolerance, rtol=0.0):
        raise ValueError(
            "Reconciled scoreline buckets do not match the target 1X2 distribution."
        )
    return reconciled


def scoreline_bucket_masks(size: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    if size < 2:
        raise ValueError("At least two scoreline states are required.")
    home_goals, away_goals = np.indices((size, size))
    return home_goals > away_goals, home_goals == away_goals, home_goals < away_goals


def scoreline_bucket_probabilities(scoreline_matrix: np.ndarray) -> np.ndarray:
    matrix = np.asarray(scoreline_matrix, dtype=float)
    if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
        raise ValueError("Scoreline matrix must be square.")
    home_mask, draw_mask, away_mask = scoreline_bucket_masks(matrix.shape[0])
    return np.asarray(
        [matrix[home_mask].sum(), matrix[draw_mask].sum(), matrix[away_mask].sum()],
        dtype=float,
    )


def scoreline_matrix_to_rows(scoreline_matrix: np.ndarray) -> list[dict[str, float | int | str]]:
    matrix = np.asarray(scoreline_matrix, dtype=float)
    return [
        {
            "scoreline": f"{home_goals}-{away_goals}",
            "team_a_goals": home_goals,
            "team_b_goals": away_goals,
            "probability": float(matrix[home_goals, away_goals]),
        }
        for home_goals in range(matrix.shape[0])
        for away_goals in range(matrix.shape[1])
    ]


def scoreline_expected_goals(scoreline_matrix: np.ndarray) -> tuple[float, float]:
    matrix = np.asarray(scoreline_matrix, dtype=float)
    goals = np.arange(matrix.shape[0], dtype=float)
    return float(goals @ matrix.sum(axis=1)), float(goals @ matrix.sum(axis=0))
