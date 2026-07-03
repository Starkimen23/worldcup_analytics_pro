"""Publish WC2026 data/model artifacts to Cloudflare R2."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.storage.r2_client import load_r2_config  # noqa: E402
from backend.storage.storage_service import StorageService  # noqa: E402
from src.runtime_artifacts import (  # noqa: E402
    RUNTIME_MANIFEST_PATH,
    RUNTIME_STATE_PATH,
    build_runtime_artifacts,
    project_relative,
    read_runtime_manifest,
    runtime_full_artifacts,
)


DEFAULT_PREFIX = "wc2026/artifacts"
SUMMARY_PATH = PROJECT_ROOT / "data" / "processed" / "v4" / "diagnostics" / "r2_artifact_upload_summary.json"


def main() -> None:
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    load_dotenv(PROJECT_ROOT / "backend" / ".env", override=False)
    parser = argparse.ArgumentParser(description="Upload WC2026 pipeline artifacts to Cloudflare R2.")
    parser.add_argument("--prefix", default=None, help="R2 object prefix. Defaults to R2_ARTIFACT_PREFIX or wc2026/artifacts.")
    parser.add_argument("--required", action="store_true", help="Fail if R2 credentials are not configured.")
    parser.add_argument("--dry-run", action="store_true", help="Print planned uploads without writing objects.")
    parser.add_argument("--summary-output", type=Path, default=SUMMARY_PATH)
    args = parser.parse_args()

    if not RUNTIME_STATE_PATH.exists() or not RUNTIME_MANIFEST_PATH.exists():
        build_runtime_artifacts()
    manifest = read_runtime_manifest(RUNTIME_MANIFEST_PATH)
    content_version = str(manifest.get("content_version") or "").strip()
    if not content_version:
        raise SystemExit("Runtime manifest is missing content_version.")

    config = load_r2_config(required=args.required)
    service = StorageService(r2_config=config)
    prefix = (args.prefix or os.environ.get("R2_ARTIFACT_PREFIX") or DEFAULT_PREFIX).strip().strip("/")

    plans = upload_plan(prefix=prefix, content_version=content_version)
    uploaded: list[dict[str, Any]] = []
    for path, key in plans:
        row = {"path": project_relative(path), "object_key": key, "bytes": path.stat().st_size}
        if args.dry_run:
            row["storage_provider"] = "dry_run"
        else:
            stored = service.upload_file(path, logical_bucket="data", object_key=key)
            row.update(
                {
                    "storage_provider": stored.storage_provider,
                    "bucket": stored.bucket,
                    "sha256": stored.checksum,
                    "public_url": public_url(config.public_base_url if config else None, key),
                }
            )
        uploaded.append(row)

    summary = {
        "status": "ok",
        "storage_provider": "r2" if config else "local",
        "required": bool(args.required),
        "dry_run": bool(args.dry_run),
        "content_version": content_version,
        "prefix": prefix,
        "objects": uploaded,
    }
    args.summary_output.parent.mkdir(parents=True, exist_ok=True)
    args.summary_output.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, sort_keys=True))


def upload_plan(*, prefix: str, content_version: str) -> list[tuple[Path, str]]:
    runtime_pairs = [
        (RUNTIME_STATE_PATH, RUNTIME_STATE_PATH.name),
        (RUNTIME_MANIFEST_PATH, RUNTIME_MANIFEST_PATH.name),
    ]
    plans: list[tuple[Path, str]] = []
    for path, filename in runtime_pairs:
        plans.append((path, f"{prefix}/latest/runtime/{filename}"))
        plans.append((path, f"{prefix}/versions/{content_version}/runtime/{filename}"))
    for path in runtime_full_artifacts():
        rel = project_relative(path)
        plans.append((path, f"{prefix}/latest/full/{rel}"))
        plans.append((path, f"{prefix}/versions/{content_version}/full/{rel}"))
    return plans


def public_url(base_url: str | None, key: str) -> str | None:
    if not base_url:
        return None
    return f"{base_url.rstrip('/')}/{key}"


if __name__ == "__main__":
    main()
