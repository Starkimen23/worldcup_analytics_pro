"""Health-check routes."""

import hashlib
import json
from datetime import datetime, timezone
import os
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import APIRouter

from backend.services.runtime_artifact_loader import load_runtime_manifest_if_available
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
    return {
        "status": "ok" if _required_artifacts_available(artifacts) else "degraded",
        "project": PROJECT_NAME,
        "version": APP_VERSION,
        "environment": os.getenv("APP_ENV", "development"),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "latest_processed_match_date": matches.get("latest_date"),
        "processed_match_count": matches.get("rows"),
        "latest_elo_date": dynamic_elo.get("latest_date"),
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
    artifacts = dict(manifest.get("sources") or {})
    artifacts["runtime_state"] = dict(manifest.get("runtime_state") or {})
    return {
        "status": "ok" if manifest.get("runtime_state", {}).get("sha256") else "degraded",
        "project": PROJECT_NAME,
        "version": APP_VERSION,
        "environment": os.getenv("APP_ENV", "development"),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "latest_processed_match_date": manifest.get("latest_processed_match_date"),
        "processed_match_count": manifest.get("processed_match_count"),
        "latest_elo_date": manifest.get("latest_elo_date"),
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
    required = (
        "international_matches",
        "team_dynamic_elo_asof",
        "match_feature_store_asof",
        "daily_pipeline_report",
    )
    return all(bool(artifacts[name].get("exists")) for name in required)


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
