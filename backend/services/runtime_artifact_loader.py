"""Runtime artifact discovery and optional R2 download for serving."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from backend.storage.r2_client import is_r2_configured
from backend.storage.storage_service import StorageError, StorageService
from src.paths import PROJECT_ROOT
from src.runtime_artifacts import (
    RUNTIME_MANIFEST_PATH,
    RUNTIME_STATE_PATH,
    read_runtime_manifest,
    read_runtime_payload,
)


DEFAULT_R2_ARTIFACT_PREFIX = "wc2026/artifacts"
STATE_FILENAME = RUNTIME_STATE_PATH.name
MANIFEST_FILENAME = RUNTIME_MANIFEST_PATH.name


def runtime_state_path() -> Path:
    return Path(os.getenv("V4_RUNTIME_STATE_PATH", str(RUNTIME_STATE_PATH))).resolve()


def runtime_manifest_path() -> Path:
    return Path(os.getenv("V4_RUNTIME_MANIFEST_PATH", str(RUNTIME_MANIFEST_PATH))).resolve()


def artifact_prefix() -> str:
    return os.getenv("R2_ARTIFACT_PREFIX", DEFAULT_R2_ARTIFACT_PREFIX).strip().strip("/") or DEFAULT_R2_ARTIFACT_PREFIX


def latest_runtime_state_key() -> str:
    return f"{artifact_prefix()}/latest/runtime/{STATE_FILENAME}"


def latest_runtime_manifest_key() -> str:
    return f"{artifact_prefix()}/latest/runtime/{MANIFEST_FILENAME}"


def should_download_from_r2() -> bool:
    mode = os.getenv("ARTIFACT_STORAGE_MODE", "").strip().lower()
    explicit = os.getenv("R2_ARTIFACT_AUTO_DOWNLOAD", "").strip().lower()
    if explicit in {"0", "false", "no"}:
        return False
    if explicit in {"1", "true", "yes"}:
        return is_r2_configured()
    if mode == "local":
        return False
    return is_r2_configured()


@lru_cache(maxsize=1)
def ensure_runtime_artifacts() -> dict[str, Path]:
    """Return runtime artifact paths, downloading from R2 when configured."""
    state_path = runtime_state_path()
    manifest_path = runtime_manifest_path()
    if state_path.exists() and manifest_path.exists():
        return {"state": state_path, "manifest": manifest_path}
    if not should_download_from_r2():
        return {"state": state_path, "manifest": manifest_path}

    service = StorageService()
    try:
        if not manifest_path.exists():
            service.download_file(
                manifest_path,
                logical_bucket="data",
                object_key=latest_runtime_manifest_key(),
            )
        if not state_path.exists():
            service.download_file(
                state_path,
                logical_bucket="data",
                object_key=latest_runtime_state_key(),
            )
    except Exception as exc:
        raise StorageError(
            "Could not download WC2026 runtime artifacts from R2. "
            f"Check R2 credentials, bucket, and keys under {artifact_prefix()}/latest/runtime. "
            f"Original error: {type(exc).__name__}: {exc}"
        ) from exc
    return {"state": state_path, "manifest": manifest_path}


def load_runtime_payload_if_available() -> dict | None:
    paths = ensure_runtime_artifacts()
    state_path = paths["state"]
    if not state_path.exists() or state_path.stat().st_size == 0:
        return None
    return read_runtime_payload(state_path)


def load_runtime_manifest_if_available() -> dict:
    paths = ensure_runtime_artifacts()
    manifest_path = paths["manifest"]
    if not manifest_path.exists() or manifest_path.stat().st_size == 0:
        return {}
    return read_runtime_manifest(manifest_path)


def display_runtime_path(path: Path) -> str:
    try:
        return path.resolve().relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return path.resolve().as_posix()
