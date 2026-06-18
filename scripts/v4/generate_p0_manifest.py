"""Generate the minimal P0 model/data manifest."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.artifact_manifest import generate_artifact_manifest, write_manifest  # noqa: E402
from src.prediction_modes import CANONICAL_MATCH_1X2_MODEL_VERSION  # noqa: E402


DEFAULT_OUTPUT = PROJECT_ROOT / "data/processed/v4/manifests/current_model_manifest.json"


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate WC2026 P0 artifact manifest.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    payload = generate_artifact_manifest(
        PROJECT_ROOT,
        model_version=CANONICAL_MATCH_1X2_MODEL_VERSION,
        approved_for_production=False,
    )
    if args.dry_run:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0
    output = args.output if args.output.is_absolute() else PROJECT_ROOT / args.output
    write_manifest(payload, output)
    print(f"written: {output.relative_to(PROJECT_ROOT).as_posix()}")
    print(json.dumps(payload["cutoff_validation"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
