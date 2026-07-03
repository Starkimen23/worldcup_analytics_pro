"""Compact runtime artifacts for WC2026 serving.

The daily pipeline can build full CSV feature stores for audit and training,
then publish this compact gzip JSON for FastAPI inference. The payload keeps the
point-in-time team history required by v4/P3H without forcing the API process to
load the large source CSV files.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import math
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd

from src.paths import PROJECT_ROOT


SCHEMA_VERSION = "wc2026_v4_runtime_state_v1"
V4_DATA_DIR = PROJECT_ROOT / "data" / "processed" / "v4"
V4_DIAGNOSTICS_DIR = V4_DATA_DIR / "diagnostics"
LIVE_DATA_DIR = PROJECT_ROOT / "data" / "processed" / "live"
RATINGS_DIR = PROJECT_ROOT / "data" / "processed" / "ratings"
MODELS_DIR = PROJECT_ROOT / "models" / "goal_model"
RUNTIME_DIR = PROJECT_ROOT / "data" / "runtime" / "v4"
INFERENCE_STATE_PATH = V4_DATA_DIR / "inference_state_v4.json.gz"
INFERENCE_MANIFEST_PATH = V4_DATA_DIR / "inference_state_v4.manifest.json"
RUNTIME_STATE_PATH = INFERENCE_STATE_PATH
RUNTIME_MANIFEST_PATH = INFERENCE_MANIFEST_PATH

MATCHES_PATH = V4_DATA_DIR / "international_matches_clean.csv"
DYNAMIC_ELO_PATH = V4_DATA_DIR / "team_dynamic_elo_asof.csv"
CURRENT_ELO_PATH = V4_DATA_DIR / "team_current_elo.csv"
FEATURE_STORE_PATH = V4_DATA_DIR / "match_feature_store_asof.csv"
FORM_PATH = V4_DATA_DIR / "team_form_asof_features.csv"
LIVE_RESULTS_PATH = LIVE_DATA_DIR / "live_worldcup_open_results.csv"
CALIBRATION_STATE_PATH = LIVE_DATA_DIR / "wc2026_calibration_state.json"
RATINGS_PATH = RATINGS_DIR / "team_model_ratings_v31.csv"

MODEL_FILES_BY_VERSION = {
    "v4_trained_softmax_elo_form": {
        "model_name": "SoftmaxEloFormModel",
        "weights": V4_DIAGNOSTICS_DIR / "v4_trained_softmax_weights.csv",
        "metadata": V4_DIAGNOSTICS_DIR / "v4_trained_softmax_metrics.csv.metadata.json",
    },
    "v4_1_weighted_softmax_elo_form": {
        "model_name": "WeightedSoftmaxEloFormModel",
        "weights": V4_DIAGNOSTICS_DIR / "v4_1_weighted_softmax_weights.csv",
        "metadata": V4_DIAGNOSTICS_DIR / "v4_1_weighted_softmax_metrics.csv.metadata.json",
    },
}

FULL_ARTIFACT_PATHS = [
    MATCHES_PATH,
    DYNAMIC_ELO_PATH,
    CURRENT_ELO_PATH,
    FEATURE_STORE_PATH,
    FORM_PATH,
    V4_DATA_DIR / "fifa_rankings_asof.csv",
    V4_DATA_DIR / "team_squad_market_asof_features.csv",
    V4_DATA_DIR / "wc2026_context_features.csv",
    V4_DATA_DIR / "wc2026_venue_context.csv",
    LIVE_RESULTS_PATH,
    CALIBRATION_STATE_PATH,
    RATINGS_PATH,
    V4_DIAGNOSTICS_DIR / "dynamic_elo_update_summary.json",
    V4_DIAGNOSTICS_DIR / "match_features_update_summary.json",
    V4_DIAGNOSTICS_DIR / "daily_model_calibration_summary.json",
    V4_DIAGNOSTICS_DIR / "daily_pipeline_report.json",
    V4_DIAGNOSTICS_DIR / "daily_pipeline_report.md",
    V4_DIAGNOSTICS_DIR / "v4_1_weighted_softmax_acceptance.csv",
    V4_DIAGNOSTICS_DIR / "v4_1_weighted_softmax_class_metrics.csv",
    V4_DIAGNOSTICS_DIR / "v4_1_weighted_softmax_metrics.csv",
    V4_DIAGNOSTICS_DIR / "v4_1_weighted_softmax_metrics.csv.metadata.json",
    V4_DIAGNOSTICS_DIR / "v4_1_weighted_softmax_weights.csv",
    MODELS_DIR / "p3g_home_goals_xgb.pkl",
    MODELS_DIR / "p3g_away_goals_xgb.pkl",
    MODELS_DIR / "p3g_goal_model_metadata.json",
    MODELS_DIR / "p3h_goal_model_metadata.json",
]


def build_runtime_artifacts(
    *,
    matches_path: Path = MATCHES_PATH,
    dynamic_elo_path: Path = DYNAMIC_ELO_PATH,
    output_path: Path = RUNTIME_STATE_PATH,
    manifest_path: Path = RUNTIME_MANIFEST_PATH,
) -> dict[str, Any]:
    """Build the compact runtime state and manifest.

    Files are written only when their deterministic bytes change, so repeated
    runs over identical source data are idempotent at the filesystem level.
    """
    payload = build_runtime_payload(matches_path=matches_path, dynamic_elo_path=dynamic_elo_path)
    state_bytes = gzip_json_bytes(payload)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    wrote_state = write_if_changed(output_path, state_bytes)

    state_sha = hashlib.sha256(state_bytes).hexdigest()
    manifest = build_runtime_manifest(payload, output_path=output_path, state_sha256=state_sha, state_size=len(state_bytes))
    manifest_bytes = json_bytes(manifest)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    wrote_manifest = write_if_changed(manifest_path, manifest_bytes)

    return {
        "runtime_state_path": output_path.as_posix(),
        "runtime_manifest_path": manifest_path.as_posix(),
        "runtime_state_sha256": state_sha,
        "content_version": manifest["content_version"],
        "teams": len(payload["teams"]),
        "matches": payload["sources"]["international_matches"]["rows"],
        "wrote_runtime_state": wrote_state,
        "wrote_runtime_manifest": wrote_manifest,
    }


def build_runtime_payload(*, matches_path: Path, dynamic_elo_path: Path) -> dict[str, Any]:
    require_file(matches_path)
    require_file(dynamic_elo_path)
    matches = pd.read_csv(matches_path, low_memory=False)
    elo = pd.read_csv(dynamic_elo_path, low_memory=False)
    matches["match_date"] = pd.to_datetime(matches["match_date"], errors="coerce")
    elo["match_date"] = pd.to_datetime(elo["match_date"], errors="coerce")

    teams: dict[str, dict[str, Any]] = defaultdict(lambda: {"team_name": None, "events": []})
    latest_elo: dict[str, float] = defaultdict(lambda: 1500.0)

    elo_lookup: dict[tuple[str, str, str], dict[str, Any]] = {}
    for row in elo.to_dict("records"):
        if pd.isna(row.get("match_date")):
            continue
        key = (
            pd.to_datetime(row["match_date"]).strftime("%Y-%m-%d"),
            str(row["home_team"]),
            str(row["away_team"]),
        )
        elo_lookup[key] = row

    ordered = matches.dropna(subset=["match_date"]).sort_values(["match_date", "home_team", "away_team"])
    for row in ordered.to_dict("records"):
        if pd.isna(row.get("home_score")) or pd.isna(row.get("away_score")):
            continue
        date = pd.to_datetime(row["match_date"])
        date_key = date.strftime("%Y-%m-%d")
        home = str(row["home_team"])
        away = str(row["away_team"])
        home_key = norm_team(home)
        away_key = norm_team(away)

        elo_row = elo_lookup.get((date_key, home, away), {})
        home_pre = finite_float(elo_row.get("elo_pre_home"), latest_elo[home_key])
        away_pre = finite_float(elo_row.get("elo_pre_away"), latest_elo[away_key])
        home_post = finite_float(elo_row.get("elo_post_home"), home_pre)
        away_post = finite_float(elo_row.get("elo_post_away"), away_pre)
        home_score = int(row["home_score"])
        away_score = int(row["away_score"])
        importance = str(row.get("match_importance", "other"))
        source = str(row.get("source", ""))

        teams[home_key]["team_name"] = home
        teams[away_key]["team_name"] = away
        teams[home_key]["events"].append(
            team_event(
                date_key,
                goals_for=home_score,
                goals_against=away_score,
                opponent=away,
                opponent_elo=away_pre,
                importance=importance,
                elo_post=home_post,
                source=source,
            )
        )
        teams[away_key]["events"].append(
            team_event(
                date_key,
                goals_for=away_score,
                goals_against=home_score,
                opponent=home,
                opponent_elo=home_pre,
                importance=importance,
                elo_post=away_post,
                source=source,
            )
        )
        latest_elo[home_key] = home_post
        latest_elo[away_key] = away_post

    serializable_teams = {}
    for key in sorted(teams):
        events = sorted(teams[key]["events"], key=lambda event: event["date"])
        latest = events[-1] if events else None
        serializable_teams[key] = {
            "team_name": teams[key]["team_name"] or key,
            "latest_date": latest["date"] if latest else None,
            "latest_elo": latest["elo_post"] if latest else 1500.0,
            "events": events,
        }

    model_payloads = {}
    for model_version, paths in MODEL_FILES_BY_VERSION.items():
        weights_path = Path(paths["weights"])
        metadata_path = Path(paths["metadata"])
        if not weights_path.exists():
            continue
        weights = pd.read_csv(weights_path)
        metadata = read_json(metadata_path)
        model_payloads[model_version] = {
            "model_name": paths["model_name"],
            "weights": to_jsonable(weights.to_dict("records")),
            "metadata": to_jsonable(metadata),
            "artifacts": {
                "weights": file_artifact(weights_path),
                "metadata": file_artifact(metadata_path),
            },
        }

    source_artifacts = {
        "international_matches": csv_artifact(matches_path, date_column="match_date"),
        "team_dynamic_elo_asof": csv_artifact(dynamic_elo_path, date_column="match_date"),
        "team_current_elo": csv_artifact(CURRENT_ELO_PATH, date_column=None),
        "match_feature_store_asof": csv_artifact(FEATURE_STORE_PATH, date_column="match_date"),
        "team_form_asof_features": csv_artifact(FORM_PATH, date_column="match_date"),
        "live_worldcup_open_results": csv_artifact(LIVE_RESULTS_PATH, date_column="match_date"),
        "wc2026_calibration_state": file_artifact(CALIBRATION_STATE_PATH),
        "team_model_ratings_v31": csv_artifact(RATINGS_PATH, date_column=None),
    }
    source_fingerprint = {
        name: {
            "sha256": artifact.get("sha256"),
            "rows": artifact.get("rows"),
            "latest_date": artifact.get("latest_date"),
        }
        for name, artifact in source_artifacts.items()
    }
    model_fingerprint = {
        version: {
            name: artifact.get("sha256")
            for name, artifact in payload["artifacts"].items()
        }
        for version, payload in model_payloads.items()
    }
    content_version = content_hash(
        {
            "schema_version": SCHEMA_VERSION,
            "sources": source_fingerprint,
            "models": model_fingerprint,
            "team_count": len(serializable_teams),
        }
    )

    live_rows = ordered[
        ordered.get("source", pd.Series("", index=ordered.index))
        .astype(str)
        .str.contains("wc2026_open_results", case=False, na=False)
    ]
    return {
        "schema_version": SCHEMA_VERSION,
        "content_version": content_version,
        "feature_store_cutoff": latest_date_from_series(ordered["match_date"]),
        "live_feature_cutoff": latest_date_from_series(live_rows["match_date"]) if not live_rows.empty else None,
        "live_feature_count": int(len(live_rows)),
        "sources": source_artifacts,
        "models": model_payloads,
        "teams": serializable_teams,
    }


def build_runtime_manifest(
    payload: dict[str, Any],
    *,
    output_path: Path = RUNTIME_STATE_PATH,
    state_sha256: str | None = None,
    state_size: int | None = None,
) -> dict[str, Any]:
    state_sha = state_sha256 if state_sha256 is not None else sha256_file(output_path) if output_path.exists() else None
    state_bytes = state_size if state_size is not None else output_path.stat().st_size if output_path.exists() else None
    sources = payload.get("sources", {})
    matches = sources.get("international_matches", {})
    dynamic_elo = sources.get("team_dynamic_elo_asof", {})
    feature_store = sources.get("match_feature_store_asof", {})
    return {
        "schema_version": "wc2026_runtime_manifest_v1",
        "content_version": payload["content_version"],
        "runtime_state": {
            "path": project_relative(output_path),
            "sha256": state_sha,
            "bytes": state_bytes,
            "teams": len(payload.get("teams", {})),
            "model_versions": sorted(payload.get("models", {}).keys()),
        },
        "latest_processed_match_date": matches.get("latest_date"),
        "processed_match_count": matches.get("rows"),
        "latest_elo_date": dynamic_elo.get("latest_date"),
        "feature_store_hash": feature_store.get("sha256"),
        "feature_store_cutoff": payload.get("feature_store_cutoff"),
        "live_feature_cutoff": payload.get("live_feature_cutoff"),
        "live_feature_count": payload.get("live_feature_count"),
        "sources": sources,
        "models": {
            version: {
                "model_name": model.get("model_name"),
                "best_temperature": model.get("metadata", {}).get("best_temperature"),
                "artifacts": model.get("artifacts", {}),
            }
            for version, model in payload.get("models", {}).items()
        },
    }


def read_runtime_payload(path: Path = RUNTIME_STATE_PATH) -> dict[str, Any]:
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        payload = json.load(handle)
    if payload.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(f"Unsupported runtime artifact schema: {payload.get('schema_version')}")
    return payload


def read_runtime_manifest(path: Path = RUNTIME_MANIFEST_PATH) -> dict[str, Any]:
    if not path.exists() or path.stat().st_size == 0:
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def build_p3h_history_lookup_from_payload(
    payload: dict[str, Any],
    *,
    team_key_func: Callable[[Any], str] | None = None,
) -> dict[str, pd.DataFrame]:
    lookup: dict[str, pd.DataFrame] = {}
    for fallback_key, team_payload in payload.get("teams", {}).items():
        team_name = team_payload.get("team_name") or fallback_key
        key = team_key_func(team_name) if team_key_func else str(fallback_key)
        rows = [
            {
                "team_key": key,
                "match_date": pd.Timestamp(event["date"]),
                "goals_for": float(event["goals_for"]),
                "goals_against": float(event["goals_against"]),
                "total_goals": float(event.get("total_goals", event["goals_for"] + event["goals_against"])),
                "is_draw": float(event.get("is_draw", event["goals_for"] == event["goals_against"])),
                "points": float(event["points"]),
            }
            for event in team_payload.get("events", [])
        ]
        if rows:
            lookup[key] = pd.DataFrame(rows).sort_values("match_date").reset_index(drop=True)
    return lookup


def runtime_full_artifacts() -> list[Path]:
    paths = [path for path in FULL_ARTIFACT_PATHS if path.exists() and path.is_file()]
    paths.extend(
        path
        for path in V4_DIAGNOSTICS_DIR.glob("v4_1_weighted_softmax_*.csv")
        if path.exists() and path.is_file()
    )
    unique: dict[str, Path] = {}
    for path in paths:
        unique[project_relative(path)] = path
    return [unique[key] for key in sorted(unique)]


def gzip_json_bytes(payload: dict[str, Any]) -> bytes:
    raw = json_bytes(payload)
    return gzip.compress(raw, compresslevel=9, mtime=0)


def json_bytes(payload: dict[str, Any]) -> bytes:
    return json.dumps(to_jsonable(payload), ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")


def write_if_changed(path: Path, data: bytes) -> bool:
    if path.exists() and path.read_bytes() == data:
        return False
    path.write_bytes(data)
    return True


def team_event(
    date: str,
    *,
    goals_for: int,
    goals_against: int,
    opponent: str,
    opponent_elo: float,
    importance: str,
    elo_post: float,
    source: str,
) -> dict[str, Any]:
    return {
        "date": date,
        "points": points_for(goals_for, goals_against),
        "goals_for": int(goals_for),
        "goals_against": int(goals_against),
        "total_goals": int(goals_for + goals_against),
        "is_draw": bool(goals_for == goals_against),
        "opponent": opponent,
        "opponent_elo": round(float(opponent_elo), 6),
        "importance": importance,
        "elo_post": round(float(elo_post), 6),
        "source": source,
    }


def points_for(goals_for: int, goals_against: int) -> float:
    if goals_for > goals_against:
        return 3.0
    if goals_for == goals_against:
        return 1.0
    return 0.0


def csv_artifact(path: Path, *, date_column: str | None) -> dict[str, Any]:
    artifact = file_artifact(path)
    artifact["rows"] = None
    artifact["latest_date"] = None
    if not path.exists() or path.stat().st_size == 0:
        return artifact
    try:
        usecols = [date_column] if date_column else None
        frame = pd.read_csv(path, usecols=usecols, low_memory=False)
        artifact["rows"] = int(len(frame))
        if date_column and date_column in frame.columns:
            artifact["latest_date"] = latest_date_from_series(frame[date_column])
    except Exception as exc:
        artifact["error"] = f"{type(exc).__name__}: {exc}"
    return artifact


def file_artifact(path: Path) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "path": project_relative(path),
        "exists": path.exists(),
        "bytes": path.stat().st_size if path.exists() and path.is_file() else None,
        "sha256": sha256_file(path) if path.exists() and path.is_file() else None,
    }
    return payload


def latest_date_from_series(values: pd.Series) -> str | None:
    dates = pd.to_datetime(values, errors="coerce")
    if dates.dropna().empty:
        return None
    return dates.max().date().isoformat()


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def content_hash(payload: dict[str, Any]) -> str:
    return hashlib.sha256(json_bytes(payload)).hexdigest()[:24]


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists() or path.stat().st_size == 0:
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def require_file(path: Path) -> None:
    if not path.exists() or path.stat().st_size == 0:
        raise FileNotFoundError(f"Required runtime artifact source is missing: {path}")


def finite_float(value: Any, default: float) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return float(default)
    return parsed if math.isfinite(parsed) else float(default)


def norm_team(value: Any) -> str:
    text = unicodedata.normalize("NFKD", str(value)).encode("ascii", "ignore").decode("ascii")
    return " ".join(text.casefold().strip().split())


def project_relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def to_jsonable(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): to_jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(item) for item in value]
    if isinstance(value, Path):
        return project_relative(value)
    if isinstance(value, pd.Timestamp):
        return value.date().isoformat()
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        parsed = float(value)
        return parsed if math.isfinite(parsed) else None
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return value
