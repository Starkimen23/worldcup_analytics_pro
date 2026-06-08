"""Monte Carlo simulation for individual football matches."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


SIMULATION_COLUMNS = [
    "simulation_id",
    "team_a",
    "team_b",
    "team_a_goals",
    "team_b_goals",
    "total_goals",
    "result",
    "scoreline",
    "team_a_win",
    "draw",
    "team_b_win",
    "both_teams_score",
    "over_1_5",
    "over_2_5",
    "over_3_5",
    "under_2_5",
]


class MonteCarloMatchSimulator:
    """Run reproducible Monte Carlo simulations for a single match."""

    def __init__(
        self,
        poisson_model,
        n_simulations: int = 10000,
        random_seed: int = 42,
        max_goals: int = 10,
    ) -> None:
        self.poisson_model = poisson_model
        self.n_simulations = n_simulations
        self.random_seed = random_seed
        self.max_goals = max_goals
        self._last_expected_goals: dict[str, Any] | None = None

    def simulate_match(self, team_a: str, team_b: str) -> pd.DataFrame:
        """Simulate n match outcomes from Poisson expected goals."""
        expected_goals = self.poisson_model.predict_expected_goals(team_a, team_b)
        self._last_expected_goals = expected_goals
        rng = np.random.default_rng(self.random_seed)

        team_a_goals = rng.poisson(
            expected_goals["expected_goals_team_a"],
            self.n_simulations,
        )
        team_b_goals = rng.poisson(
            expected_goals["expected_goals_team_b"],
            self.n_simulations,
        )
        team_a_goals = np.clip(team_a_goals, 0, self.max_goals)
        team_b_goals = np.clip(team_b_goals, 0, self.max_goals)
        total_goals = team_a_goals + team_b_goals

        result = np.where(
            team_a_goals > team_b_goals,
            "team_a_win",
            np.where(team_a_goals == team_b_goals, "draw", "team_b_win"),
        )

        simulations = pd.DataFrame(
            {
                "simulation_id": np.arange(1, self.n_simulations + 1),
                "team_a": expected_goals["team_a"],
                "team_b": expected_goals["team_b"],
                "team_a_goals": team_a_goals,
                "team_b_goals": team_b_goals,
                "total_goals": total_goals,
                "result": result,
            }
        )
        simulations["scoreline"] = (
            simulations["team_a_goals"].astype(str)
            + "-"
            + simulations["team_b_goals"].astype(str)
        )
        simulations["team_a_win"] = simulations["result"] == "team_a_win"
        simulations["draw"] = simulations["result"] == "draw"
        simulations["team_b_win"] = simulations["result"] == "team_b_win"
        simulations["both_teams_score"] = (
            (simulations["team_a_goals"] > 0) & (simulations["team_b_goals"] > 0)
        )
        simulations["over_1_5"] = simulations["total_goals"] > 1.5
        simulations["over_2_5"] = simulations["total_goals"] > 2.5
        simulations["over_3_5"] = simulations["total_goals"] > 3.5
        simulations["under_2_5"] = simulations["total_goals"] < 2.5

        return simulations[SIMULATION_COLUMNS]

    def summarize_simulations(
        self,
        simulations_df: pd.DataFrame,
        team_a: str,
        team_b: str,
    ) -> dict:
        """Summarize simulated match outcomes."""
        expected_goals = self._last_expected_goals or self.poisson_model.predict_expected_goals(
            team_a,
            team_b,
        )
        scoreline_counts = simulations_df["scoreline"].value_counts().head(10)
        top_scorelines = [
            {
                "scoreline": scoreline,
                "team_a_goals": _scoreline_goals(scoreline)[0],
                "team_b_goals": _scoreline_goals(scoreline)[1],
                "count": int(count),
                "probability": round(float(count / len(simulations_df)), 4),
            }
            for scoreline, count in scoreline_counts.items()
        ]
        most_common_scoreline = top_scorelines[0]["scoreline"] if top_scorelines else None

        return {
            "team_a": expected_goals["team_a"],
            "team_b": expected_goals["team_b"],
            "n_simulations": int(len(simulations_df)),
            "expected_goals_team_a_model": expected_goals["expected_goals_team_a"],
            "expected_goals_team_b_model": expected_goals["expected_goals_team_b"],
            "avg_goals_team_a_simulated": round(
                float(simulations_df["team_a_goals"].mean()),
                4,
            ),
            "avg_goals_team_b_simulated": round(
                float(simulations_df["team_b_goals"].mean()),
                4,
            ),
            "avg_total_goals_simulated": round(
                float(simulations_df["total_goals"].mean()),
                4,
            ),
            "prob_team_a_win": round(float(simulations_df["team_a_win"].mean()), 4),
            "prob_draw": round(float(simulations_df["draw"].mean()), 4),
            "prob_team_b_win": round(float(simulations_df["team_b_win"].mean()), 4),
            "prob_both_teams_score": round(
                float(simulations_df["both_teams_score"].mean()),
                4,
            ),
            "prob_over_1_5": round(float(simulations_df["over_1_5"].mean()), 4),
            "prob_over_2_5": round(float(simulations_df["over_2_5"].mean()), 4),
            "prob_over_3_5": round(float(simulations_df["over_3_5"].mean()), 4),
            "prob_under_2_5": round(float(simulations_df["under_2_5"].mean()), 4),
            "most_common_scoreline": most_common_scoreline,
            "top_scorelines": top_scorelines,
            "score_matrix": _score_matrix_from_simulations(simulations_df),
            "model_name": self.poisson_model.model_name,
            "model_version": self.poisson_model.model_version,
            "rating_column_used": expected_goals.get("rating_column_used"),
            "rating_column_used_team_a": expected_goals.get("rating_column_used_team_a"),
            "rating_column_used_team_b": expected_goals.get("rating_column_used_team_b"),
            "simulation_note": (
                "Monte Carlo match simulation using PoissonGoalModel expected goals "
                "as Poisson rate parameters."
            ),
            "disclaimer": (
                "Simulation outputs are probabilistic estimates, not certainties. "
                "This simulates an individual match only, not a tournament."
            ),
        }

    def run(self, team_a: str, team_b: str) -> dict:
        """Simulate and summarize one match."""
        simulations = self.simulate_match(team_a, team_b)
        summary = self.summarize_simulations(simulations, team_a, team_b)
        return {
            "summary": summary,
            "simulations_df": simulations,
        }


def _scoreline_goals(scoreline: str) -> tuple[int, int]:
    try:
        left, right = str(scoreline).split("-", maxsplit=1)
        return int(left), int(right)
    except Exception:
        return 0, 0


def _score_matrix_from_simulations(simulations_df: pd.DataFrame) -> list[dict[str, Any]]:
    total = max(len(simulations_df), 1)
    rows = []
    counts = simulations_df.groupby(["team_a_goals", "team_b_goals"], dropna=False).size().reset_index(name="count")
    for row in counts.itertuples(index=False):
        a = int(row.team_a_goals)
        b = int(row.team_b_goals)
        rows.append(
            {
                "scoreline": f"{a}-{b}",
                "team_a_goals": a,
                "team_b_goals": b,
                "count": int(row.count),
                "probability": round(float(row.count / total), 4),
            }
        )
    return rows
