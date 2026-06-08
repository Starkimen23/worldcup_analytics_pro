"""Run historical backtesting for the Poisson goal baseline."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.backtesting.poisson_backtest import run_poisson_backtest  # noqa: E402
from src.config import DEFAULT_ENCODING  # noqa: E402
from src.canonical import CANONICAL_DATA_DIR  # noqa: E402
from src.paths import REPORTS_DIR  # noqa: E402
from src.ratings import RATINGS_DATA_DIR  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Backtest the Poisson baseline on historical men's World Cup matches."
    )
    parser.add_argument("--min-year", type=int, default=None)
    parser.add_argument("--max-year", type=int, default=None)
    parser.add_argument("--exclude-draws", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    matches_path = CANONICAL_DATA_DIR / "fact_matches.csv"
    ratings_path = RATINGS_DATA_DIR / "team_model_ratings.csv"

    if not matches_path.exists():
        raise FileNotFoundError(
            "Canonical fact_matches.csv not found. Run scripts/build_canonical_tables.py first."
        )
    if not ratings_path.exists():
        raise FileNotFoundError(
            "team_model_ratings.csv not found. Run scripts/build_model_team_ratings.py first."
        )

    matches = pd.read_csv(matches_path, encoding=DEFAULT_ENCODING)
    ratings = pd.read_csv(ratings_path, encoding=DEFAULT_ENCODING)
    results, summary = run_poisson_backtest(
        matches,
        ratings,
        min_year=args.min_year,
        max_year=args.max_year,
        exclude_draws=args.exclude_draws,
    )

    output_dir = REPORTS_DIR / "backtesting"
    output_dir.mkdir(parents=True, exist_ok=True)
    results_path = output_dir / "poisson_backtest_results.csv"
    summary_path = output_dir / "poisson_backtest_summary.json"

    results.to_csv(results_path, index=False, encoding=DEFAULT_ENCODING)
    summary_path.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False),
        encoding=DEFAULT_ENCODING,
    )

    print("Poisson backtest complete")
    print(f"Total matches: {summary['total_matches']}")
    print(f"Evaluated matches: {summary['evaluated_matches']}")
    print(f"Skipped matches: {summary['skipped_matches']}")
    print(f"Accuracy: {summary['accuracy']}")
    print(f"Brier score: {summary['brier_score']}")
    print(f"Log loss: {summary['log_loss']}")
    print(f"Average total expected goals: {summary['average_total_expected_goals']}")
    print(f"Results file: {results_path}")
    print(f"Summary file: {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
