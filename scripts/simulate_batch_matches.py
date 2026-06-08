"""Simulate multiple match fixtures from a scenario CSV."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DEFAULT_ENCODING  # noqa: E402
from src.models.poisson import PoissonGoalModel  # noqa: E402
from src.paths import SCENARIOS_DATA_DIR  # noqa: E402
from src.ratings import RATINGS_DATA_DIR  # noqa: E402
from src.simulation.batch_simulator import (  # noqa: E402
    load_fixtures,
    save_batch_simulation_outputs,
    simulate_batch_fixtures,
    summarize_batch_simulations,
    validate_fixtures,
)
from src.simulation.match_simulator import MonteCarloMatchSimulator  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Simulate a batch of individual match fixtures."
    )
    parser.add_argument(
        "--fixtures-path",
        type=Path,
        default=SCENARIOS_DATA_DIR / "sample_fixtures.csv",
    )
    parser.add_argument("--n-simulations", type=int, default=10000)
    parser.add_argument("--random-seed", type=int, default=42)
    parser.add_argument("--output-prefix", default="sample_batch_simulation")
    return parser.parse_args()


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

    fixtures = load_fixtures(args.fixtures_path)
    validation = validate_fixtures(fixtures)
    if not validation["is_valid"]:
        raise ValueError(
            "Invalid fixtures file. Missing columns: "
            + ", ".join(validation["missing_columns"])
        )

    for warning in validation["warnings"]:
        print(f"Warning: {warning}")

    results = simulate_batch_fixtures(fixtures, simulator)
    summary = summarize_batch_simulations(results)
    output_paths = save_batch_simulation_outputs(
        results,
        summary,
        prefix=args.output_prefix,
    )

    print("Batch match simulation complete")
    print(f"Fixtures total: {summary['total_fixtures']}")
    print(f"Successful simulations: {summary['successful_simulations']}")
    print(f"Failed simulations: {summary['failed_simulations']}")
    print("Top matches by maximum probability:")
    successful = results[results["status"] == "success"].copy()
    if successful.empty:
        print("  None")
    else:
        successful["max_probability"] = successful[
            ["prob_team_a_win", "prob_draw", "prob_team_b_win"]
        ].max(axis=1)
        print(
            successful.sort_values("max_probability", ascending=False)[
                [
                    "match_id",
                    "team_a",
                    "team_b",
                    "max_probability",
                    "most_common_scoreline",
                ]
            ]
            .head(10)
            .to_string(index=False)
        )
    print(f"Results CSV: {output_paths['results_csv']}")
    print(f"Summary JSON: {output_paths['summary_json']}")
    print(
        "Disclaimer: Batch simulations are probabilistic estimates for individual "
        "matches and are not an official fixture list or tournament simulation."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
