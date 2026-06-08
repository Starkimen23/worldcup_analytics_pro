"""System/runtime routes."""

from __future__ import annotations

import os
import platform
import sys
from typing import Any

from fastapi import APIRouter

from src.simulation.gpu_poisson import detect_gpu_backend

router = APIRouter(tags=["system"])


@router.get("/system/runtime")
def system_runtime() -> dict[str, Any]:
    """Return local runtime capabilities for the React simulator UI."""
    gpu = detect_gpu_backend()
    return {
        "cpu_logical_cores": os.cpu_count(),
        "cpu_physical_cores": _physical_cores_best_effort(),
        "gpu_available": gpu["gpu_available"],
        "gpu_name": gpu.get("gpu_name"),
        "cuda_available": gpu["cuda_available"],
        "cupy_available": gpu["cupy_available"],
        "torch_cuda_available": gpu["torch_cuda_available"],
        "nvidia_smi_available": gpu["nvidia_smi_available"],
        "recommended_backend": gpu["recommended_backend"],
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
    }


def _physical_cores_best_effort() -> int | None:
    try:
        import psutil  # type: ignore

        return psutil.cpu_count(logical=False)
    except Exception:
        return None
