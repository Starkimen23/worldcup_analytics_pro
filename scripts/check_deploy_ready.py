"""Lightweight deployment readiness checks for the MVP."""

from __future__ import annotations

import importlib
import json
import os
import sys
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


CRITICAL_FILES = [
    "data/processed/ratings/team_model_ratings.csv",
    "data/scenarios/sample_world_cup_2026_48_teams.csv",
    "backend/api/main.py",
    "frontend/streamlit_app/app.py",
    "Dockerfile.backend",
    "Dockerfile.frontend",
    "docker-compose.yml",
]

IMPORT_CHECKS = {
    "FastAPI app": ("backend.api.main", "app"),
    "Streamlit config": ("frontend.streamlit_app.config", "get_api_base_url"),
    "PoissonGoalModel": ("src.models.poisson", "PoissonGoalModel"),
    "MonteCarloMatchSimulator": ("src.simulation.match_simulator", "MonteCarloMatchSimulator"),
    "WorldCup2026Simulator": ("src.simulation.world_cup_2026", "WorldCup2026Simulator"),
}


def check_deploy_readiness() -> dict[str, Any]:
    missing_files = [
        path
        for path in CRITICAL_FILES
        if not (PROJECT_ROOT / path).exists()
    ]
    import_errors = _check_imports()
    warnings = _collect_warnings()

    return {
        "deploy_ready": not missing_files and not import_errors,
        "missing_files": missing_files,
        "import_errors": import_errors,
        "warnings": warnings,
        "api_base_url_fallback": _api_base_url_fallback(),
    }


def _check_imports() -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    for label, (module_name, attribute_name) in IMPORT_CHECKS.items():
        try:
            module = importlib.import_module(module_name)
            getattr(module, attribute_name)
        except Exception as exc:  # pragma: no cover - surfaced in script output
            errors.append(
                {
                    "label": label,
                    "module": module_name,
                    "error": str(exc),
                }
            )
    return errors


def _api_base_url_fallback() -> str:
    from frontend.streamlit_app.config import get_api_base_url

    original = os.environ.pop("API_BASE_URL", None)
    try:
        return get_api_base_url()
    finally:
        if original is not None:
            os.environ["API_BASE_URL"] = original


def _collect_warnings() -> list[str]:
    warnings: list[str] = []
    env_example = PROJECT_ROOT / ".env.example"
    if env_example.exists() and ".env" in env_example.read_text(encoding="utf-8"):
        warnings.append("Never deploy with real secrets committed to .env files.")
    if not (PROJECT_ROOT / "data/processed/ratings/team_model_ratings.csv").exists():
        warnings.append("Model ratings are required for API predictions and rankings.")
    return warnings


def main() -> int:
    report = check_deploy_readiness()
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["deploy_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
