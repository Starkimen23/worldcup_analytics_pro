"""Optional GPU-accelerated Poisson helpers with CPU fallback."""

from __future__ import annotations

import importlib.util
import platform
import subprocess
from collections import Counter
from functools import lru_cache
from typing import Any

import numpy as np

from src.simulation.vectorized_poisson import simulate_many_poisson_matches_numpy


@lru_cache(maxsize=1)
def detect_gpu_backend() -> dict[str, Any]:
    """Detect optional GPU libraries without requiring them."""
    cupy_available = importlib.util.find_spec("cupy") is not None
    torch_available = importlib.util.find_spec("torch") is not None
    torch_cuda_available = False
    if torch_available:
        try:
            import torch  # type: ignore

            torch_cuda_available = bool(torch.cuda.is_available())
        except Exception:
            torch_cuda_available = False

    nvidia = _detect_nvidia_smi()
    gpu_available = bool(cupy_available or torch_cuda_available or nvidia.get("cuda_available"))
    if cupy_available:
        recommended = "gpu_cupy"
    elif torch_cuda_available:
        recommended = "gpu_torch"
    else:
        recommended = "cpu_numpy"
    return {
        "cupy_available": cupy_available,
        "torch_cuda_available": torch_cuda_available,
        "nvidia_smi_available": bool(nvidia.get("nvidia_smi_available")),
        "gpu_name": nvidia.get("gpu_name"),
        "cuda_available": bool(cupy_available or torch_cuda_available or nvidia.get("cuda_available")),
        "gpu_available": gpu_available,
        "recommended_backend": recommended,
        "platform": platform.platform(),
    }


def simulate_poisson_match_gpu(
    lambda_a: float,
    lambda_b: float,
    n_simulations: int,
    random_seed: int | None = None,
    backend: str = "auto",
) -> dict[str, Any]:
    """Simulate one Poisson match with GPU when available, otherwise CPU."""
    return simulate_many_poisson_matches_gpu(
        [lambda_a],
        [lambda_b],
        n_simulations=n_simulations,
        random_seed=random_seed,
        backend=backend,
    )[0]


def simulate_many_poisson_matches_gpu(
    lambdas_a: list[float],
    lambdas_b: list[float],
    n_simulations: int,
    random_seed: int | None = None,
    backend: str = "auto",
    max_goals: int = 10,
) -> list[dict[str, Any]]:
    """Simulate many Poisson matches with CuPy/Torch CUDA if installed."""
    requested = backend
    detected = detect_gpu_backend()
    if backend == "cpu":
        results = simulate_many_poisson_matches_numpy(
            lambdas_a,
            lambdas_b,
            n_simulations=n_simulations,
            random_seed=random_seed,
            max_goals=max_goals,
        )
        return [_with_backend(result, requested, "cpu_numpy") for result in results]

    if backend in {"auto", "gpu"} and detected["cupy_available"]:
        try:
            return _simulate_many_with_cupy(
                lambdas_a,
                lambdas_b,
                n_simulations=n_simulations,
                random_seed=random_seed,
                max_goals=max_goals,
                requested=requested,
            )
        except Exception:
            if backend == "gpu":
                pass

    if backend in {"auto", "gpu"} and detected["torch_cuda_available"]:
        try:
            return _simulate_many_with_torch(
                lambdas_a,
                lambdas_b,
                n_simulations=n_simulations,
                random_seed=random_seed,
                max_goals=max_goals,
                requested=requested,
            )
        except Exception:
            if backend == "gpu":
                pass

    results = simulate_many_poisson_matches_numpy(
        lambdas_a,
        lambdas_b,
        n_simulations=n_simulations,
        random_seed=random_seed,
        max_goals=max_goals,
    )
    used = "cpu_numpy_fallback" if requested == "gpu" else "cpu_numpy"
    return [_with_backend(result, requested, used) for result in results]


def _simulate_many_with_cupy(
    lambdas_a: list[float],
    lambdas_b: list[float],
    n_simulations: int,
    random_seed: int | None,
    max_goals: int,
    requested: str,
) -> list[dict[str, Any]]:
    import cupy as cp  # type: ignore

    if random_seed is not None:
        cp.random.seed(random_seed)
    rates_a = cp.asarray(lambdas_a, dtype=cp.float32).reshape(-1, 1)
    rates_b = cp.asarray(lambdas_b, dtype=cp.float32).reshape(-1, 1)
    goals_a = cp.clip(cp.random.poisson(rates_a, size=(len(lambdas_a), n_simulations)), 0, max_goals)
    goals_b = cp.clip(cp.random.poisson(rates_b, size=(len(lambdas_b), n_simulations)), 0, max_goals)
    return _summarize_goal_arrays(
        cp.asnumpy(goals_a),
        cp.asnumpy(goals_b),
        requested=requested,
        backend_used="gpu_cupy",
    )


def _simulate_many_with_torch(
    lambdas_a: list[float],
    lambdas_b: list[float],
    n_simulations: int,
    random_seed: int | None,
    max_goals: int,
    requested: str,
) -> list[dict[str, Any]]:
    import torch  # type: ignore

    if random_seed is not None:
        torch.manual_seed(random_seed)
        torch.cuda.manual_seed_all(random_seed)
    device = torch.device("cuda")
    rates_a = torch.tensor(lambdas_a, dtype=torch.float32, device=device).reshape(-1, 1).expand(-1, n_simulations)
    rates_b = torch.tensor(lambdas_b, dtype=torch.float32, device=device).reshape(-1, 1).expand(-1, n_simulations)
    goals_a = torch.poisson(rates_a).clamp(0, max_goals).cpu().numpy()
    goals_b = torch.poisson(rates_b).clamp(0, max_goals).cpu().numpy()
    return _summarize_goal_arrays(
        goals_a,
        goals_b,
        requested=requested,
        backend_used="gpu_torch",
    )


def _summarize_goal_arrays(
    goals_a: np.ndarray,
    goals_b: np.ndarray,
    requested: str,
    backend_used: str,
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for index in range(goals_a.shape[0]):
        row_a = goals_a[index]
        row_b = goals_b[index]
        counter = Counter(f"{int(a)}-{int(b)}" for a, b in zip(row_a, row_b, strict=False))
        total = float(len(row_a))
        distribution = {
            scoreline: round(count / total, 6)
            for scoreline, count in counter.most_common()
        }
        results.append(
            _with_backend(
                {
                    "team_a_win_probability": round(float(np.mean(row_a > row_b)), 6),
                    "draw_probability": round(float(np.mean(row_a == row_b)), 6),
                    "team_b_win_probability": round(float(np.mean(row_a < row_b)), 6),
                    "average_goals_team_a": round(float(np.mean(row_a)), 6),
                    "average_goals_team_b": round(float(np.mean(row_b)), 6),
                    "scoreline_distribution": distribution,
                },
                requested,
                backend_used,
            )
        )
    return results


def _with_backend(result: dict[str, Any], requested: str, used: str) -> dict[str, Any]:
    payload = dict(result)
    payload["performance_backend_requested"] = requested
    payload["backend_used"] = used
    return payload


def _detect_nvidia_smi() -> dict[str, Any]:
    try:
        completed = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name",
                "--format=csv,noheader",
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=3,
        )
    except Exception:
        return {"nvidia_smi_available": False, "cuda_available": False, "gpu_name": None}
    if completed.returncode != 0:
        return {"nvidia_smi_available": False, "cuda_available": False, "gpu_name": None}
    names = [line.strip() for line in completed.stdout.splitlines() if line.strip()]
    return {
        "nvidia_smi_available": True,
        "cuda_available": bool(names),
        "gpu_name": names[0] if names else None,
    }
