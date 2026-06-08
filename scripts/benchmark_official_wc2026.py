"""Benchmark official WC2026 batched Monte Carlo simulation."""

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
    parser.add_argument("--n-tournaments", type=int, default=10000)
    parser.add_argument("--n-match-simulations", type=int, default=1000)
    parser.add_argument("--batch-size", type=int, default=500)
    parser.add_argument("--backend", choices=["auto", "cpu", "gpu"], default="auto")
    parser.add_argument("--model-version", default="ensemble_v3")
    args = parser.parse_args()

    summary = simulate_world_cup_2026_official(
        n_tournaments=args.n_tournaments,
        n_match_simulations=args.n_match_simulations,
        random_seed=42,
        model_version=args.model_version,
        performance_backend=args.backend,
        batch_size=args.batch_size,
    )
    report = {
        "model_version": summary.get("model_version"),
        "most_common_champion": summary.get("most_common_champion"),
        "runtime_stats": summary.get("runtime_stats"),
        "top_champion_probabilities": dict(list(summary.get("champion_probabilities", {}).items())[:10]),
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
