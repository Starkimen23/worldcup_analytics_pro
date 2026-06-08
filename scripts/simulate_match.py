"""Run Monte Carlo simulation for a single match."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DEFAULT_ENCODING  # noqa: E402
from src.models.poisson import PoissonGoalModel  # noqa: E402
from src.paths import REPORTS_DIR  # noqa: E402
from src.ratings import RATINGS_DATA_DIR  # noqa: E402
from src.simulation.match_simulator import MonteCarloMatchSimulator  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Simulate one match with Monte Carlo using PoissonGoalModel."
    )
    parser.add_argument("--team-a", required=True)
    parser.add_argument("--team-b", required=True)
    parser.add_argument("--n-simulations", type=int, default=10000)
    parser.add_argument("--random-seed", type=int, default=42)
    parser.add_argument("--save-results", action="store_true")
    return parser.parse_args()


def _safe_slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", value.casefold()).strip("_")
    return re.sub(r"_+", "_", slug)


def _save_outputs(summary: dict, simulations: pd.DataFrame) -> tuple[Path, Path]:
    output_dir = REPORTS_DIR / "simulations"
    output_dir.mkdir(parents=True, exist_ok=True)
    file_stem = (
        f"match_simulation_{_safe_slug(summary['team_a'])}_vs_"
        f"{_safe_slug(summary['team_b'])}"
    )
    simulations_path = output_dir / f"{file_stem}.csv"
    summary_path = output_dir / f"{file_stem}_summary.json"
    simulations.to_csv(simulations_path, index=False, encoding=DEFAULT_ENCODING)
    summary_path.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False),
        encoding=DEFAULT_ENCODING,
    )
    return simulations_path, summary_path


def main() -> int:
    args = parse_args()
    ratings_path = RATINGS_DATA_DIR / "team_model_ratings.csv"
    if not ratings_path.exists():
        raise FileNotFoundError(
            "team_model_ratings.csv not found. Run scripts/build_model_team_ratings.py first."
        )

    ratings = pd.read_csv(ratings_path, encoding=DEFAULT_ENCODING)
    poisson_model = PoissonGoalModel().fit(ratings)
    simulator = MonteCarloMatchSimulator(
        poisson_model,
        n_simulations=args.n_simulations,
        random_seed=args.random_seed,
    )
    result = simulator.run(args.team_a, args.team_b)
    summary = result["summary"]
    simulations = result["simulations_df"]

    print(f"{summary['team_a']} vs {summary['team_b']}")
    print(f"Simulations: {summary['n_simulations']}")
    print("Model expected goals:")
    print(f"  {summary['team_a']}: {summary['expected_goals_team_a_model']:.4f}")
    print(f"  {summary['team_b']}: {summary['expected_goals_team_b_model']:.4f}")
    print("Simulated average goals:")
    print(f"  {summary['team_a']}: {summary['avg_goals_team_a_simulated']:.4f}")
    print(f"  {summary['team_b']}: {summary['avg_goals_team_b_simulated']:.4f}")
    print(f"  Total: {summary['avg_total_goals_simulated']:.4f}")
    print("1X2 simulation probabilities:")
    print(f"  {summary['team_a']} win: {summary['prob_team_a_win']:.4f}")
    print(f"  Draw: {summary['prob_draw']:.4f}")
    print(f"  {summary['team_b']} win: {summary['prob_team_b_win']:.4f}")
    print("Goal markets:")
    print(f"  Over 1.5: {summary['prob_over_1_5']:.4f}")
    print(f"  Over 2.5: {summary['prob_over_2_5']:.4f}")
    print(f"  Over 3.5: {summary['prob_over_3_5']:.4f}")
    print(f"  Under 2.5: {summary['prob_under_2_5']:.4f}")
    print(f"  Both teams score: {summary['prob_both_teams_score']:.4f}")
    print(f"Most common scoreline: {summary['most_common_scoreline']}")
    print("Top 10 scorelines:")
    for scoreline in summary["top_scorelines"]:
        print(
            f"  {scoreline['scoreline']}: "
            f"{scoreline['probability']:.4f} ({scoreline['count']})"
        )
    print(f"Simulation note: {summary['simulation_note']}")
    print(f"Disclaimer: {summary['disclaimer']}")

    if args.save_results:
        simulations_path, summary_path = _save_outputs(summary, simulations)
        print(f"Simulation results file: {simulations_path}")
        print(f"Simulation summary file: {summary_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
