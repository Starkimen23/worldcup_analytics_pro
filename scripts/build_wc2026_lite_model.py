"""Build the ultra-compact WC2026 lite model artifact for fast API and frontend serving."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.lite_model import write_wc2026_lite_artifacts  # noqa: E402


def main() -> int:
    result = write_wc2026_lite_artifacts()
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
