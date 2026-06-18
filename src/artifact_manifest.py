"""Minimal artifact manifest with hashes and cutoff-consistency checks."""

from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd


MANIFEST_SCHEMA_VERSION = "wc2026_p0_manifest_v1"
DATE_CANDIDATES = ("match_date", "ranking_date", "last_updated", "wc2026_live_last_updated")


def generate_artifact_manifest(
    project_root: Path,
    *,
    model_version: str,
    approved_for_production: bool = False,
) -> dict[str, Any]:
    paths = {
        "feature_store": project_root / "data/processed/v4/match_feature_store_asof.csv",
        "elo": project_root / "data/processed/v4/team_dynamic_elo_asof.csv",
        "form": project_root / "data/processed/v4/team_form_asof_features.csv",
        "ratings": project_root / "data/processed/ratings/team_model_ratings_v31.csv",
        "live_results": project_root / "data/processed/live/live_worldcup_open_results.csv",
        "metrics": project_root / "data/processed/v4/diagnostics/v4_1_weighted_softmax_metrics.csv",
        "weights": project_root / "data/processed/v4/diagnostics/v4_1_weighted_softmax_weights.csv",
    }
    artifacts = {name: artifact_record(path, project_root) for name, path in paths.items()}
    cutoffs = {
        name: record.get("data_as_of")
        for name, record in artifacts.items()
        if record.get("data_as_of")
    }
    consistency = validate_cutoff_consistency(cutoffs)
    data_as_of = max(cutoffs.values()) if cutoffs else None
    return {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "model_version": model_version,
        "created_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "data_as_of": data_as_of,
        "git_commit": _git_commit(project_root),
        "approved_for_production": bool(approved_for_production),
        "status": (
            "approved_for_production"
            if approved_for_production
            else "p0_guardrailed_not_formally_approved"
        ),
        "feature_store_path": artifacts["feature_store"]["path"],
        "feature_store_hash": artifacts["feature_store"].get("sha256"),
        "elo_path": artifacts["elo"]["path"],
        "elo_hash": artifacts["elo"].get("sha256"),
        "form_path": artifacts["form"]["path"],
        "form_hash": artifacts["form"].get("sha256"),
        "ratings_path": artifacts["ratings"]["path"],
        "ratings_hash": artifacts["ratings"].get("sha256"),
        "live_results_path": artifacts["live_results"]["path"],
        "live_results_hash": artifacts["live_results"].get("sha256"),
        "metrics_path": artifacts["metrics"]["path"],
        "artifacts": artifacts,
        "cutoff_validation": consistency,
    }


def artifact_record(path: Path, project_root: Path) -> dict[str, Any]:
    record = {
        "path": path.relative_to(project_root).as_posix(),
        "exists": path.exists(),
        "sha256": None,
        "bytes": None,
        "rows": None,
        "data_as_of": None,
    }
    if not path.exists() or path.stat().st_size == 0:
        return record
    record["sha256"] = sha256_file(path)
    record["bytes"] = path.stat().st_size
    if path.suffix.lower() == ".csv":
        frame = pd.read_csv(path, low_memory=False)
        record["rows"] = len(frame)
        record["data_as_of"] = _data_as_of(frame)
    return record


def validate_cutoff_consistency(cutoffs: dict[str, str]) -> dict[str, Any]:
    core = {key: cutoffs.get(key) for key in ("feature_store", "elo", "form")}
    present_core = {key: value for key, value in core.items() if value}
    unique_core = set(present_core.values())
    warnings: list[str] = []
    if len(unique_core) > 1:
        warnings.append("Core feature-store, Elo and form cutoffs are not identical.")
    live = cutoffs.get("live_results")
    feature = cutoffs.get("feature_store")
    if live and feature and pd.Timestamp(live) > pd.Timestamp(feature):
        warnings.append("Live results are newer than the published feature store.")
    return {
        "is_consistent": not warnings,
        "cutoffs": cutoffs,
        "warnings": warnings,
    }


def write_manifest(payload: dict[str, Any], output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return output_path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _data_as_of(frame: pd.DataFrame) -> str | None:
    values: list[pd.Timestamp] = []
    for column in DATE_CANDIDATES:
        if column not in frame.columns:
            continue
        dates = pd.to_datetime(frame[column], errors="coerce", utc=True).dropna()
        if not dates.empty:
            values.append(dates.max())
    if not values:
        return None
    return max(values).isoformat()


def _git_commit(project_root: Path) -> str | None:
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=project_root,
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return completed.stdout.strip() or None
