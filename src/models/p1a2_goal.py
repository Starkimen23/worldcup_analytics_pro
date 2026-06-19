"""Inference-only P1A.2 goal model with calibrated scoreline distribution."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np


LOW_SCORES = ((0, 0), (1, 0), (1, 1), (2, 1))


@dataclass(frozen=True)
class P1A2GoalModel:
    model_version: str
    features: list[str]
    means: np.ndarray
    stds: np.ndarray
    beta_home: np.ndarray
    beta_away: np.ndarray
    shrinkage: float
    lambda_min: float
    lambda_max: float
    global_home_mean: float
    global_away_mean: float
    calibration: dict[str, float]

    @classmethod
    def from_artifact(cls, artifact: dict[str, Any]) -> "P1A2GoalModel":
        best = str(artifact["best_model"])
        model = artifact["models"][best]
        return cls(
            model_version=best,
            features=list(model["features"]),
            means=np.asarray(model["means"], dtype=float),
            stds=np.asarray(model["stds"], dtype=float),
            beta_home=np.asarray(model["beta_home"], dtype=float),
            beta_away=np.asarray(model["beta_away"], dtype=float),
            shrinkage=float(model["shrinkage"]),
            lambda_min=float(model["lambda_min"]),
            lambda_max=float(model["lambda_max"]),
            global_home_mean=float(model["global_home_mean"]),
            global_away_mean=float(model["global_away_mean"]),
            calibration={key: float(value) for key, value in model["calibration"].items()},
        )

    def predict(self, raw_features: dict[str, float], max_goals: int = 10) -> dict[str, Any]:
        values = np.asarray([float(raw_features[name]) for name in self.features], dtype=float)
        stds = np.where(self.stds == 0.0, 1.0, self.stds)
        x = np.concatenate([[1.0], (values - self.means) / stds])
        home = math.exp(float(np.clip(x @ self.beta_home, -5.0, 3.5)))
        away = math.exp(float(np.clip(x @ self.beta_away, -5.0, 3.5)))
        home = (1.0 - self.shrinkage) * home + self.shrinkage * self.global_home_mean
        away = (1.0 - self.shrinkage) * away + self.shrinkage * self.global_away_mean
        scale = self.calibration.get("goal_scale", 1.0)
        home = float(np.clip(home * scale, self.lambda_min, self.lambda_max))
        away = float(np.clip(away * scale, self.lambda_min, self.lambda_max))
        matrix = calibrated_scoreline_matrix(
            home,
            away,
            draw_factor=self.calibration.get("draw_factor", 1.0),
            low_score_factor=self.calibration.get("low_score_factor", 1.0),
            rho=self.calibration.get("rho", 0.0),
            max_goals=max_goals,
        )
        flat = [
            {
                "scoreline": f"{home_goals}-{away_goals}",
                "team_a_goals": home_goals,
                "team_b_goals": away_goals,
                "probability": round(float(matrix[home_goals, away_goals]), 8),
            }
            for home_goals in range(max_goals + 1)
            for away_goals in range(max_goals + 1)
        ]
        top = sorted(flat, key=lambda row: row["probability"], reverse=True)[:5]
        expected_home = float(sum(goal * matrix[goal, :].sum() for goal in range(max_goals + 1)))
        expected_away = float(sum(goal * matrix[:, goal].sum() for goal in range(max_goals + 1)))
        return {
            "model_version": self.model_version,
            "lambda_home": home,
            "lambda_away": away,
            "expected_goals_home": expected_home,
            "expected_goals_away": expected_away,
            "p_home_win": float(np.tril(matrix, -1).sum()),
            "p_draw": float(np.trace(matrix)),
            "p_away_win": float(np.triu(matrix, 1).sum()),
            "scoreline_matrix": flat,
            "most_likely_score": top[0]["scoreline"],
            "top_scorelines": top,
            "matrix_sum": float(matrix.sum()),
        }


def calibrated_scoreline_matrix(
    lambda_home: float,
    lambda_away: float,
    *,
    draw_factor: float = 1.0,
    low_score_factor: float = 1.0,
    rho: float = 0.0,
    max_goals: int = 10,
) -> np.ndarray:
    if lambda_home <= 0 or lambda_away <= 0:
        raise ValueError("Goal lambdas must be positive.")
    home = np.asarray([math.exp(-lambda_home) * lambda_home**goal / math.factorial(goal) for goal in range(max_goals + 1)])
    away = np.asarray([math.exp(-lambda_away) * lambda_away**goal / math.factorial(goal) for goal in range(max_goals + 1)])
    matrix = np.outer(home, away)
    diagonal = np.diag_indices_from(matrix)
    matrix[diagonal] *= draw_factor
    for cell in LOW_SCORES:
        matrix[cell] *= low_score_factor
    if rho:
        for cell, factor in {
            (0, 0): 1.0 - lambda_home * lambda_away * rho,
            (0, 1): 1.0 + lambda_home * rho,
            (1, 0): 1.0 + lambda_away * rho,
            (1, 1): 1.0 - rho,
        }.items():
            matrix[cell] *= max(float(factor), 0.05)
    total = float(matrix.sum())
    if not math.isfinite(total) or total <= 0:
        raise ValueError("Scoreline matrix has invalid mass.")
    return matrix / total
