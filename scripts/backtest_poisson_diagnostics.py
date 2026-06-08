"""Generate Poisson backtesting diagnostics and naive baseline comparison."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.backtesting.baselines import run_naive_ranking_backtest  # noqa: E402
from src.backtesting.diagnostics import (  # noqa: E402
    build_backtest_diagnostics_report,
    compare_model_vs_baseline,
    summarize_accuracy_by_confidence,
    summarize_accuracy_by_tournament,
    summarize_accuracy_by_year,
    summarize_prediction_distribution,
    summarize_result_distribution,
    summarize_skipped_matches,
)
from src.backtesting.poisson_backtest import run_poisson_backtest  # noqa: E402
from src.canonical import CANONICAL_DATA_DIR  # noqa: E402
from src.config import DEFAULT_ENCODING  # noqa: E402
from src.paths import REPORTS_DIR  # noqa: E402
from src.ratings import RATINGS_DATA_DIR  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate Poisson diagnostics and naive ranking baseline comparison."
    )
    parser.add_argument("--min-year", type=int, default=None)
    parser.add_argument("--max-year", type=int, default=None)
    parser.add_argument("--draw-threshold", type=float, default=3.0)
    return parser.parse_args()


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding=DEFAULT_ENCODING,
    )


def _top_skip_reasons(skipped_matches: pd.DataFrame) -> pd.Series:
    if skipped_matches.empty:
        return pd.Series(dtype="int64")

    return skipped_matches["skip_reason"].value_counts().head(10)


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
    poisson_results, poisson_summary = run_poisson_backtest(
        matches,
        ratings,
        min_year=args.min_year,
        max_year=args.max_year,
    )
    baseline_results, baseline_summary = run_naive_ranking_backtest(
        matches,
        ratings,
        min_year=args.min_year,
        max_year=args.max_year,
        draw_threshold=args.draw_threshold,
    )
    comparison = compare_model_vs_baseline(poisson_summary, baseline_summary)
    diagnostics_report = build_backtest_diagnostics_report(
        poisson_results,
        poisson_summary,
        baseline_results,
        baseline_summary,
    )

    output_dir = REPORTS_DIR / "backtesting"
    output_dir.mkdir(parents=True, exist_ok=True)

    paths = {
        "diagnostics_summary": output_dir / "poisson_diagnostics_summary.json",
        "accuracy_by_year": output_dir / "poisson_accuracy_by_year.csv",
        "accuracy_by_tournament": output_dir / "poisson_accuracy_by_tournament.csv",
        "accuracy_by_confidence": output_dir / "poisson_accuracy_by_confidence.csv",
        "result_distribution": output_dir / "poisson_result_distribution.json",
        "prediction_distribution": output_dir / "poisson_prediction_distribution.json",
        "skipped_matches": output_dir / "poisson_skipped_matches.csv",
        "naive_baseline_results": output_dir / "naive_baseline_results.csv",
        "model_vs_baseline": output_dir / "model_vs_baseline_comparison.json",
    }

    _write_json(paths["diagnostics_summary"], diagnostics_report)
    summarize_accuracy_by_year(poisson_results).to_csv(
        paths["accuracy_by_year"],
        index=False,
        encoding=DEFAULT_ENCODING,
    )
    summarize_accuracy_by_tournament(poisson_results).to_csv(
        paths["accuracy_by_tournament"],
        index=False,
        encoding=DEFAULT_ENCODING,
    )
    summarize_accuracy_by_confidence(poisson_results).to_csv(
        paths["accuracy_by_confidence"],
        index=False,
        encoding=DEFAULT_ENCODING,
    )
    _write_json(paths["result_distribution"], summarize_result_distribution(poisson_results))
    _write_json(
        paths["prediction_distribution"],
        summarize_prediction_distribution(poisson_results),
    )
    skipped_matches = summarize_skipped_matches(poisson_results)
    skipped_matches.to_csv(
        paths["skipped_matches"],
        index=False,
        encoding=DEFAULT_ENCODING,
    )
    baseline_results.to_csv(
        paths["naive_baseline_results"],
        index=False,
        encoding=DEFAULT_ENCODING,
    )
    _write_json(paths["model_vs_baseline"], comparison)

    print("Poisson diagnostics complete")
    print(f"Poisson accuracy: {poisson_summary['accuracy']}")
    print(f"Naive baseline accuracy: {baseline_summary['accuracy']}")
    print(f"Accuracy lift: {comparison['accuracy_lift']}")
    print(f"Poisson log loss: {poisson_summary['log_loss']}")
    print(f"Poisson Brier score: {poisson_summary['brier_score']}")
    print(f"Evaluated matches: {poisson_summary['evaluated_matches']}")
    print(f"Skipped matches: {poisson_summary['skipped_matches']}")
    print("Accuracy by confidence bucket:")
    accuracy_by_confidence = summarize_accuracy_by_confidence(poisson_results)
    if accuracy_by_confidence.empty:
        print("  None")
    else:
        print(accuracy_by_confidence.to_string(index=False))

    print("Actual result distribution:")
    print(json.dumps(summarize_result_distribution(poisson_results), indent=2))
    print("Predicted result distribution:")
    print(json.dumps(summarize_prediction_distribution(poisson_results), indent=2))
    print("Top skipped match reasons:")
    top_reasons = _top_skip_reasons(skipped_matches)
    if top_reasons.empty:
        print("  None")
    else:
        print(top_reasons.to_string())

    print("Output files:")
    for path in paths.values():
        print(f"  {path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
