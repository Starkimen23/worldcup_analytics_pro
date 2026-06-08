"""Benchmark the fast analytical WC2026 simulator."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.simulation.world_cup_2026_fast import simulate_official_world_cup_monte_carlo_fast  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--n-tournaments", type=int, default=10000)
    parser.add_argument("--sampling-mode", choices=["monte_carlo", "favorite", "most_likely", "expected_score"], default="monte_carlo")
    parser.add_argument("--batch-size", type=int, default=1000)
    parser.add_argument("--model-version", default="ensemble_v3")
    args = parser.parse_args()

    summary = simulate_official_world_cup_monte_carlo_fast(
        n_tournaments=args.n_tournaments,
        model_version=args.model_version,
        random_seed=42,
        sampling_mode=args.sampling_mode,
        batch_size=args.batch_size,
    )
    runtime = summary["runtime_stats"]
    report = {
        "engine": runtime["engine"],
        "sampling_mode": runtime["sampling_mode"],
        "n_tournaments": runtime["n_tournaments"],
        "elapsed_seconds": runtime["elapsed_seconds"],
        "tournaments_per_second": runtime["tournaments_per_second"],
        "cache_size": runtime["cache_size"],
        "most_common_champion": summary["most_common_champion"],
        "top_10_champion_probabilities": dict(list(summary["champion_probabilities"].items())[:10]),
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
