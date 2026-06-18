"""Upload one dataset to R2/local storage and upsert its Supabase catalog row."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv  # noqa: E402

from backend.storage.storage_service import StorageService, upsert_data_catalog


def main() -> int:
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--bucket", choices=("data", "assets"), default="data")
    parser.add_argument("--object-key", required=True)
    parser.add_argument("--dataset-key", required=True)
    parser.add_argument("--format", dest="data_format", default=None)
    parser.add_argument("--version", default=None)
    parser.add_argument("--row-count", type=int, default=None)
    args = parser.parse_args()

    service = StorageService()
    stored = service.upload_file(
        args.file,
        logical_bucket=args.bucket,
        object_key=args.object_key,
    )
    catalog = upsert_data_catalog(
        dataset_key=args.dataset_key,
        stored=stored,
        format=args.data_format or args.file.suffix.lstrip(".") or None,
        version=args.version,
        row_count=args.row_count,
        metadata={"source_filename": args.file.name},
    )
    safe_result = {
        "dataset_key": catalog["dataset_key"],
        "storage_provider": catalog["storage_provider"],
        "bucket": catalog["bucket"],
        "object_key": catalog["object_key"],
        "checksum": catalog.get("checksum"),
        "version": catalog.get("version"),
    }
    print(json.dumps(safe_result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
