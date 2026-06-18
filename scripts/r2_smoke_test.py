"""Upload, read, validate, and optionally delete a tiny R2 object."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv  # noqa: E402

from backend.storage.storage_service import StorageService


def main() -> int:
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keep", action="store_true", help="Keep the test object after validation.")
    parser.add_argument("--bucket", choices=("data", "assets"), default="data")
    args = parser.parse_args()

    payload = f"draft-analytica-r2-smoke:{datetime.now(UTC).isoformat()}".encode()
    object_key = "test/r2-smoke-test.txt"
    service = StorageService()
    with tempfile.TemporaryDirectory(prefix="draft-analytica-r2-") as temp_dir:
        source = Path(temp_dir) / "smoke.txt"
        source.write_bytes(payload)
        stored = service.upload_file(source, logical_bucket=args.bucket, object_key=object_key)
        downloaded = service.read_bytes(logical_bucket=args.bucket, object_key=object_key)
        if downloaded != payload:
            raise RuntimeError("R2 smoke test content validation failed.")
        if not args.keep:
            service.delete(logical_bucket=args.bucket, object_key=object_key)

    print(json.dumps({
        "ok": True,
        "storage_provider": stored.storage_provider,
        "bucket": stored.bucket,
        "object_key": stored.object_key,
        "deleted": not args.keep,
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
