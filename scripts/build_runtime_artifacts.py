"""Build compact runtime artifacts for FastAPI serving."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.runtime_artifacts import (  # noqa: E402
    RUNTIME_MANIFEST_PATH,
    RUNTIME_STATE_PATH,
    build_runtime_artifacts,
)


def main() -> None:
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    load_dotenv(PROJECT_ROOT / "backend" / ".env", override=False)
    parser = argparse.ArgumentParser(description="Build compact WC2026 runtime artifacts.")
    parser.add_argument("--state-output", type=Path, default=RUNTIME_STATE_PATH)
    parser.add_argument("--manifest-output", type=Path, default=RUNTIME_MANIFEST_PATH)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if args.dry_run:
        print(
            json.dumps(
                {
                    "dry_run": True,
                    "runtime_state_path": args.state_output.as_posix(),
                    "runtime_manifest_path": args.manifest_output.as_posix(),
                },
                indent=2,
                sort_keys=True,
            )
        )
        return

    summary = build_runtime_artifacts(output_path=args.state_output, manifest_path=args.manifest_output)
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
