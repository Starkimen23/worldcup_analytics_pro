"""Validate the sample World Cup 2026 format engine and scenario quality."""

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
from src.simulation.world_cup_2026_validation import (  # noqa: E402
    build_world_cup_2026_validation_report,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate the World Cup 2026 sample format engine."
    )
    parser.add_argument(
        "--tournament-path",
        type=Path,
        default=SCENARIOS_DATA_DIR / "sample_world_cup_2026_48_teams.csv",
    )
    parser.add_argument("--n-tournaments", type=int, default=100)
    parser.add_argument("--n-match-simulations", type=int, default=500)
    parser.add_argument("--random-seed", type=int, default=42)
    parser.add_argument("--save-report", action="store_true")
    return parser.parse_args()


def _load_ratings() -> pd.DataFrame:
    ratings_path = RATINGS_DATA_DIR / "team_model_ratings.csv"
    if not ratings_path.exists():
        raise FileNotFoundError(
            "team_model_ratings.csv not found. Run scripts/build_model_team_ratings.py first."
        )

    return pd.read_csv(ratings_path, encoding=DEFAULT_ENCODING)


def _save_report(report: dict) -> Path:
    output_dir = REPORTS_DIR / "simulations"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "world_cup_2026_validation_report.json"
    output_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding=DEFAULT_ENCODING,
    )
    return output_path


def _collect_messages(report: dict, message_type: str) -> list[str]:
    messages: list[str] = []
    for key, value in report.items():
        if isinstance(value, dict) and message_type in value:
            for message in value[message_type]:
                messages.append(f"{key}: {message}")
    return messages


def _print_validation_block(label: str, validation: dict | None) -> None:
    if validation is None:
        print(f"{label}: not run")
        return

    print(f"{label}: {validation['is_valid']}")
    if validation["errors"]:
        print("  Errors:")
        for error in validation["errors"][:5]:
            print(f"  - {error}")
    if validation["warnings"]:
        print("  Warnings:")
        for warning in validation["warnings"][:5]:
            print(f"  - {warning}")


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
    format_validation = simulator.validate_48_team_format(teams)
    if not format_validation["is_valid"]:
        raise ValueError(
            "Invalid 48-team scenario before simulation: "
            + json.dumps(format_validation, ensure_ascii=False)
        )

    tournament_result = simulator.simulate_tournament_once(teams)
    runs_df, summary = simulator.simulate_tournament_many(
        teams,
        n_tournaments=args.n_tournaments,
    )
    report = build_world_cup_2026_validation_report(
        teams,
        tournament_result,
        runs_df=runs_df,
        summary_dict=summary,
        ratings_df=ratings,
    )

    errors = _collect_messages(report, "errors")
    warnings = _collect_messages(report, "warnings")
    champion_probability_sum = report["phase_probability_validation"]["checks"][
        "phase_probability_sums"
    ]["champion_probabilities"]

    print("World Cup 2026 engine validation complete")
    print(f"overall_is_valid: {report['overall_is_valid']}")
    print(f"champion_probability_sum: {champion_probability_sum:.4f}")
    print("Main errors:")
    if errors:
        for error in errors[:10]:
            print(f"  - {error}")
    else:
        print("  None")
    print("Main warnings:")
    if warnings:
        for warning in warnings[:10]:
            print(f"  - {warning}")
    else:
        print("  None")

    _print_validation_block("Group stage validation", report["group_stage_validation"])
    _print_validation_block("Qualifiers validation", report["qualifiers_validation"])
    _print_validation_block("Knockout validation", report["knockout_validation"])
    _print_validation_block("Sample scenario quality", report["sample_scenario_quality"])

    if args.save_report:
        output_path = _save_report(report)
        print(f"Validation report file: {output_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
