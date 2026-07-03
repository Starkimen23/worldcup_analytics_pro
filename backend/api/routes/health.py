"""Health-check routes."""

import hashlib
import json
from datetime import datetime, timezone
import os
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import APIRouter

from backend.services.runtime_artifact_loader import (
    display_runtime_path,
    load_runtime_manifest_if_available,
    runtime_manifest_path,
    runtime_state_path,
    should_download_from_r2,
)
from src.config import APP_VERSION, PROJECT_NAME
from src.paths import PROCESSED_DATA_DIR
from src.prediction_modes import (
    CANONICAL_MATCH_1X2_MODEL_VERSION,
    CANONICAL_SCORELINE_MODEL_VERSION,
    CANONICAL_TOURNAMENT_MODEL_VERSION,
    TOURNAMENT_ENGINE_VERSION,
)

router = APIRouter(tags=["health"])

V4_DATA_DIR = PROCESSED_DATA_DIR / "v4"
V4_DIAGNOSTICS_DIR = V4_DATA_DIR / "diagnostics"
LIVE_DATA_DIR = PROCESSED_DATA_DIR / "live"

MATCHES_PATH = V4_DATA_DIR / "international_matches_clean.csv"
DYNAMIC_ELO_PATH = V4_DATA_DIR / "team_dynamic_elo_asof.csv"
CURRENT_ELO_PATH = V4_DATA_DIR / "team_current_elo.csv"
TEAM_FORM_PATH = V4_DATA_DIR / "team_form_asof_features.csv"
FEATURE_STORE_PATH = V4_DATA_DIR / "match_feature_store_asof.csv"
DAILY_REPORT_PATH = V4_DIAGNOSTICS_DIR / "daily_pipeline_report.json"
LIVE_RESULTS_PATH = LIVE_DATA_DIR / "live_worldcup_open_results.csv"
LIVE_RESULTS_CANDIDATE_PATHS = (
    LIVE_RESULTS_PATH,
    LIVE_DATA_DIR / "live_matches.csv",
    LIVE_DATA_DIR / "live_worldcup_matchdays.csv",
)


@router.get("/health")
def health_check() -> dict:
    """Return backend health and engine availability."""
    return {
        "status": "ok",
        "project": PROJECT_NAME,
        "version": APP_VERSION,
        "engine": "available",
        "environment": os.getenv("APP_ENV", "development"),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/health/data-version")
def data_version() -> dict[str, Any]:
    """Return data artifact versions currently visible to FastAPI."""
    manifest = load_runtime_manifest_if_available()
    if manifest:
        return _data_version_from_runtime_manifest(manifest)

    report = _read_json(DAILY_REPORT_PATH)
    promotion = report.get("promotion", {}) if isinstance(report, dict) else {}
    artifacts = {
        "international_matches": _csv_artifact(MATCHES_PATH, date_column="match_date", include_hash=False),
        "team_dynamic_elo_asof": _csv_artifact(DYNAMIC_ELO_PATH, date_column="match_date", include_hash=False),
        "team_current_elo": _csv_artifact(CURRENT_ELO_PATH, date_column=None, include_hash=True),
        "team_form_asof_features": _csv_artifact(TEAM_FORM_PATH, date_column="match_date", include_hash=False),
        "match_feature_store_asof": _csv_artifact(FEATURE_STORE_PATH, date_column="match_date", include_hash=True),
        "live_worldcup_open_results": _csv_artifact(LIVE_RESULTS_PATH, date_column="match_date", include_hash=False),
        "daily_pipeline_report": _json_artifact(DAILY_REPORT_PATH),
    }
    feature_store = artifacts["match_feature_store_asof"]
    matches = artifacts["international_matches"]
    dynamic_elo = artifacts["team_dynamic_elo_asof"]
    missing_required = _missing_required_artifacts(artifacts)
    model_ready = not missing_required
    return {
        "status": "ok" if model_ready else "degraded",
        "backend_alive": True,
        "model_ready": model_ready,
        "simulation_ready": model_ready,
        "missing_required_artifacts": missing_required,
        "data_source": "local",
        "project": PROJECT_NAME,
        "version": APP_VERSION,
        "environment": os.getenv("APP_ENV", "development"),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "latest_processed_match_date": matches.get("latest_date"),
        "processed_match_count": matches.get("rows"),
        "latest_elo_date": dynamic_elo.get("latest_date"),
        "latest_live_results_date": _latest_live_results_date(artifacts["live_worldcup_open_results"].get("latest_date")),
        "feature_store_hash": feature_store.get("sha256"),
        "daily_report_timestamp": artifacts["daily_pipeline_report"].get("modified_at"),
        "active_model": CANONICAL_MATCH_1X2_MODEL_VERSION,
        "active_models": {
            "match_1x2": CANONICAL_MATCH_1X2_MODEL_VERSION,
            "scoreline": CANONICAL_SCORELINE_MODEL_VERSION,
            "tournament": CANONICAL_TOURNAMENT_MODEL_VERSION,
            "tournament_engine": TOURNAMENT_ENGINE_VERSION,
        },
        "candidate_generated": bool(promotion.get("candidate_generated")),
        "production_model_changed": bool(promotion.get("production_model_changed")),
        "promotion_recommendation": promotion.get("promotion_recommendation"),
        "artifacts": artifacts,
    }


def _data_version_from_runtime_manifest(manifest: dict[str, Any]) -> dict[str, Any]:
    report = _read_json(DAILY_REPORT_PATH)
    promotion = report.get("promotion", {}) if isinstance(report, dict) else {}
    artifacts = _runtime_artifacts_with_local_presence(manifest)
    missing_required = _missing_required_runtime_artifacts(manifest)
    model_ready = not missing_required
    return {
        "status": "ok" if model_ready else "degraded",
        "backend_alive": True,
        "model_ready": model_ready,
        "simulation_ready": model_ready,
        "missing_required_artifacts": missing_required,
        "data_source": _runtime_data_source(),
        "project": PROJECT_NAME,
        "version": APP_VERSION,
        "environment": os.getenv("APP_ENV", "development"),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "latest_processed_match_date": manifest.get("latest_processed_match_date"),
        "processed_match_count": manifest.get("processed_match_count"),
        "latest_elo_date": manifest.get("latest_elo_date"),
        "latest_live_results_date": _latest_live_results_date(
            (artifacts.get("live_worldcup_open_results") or {}).get("latest_date")
        ),
        "feature_store_hash": manifest.get("feature_store_hash"),
        "daily_report_timestamp": _modified_at(DAILY_REPORT_PATH),
        "active_model": CANONICAL_MATCH_1X2_MODEL_VERSION,
        "active_models": {
            "match_1x2": CANONICAL_MATCH_1X2_MODEL_VERSION,
            "scoreline": CANONICAL_SCORELINE_MODEL_VERSION,
            "tournament": CANONICAL_TOURNAMENT_MODEL_VERSION,
            "tournament_engine": TOURNAMENT_ENGINE_VERSION,
        },
        "candidate_generated": bool(promotion.get("candidate_generated")),
        "production_model_changed": bool(promotion.get("production_model_changed")),
        "promotion_recommendation": promotion.get("promotion_recommendation"),
        "runtime_artifact_content_version": manifest.get("content_version"),
        "artifact_storage": "runtime_manifest",
        "artifacts": artifacts,
    }


def _required_artifacts_available(artifacts: dict[str, dict[str, Any]]) -> bool:
    return not _missing_required_artifacts(artifacts)


def _missing_required_artifacts(artifacts: dict[str, dict[str, Any]]) -> list[str]:
    required = (
        "international_matches",
        "team_dynamic_elo_asof",
        "match_feature_store_asof",
        "daily_pipeline_report",
    )
    return [name for name in required if not bool(artifacts[name].get("exists"))]


def _missing_required_runtime_artifacts(manifest: dict[str, Any]) -> list[str]:
    missing: list[str] = []
    state_path = runtime_state_path()
    manifest_path = runtime_manifest_path()
    if not state_path.exists() or state_path.stat().st_size == 0:
        missing.append(display_runtime_path(state_path))
    if not manifest_path.exists() or manifest_path.stat().st_size == 0:
        missing.append(display_runtime_path(manifest_path))
    runtime_state = manifest.get("runtime_state") or {}
    if not runtime_state.get("sha256"):
        missing.append("runtime_state.sha256")
    if not manifest.get("models", {}).get(CANONICAL_MATCH_1X2_MODEL_VERSION):
        missing.append(f"model:{CANONICAL_MATCH_1X2_MODEL_VERSION}")
    return sorted(set(missing))


def _runtime_data_source() -> str:
    state_path = runtime_state_path()
    try:
        relative = state_path.resolve().relative_to(PROCESSED_DATA_DIR.parent)
    except ValueError:
        relative = state_path
    if str(relative).replace("\\", "/").startswith("runtime/"):
        return "r2" if should_download_from_r2() else "local"
    return "local"


def _runtime_artifacts_with_local_presence(manifest: dict[str, Any]) -> dict[str, dict[str, Any]]:
    artifacts = {name: dict(value) for name, value in (manifest.get("sources") or {}).items()}
    artifacts["runtime_state"] = dict(manifest.get("runtime_state") or {})
    for artifact in artifacts.values():
        path_value = artifact.get("path")
        if path_value:
            artifact["local_exists"] = Path(path_value).exists()
    artifacts["runtime_state"]["local_exists"] = runtime_state_path().exists()
    return artifacts


def _csv_artifact(path: Path, *, date_column: str | None, include_hash: bool) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "path": _display_path(path),
        "exists": path.exists(),
        "rows": None,
        "latest_date": None,
        "modified_at": _modified_at(path),
    }
    if not path.exists() or path.stat().st_size == 0:
        if include_hash:
            payload["sha256"] = None
        return payload
    try:
        usecols = [date_column] if date_column else None
        frame = pd.read_csv(path, usecols=usecols, low_memory=False)
    except Exception as error:
        payload["error"] = f"{type(error).__name__}: {error}"
        if include_hash:
            payload["sha256"] = _sha256(path)
        return payload
    payload["rows"] = int(len(frame))
    if date_column and date_column in frame.columns:
        payload["latest_date"] = _latest_date(frame[date_column])
    if include_hash:
        payload["sha256"] = _sha256(path)
    return payload


def _json_artifact(path: Path) -> dict[str, Any]:
    payload = {
        "path": _display_path(path),
        "exists": path.exists(),
        "modified_at": _modified_at(path),
        "sha256": _sha256(path) if path.exists() else None,
    }
    return payload


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists() or path.stat().st_size == 0:
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _latest_date(values: pd.Series) -> str | None:
    dates = pd.to_datetime(values, errors="coerce")
    if dates.dropna().empty:
        return None
    return dates.max().date().isoformat()


def _latest_live_results_date(fallback: str | None = None) -> str | None:
    dates = [pd.Timestamp(fallback)] if fallback else []
    for path in LIVE_RESULTS_CANDIDATE_PATHS:
        if not path.exists() or path.stat().st_size == 0:
            continue
        try:
            frame = pd.read_csv(path, low_memory=False)
        except Exception:
            continue
        column = next((name for name in ("match_date", "date", "fixture_date") if name in frame.columns), None)
        if not column:
            continue
        parsed = pd.to_datetime(frame[column], errors="coerce").dropna()
        if not parsed.empty:
            dates.append(parsed.max())
    if not dates:
        return None
    return max(dates).date().isoformat()


def _modified_at(path: Path) -> str | None:
    if not path.exists():
        return None
    return datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()


def _sha256(path: Path) -> str | None:
    if not path.exists() or path.is_dir():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _display_path(path: Path) -> str:
    return path.as_posix()
