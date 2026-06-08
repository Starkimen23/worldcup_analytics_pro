"""Benchmark CPU/GPU Poisson scoreline simulation."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.simulation.gpu_poisson import detect_gpu_backend, simulate_many_poisson_matches_gpu  # noqa: E402


def run_benchmark(n_matches: int, n_simulations: int, backend: str) -> dict:
    lambdas_a = [1.15 + (index % 7) * 0.08 for index in range(n_matches)]
    lambdas_b = [1.05 + (index % 5) * 0.07 for index in range(n_matches)]
    started = time.perf_counter()
    results = simulate_many_poisson_matches_gpu(
        lambdas_a,
        lambdas_b,
        n_simulations=n_simulations,
        random_seed=42,
        backend=backend,
    )
    elapsed = time.perf_counter() - started
    simulations_total = n_matches * n_simulations
    return {
        "backend_requested": backend,
        "backend_used": results[0]["backend_used"] if results else None,
        "elapsed_seconds": round(elapsed, 4),
        "matches": n_matches,
        "simulations_per_match": n_simulations,
        "total_scoreline_draws": simulations_total,
        "scoreline_draws_per_second": round(simulations_total / elapsed, 2) if elapsed else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--n-matches", type=int, default=72)
    parser.add_argument("--n-simulations", type=int, default=10000)
    parser.add_argument("--backend", choices=["auto", "cpu", "gpu", "both"], default="auto")
    args = parser.parse_args()

    runtime = detect_gpu_backend()
    if args.backend == "both":
        cpu = run_benchmark(args.n_matches, args.n_simulations, "cpu")
        selected = run_benchmark(args.n_matches, args.n_simulations, "auto")
        selected["speedup_vs_cpu"] = round(cpu["elapsed_seconds"] / selected["elapsed_seconds"], 3) if selected["elapsed_seconds"] else None
        report = {"runtime": runtime, "cpu": cpu, "auto": selected}
    else:
        report = {"runtime": runtime, "benchmark": run_benchmark(args.n_matches, args.n_simulations, args.backend)}
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
