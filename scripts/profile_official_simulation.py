"""Profile official WC2026 simulation runtime."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.services.simulation_service import simulate_world_cup_2026_official  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--n-tournaments", type=int, default=1000)
    parser.add_argument("--n-match-simulations", type=int, default=1000)
    parser.add_argument("--batch-size", type=int, default=500)
    parser.add_argument("--backend", choices=["auto", "cpu", "gpu"], default="auto")
    parser.add_argument("--model-version", default="ensemble_v3")
    args = parser.parse_args()

    started = time.perf_counter()
    summary = simulate_world_cup_2026_official(
        n_tournaments=args.n_tournaments,
        n_match_simulations=args.n_match_simulations,
        random_seed=42,
        model_version=args.model_version,
        performance_backend=args.backend,
        batch_size=args.batch_size,
    )
    elapsed = time.perf_counter() - started
    runtime = summary.get("runtime_stats", {})
    report = {
        "n_tournaments": args.n_tournaments,
        "n_match_simulations": args.n_match_simulations,
        "batch_size": args.batch_size,
        "backend_requested": args.backend,
        "backend_used": runtime.get("performance_backend_used"),
        "gpu_available": runtime.get("gpu_available"),
        "gpu_name": runtime.get("gpu_name"),
        "elapsed_seconds": round(elapsed, 4),
        "runtime_elapsed_seconds": runtime.get("elapsed_seconds"),
        "tournaments_per_second": runtime.get("tournaments_per_second"),
        "average_seconds_per_tournament": runtime.get("average_seconds_per_tournament"),
        "group_stage_seconds": runtime.get("group_stage_seconds"),
        "bracket_seconds": runtime.get("bracket_seconds"),
        "most_common_champion": summary.get("most_common_champion"),
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
