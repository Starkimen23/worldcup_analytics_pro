"""Build the manual FIFA men's ranking CSV template."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.fifa_ranking import build_fifa_manual_template  # noqa: E402
from src.paths import ensure_directories  # noqa: E402


def main() -> int:
    ensure_directories()
    output_path = build_fifa_manual_template()
    print(f"Manual FIFA ranking template created: {output_path}")
    print("Fill this file with official FIFA/Coca-Cola Men's World Ranking data.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
