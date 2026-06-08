"""Simulate a sample 48-team World Cup 2026 format scenario."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DEFAULT_ENCODING  # noqa: E402
from src.models.poisson import PoissonGoalModel  # noqa: E402
from src.paths import REPORTS_DIR, SCENARIOS_DATA_DIR  # noqa: E402
from src.ratings import RATINGS_DATA_DIR  # noqa: E402
from src.simulation.match_simulator import MonteCarloMatchSimulator  # noqa: E402
from src.simulation.world_cup_2026 import WorldCup2026Simulator  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Simulate a sample World Cup 2026 48-team format scenario."
    )
    parser.add_argument(
        "--tournament-path",
        type=Path,
        default=SCENARIOS_DATA_DIR / "sample_world_cup_2026_48_teams.csv",
    )
    parser.add_argument("--n-tournaments", type=int, default=100)
    parser.add_argument("--n-match-simulations", type=int, default=500)
    parser.add_argument("--random-seed", type=int, default=42)
    parser.add_argument("--save-results", action="store_true")
    return parser.parse_args()


def _load_ratings() -> pd.DataFrame:
    ratings_path = RATINGS_DATA_DIR / "team_model_ratings.csv"
    if not ratings_path.exists():
        raise FileNotFoundError(
            "team_model_ratings.csv not found. Run scripts/build_model_team_ratings.py first."
        )

    return pd.read_csv(ratings_path, encoding=DEFAULT_ENCODING)


def _save_outputs(runs_df: pd.DataFrame, summary: dict) -> tuple[Path, Path]:
    output_dir = REPORTS_DIR / "simulations"
    output_dir.mkdir(parents=True, exist_ok=True)
    runs_path = output_dir / "world_cup_2026_sample_runs.csv"
    summary_path = output_dir / "world_cup_2026_sample_summary.json"
    runs_df.to_csv(runs_path, index=False, encoding=DEFAULT_ENCODING)
    summary_path.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False),
        encoding=DEFAULT_ENCODING,
    )
    return runs_path, summary_path


def _print_top_probabilities(title: str, probabilities: dict[str, float], top_n: int = 20) -> None:
    print(title)
    if not probabilities:
        print("  None")
        return

    for team_name, probability in list(probabilities.items())[:top_n]:
        print(f"  {team_name}: {probability:.4f}")


def main() -> int:
    args = parse_args()
    ratings = _load_ratings()
    poisson_model = PoissonGoalModel().fit(ratings)
    match_simulator = MonteCarloMatchSimulator(
        poisson_model,
        n_simulations=args.n_match_simulations,
        random_seed=args.random_seed,
    )
    simulator = WorldCup2026Simulator(
        match_simulator,
        random_seed=args.random_seed,
    )

    teams = simulator.load_teams(args.tournament_path)
    validation = simulator.validate_48_team_format(teams)
    if not validation["is_valid"]:
        raise ValueError(
            "Invalid 48-team scenario. Missing columns: "
            + ", ".join(validation["missing_columns"])
            + f"; team_count={validation['team_count']}; "
            + f"group_count={validation['group_count']}; "
            + f"teams_per_group={validation['teams_per_group']}"
        )

    for warning in validation["warnings"]:
        print(f"Warning: {warning}")

    runs_df, summary = simulator.simulate_tournament_many(
        teams,
        n_tournaments=args.n_tournaments,
    )

    print("World Cup 2026 sample format simulation complete")
    print(f"Tournaments simulated: {summary['n_tournaments']}")
    print(f"Most common champion: {summary['most_common_champion']}")
    _print_top_probabilities(
        "Champion probabilities top 20:",
        summary["champion_probabilities"],
    )
    _print_top_probabilities(
        "Final appearance probabilities top 20:",
        summary["final_appearance_probabilities"],
    )
    _print_top_probabilities(
        "Semifinal probabilities top 20:",
        summary["semifinal_appearance_probabilities"],
    )
    print(f"Disclaimer: {summary['disclaimer']}")

    if args.save_results:
        runs_path, summary_path = _save_outputs(runs_df, summary)
        print(f"Tournament runs file: {runs_path}")
        print(f"Tournament summary file: {summary_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
