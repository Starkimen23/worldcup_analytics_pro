"""Run official WC2026 group simulation from the command line."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.services.simulation_service import simulate_world_cup_2026_official  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--n-tournaments", type=int, default=100)
    parser.add_argument("--n-match-simulations", type=int, default=500)
    parser.add_argument("--random-seed", type=int, default=42)
    parser.add_argument("--model-version", default="ensemble_v3")
    args = parser.parse_args()

    summary = simulate_world_cup_2026_official(
        n_tournaments=args.n_tournaments,
        n_match_simulations=args.n_match_simulations,
        random_seed=args.random_seed,
        model_version=args.model_version,
    )
    print("Official WC2026 simulation complete")
    print(f"model_version: {summary.get('model_version')}")
    print(f"most_common_champion: {summary.get('most_common_champion')}")
    print("Champion probabilities top 20:")
    print(json.dumps(dict(list(summary["champion_probabilities"].items())[:20]), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
