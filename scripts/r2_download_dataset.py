"""Download a cataloged dataset or object key through R2/local fallback."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv  # noqa: E402

from backend.storage.storage_service import (
    StorageError,
    StorageService,
    get_data_catalog_entry,
)


def _logical_bucket(service: StorageService, catalog_bucket: str) -> str:
    if catalog_bucket in {"data", "assets"}:
        return catalog_bucket
    if service.r2_config:
        if catalog_bucket == service.r2_config.bucket_data:
            return "data"
        if catalog_bucket == service.r2_config.bucket_assets:
            return "assets"
    raise StorageError("Catalog bucket does not match configured data/assets buckets.")


def main() -> int:
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--dataset-key")
    source.add_argument("--object-key")
    parser.add_argument("--bucket", choices=("data", "assets"), default="data")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    service = StorageService()
    if args.dataset_key:
        entry = get_data_catalog_entry(args.dataset_key)
        if not entry:
            raise StorageError(f"Dataset is not present in data_catalog: {args.dataset_key}")
        object_key = str(entry["object_key"])
        logical_bucket = _logical_bucket(service, str(entry["bucket"]))
    else:
        object_key = args.object_key
        logical_bucket = args.bucket

    output = service.download_file(
        args.output,
        logical_bucket=logical_bucket,
        object_key=object_key,
    )
    print(json.dumps({
        "ok": True,
        "output": str(output),
        "object_key": object_key,
        "storage_provider": "r2" if service.uses_r2 else "local",
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
