"""Vectorized CPU Poisson match simulation helpers."""

from __future__ import annotations

from collections import Counter
from typing import Any

import numpy as np


def simulate_poisson_match_numpy(
    lambda_a: float,
    lambda_b: float,
    n_simulations: int,
    random_seed: int | None = None,
    max_goals: int = 10,
) -> dict[str, Any]:
    """Simulate one match with NumPy vectorized Poisson draws."""
    return simulate_many_poisson_matches_numpy(
        [lambda_a],
        [lambda_b],
        n_simulations=n_simulations,
        random_seed=random_seed,
        max_goals=max_goals,
    )[0]


def simulate_many_poisson_matches_numpy(
    lambdas_a: list[float],
    lambdas_b: list[float],
    n_simulations: int,
    random_seed: int | None = None,
    max_goals: int = 10,
) -> list[dict[str, Any]]:
    """Simulate many matches at once using NumPy arrays."""
    if n_simulations < 1:
        raise ValueError("n_simulations must be at least 1.")
    if len(lambdas_a) != len(lambdas_b):
        raise ValueError("lambdas_a and lambdas_b must have the same length.")
    if not lambdas_a:
        return []

    rng = np.random.default_rng(random_seed)
    rates_a = np.asarray(lambdas_a, dtype=float).reshape(-1, 1)
    rates_b = np.asarray(lambdas_b, dtype=float).reshape(-1, 1)
    goals_a = rng.poisson(rates_a, size=(len(lambdas_a), n_simulations))
    goals_b = rng.poisson(rates_b, size=(len(lambdas_b), n_simulations))
    goals_a = np.clip(goals_a, 0, max_goals)
    goals_b = np.clip(goals_b, 0, max_goals)

    results: list[dict[str, Any]] = []
    for index in range(len(lambdas_a)):
        row_a = goals_a[index]
        row_b = goals_b[index]
        scoreline_counter = Counter(
            f"{int(a)}-{int(b)}" for a, b in zip(row_a, row_b, strict=False)
        )
        total = float(n_simulations)
        distribution = {
            scoreline: round(count / total, 6)
            for scoreline, count in scoreline_counter.most_common()
        }
        results.append(
            {
                "team_a_win_probability": round(float(np.mean(row_a > row_b)), 6),
                "draw_probability": round(float(np.mean(row_a == row_b)), 6),
                "team_b_win_probability": round(float(np.mean(row_a < row_b)), 6),
                "average_goals_team_a": round(float(np.mean(row_a)), 6),
                "average_goals_team_b": round(float(np.mean(row_b)), 6),
                "scoreline_distribution": distribution,
                "backend_used": "cpu_numpy",
            }
        )
    return results
