"""Build historical Elo ratings from World Cup matches."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.elo_ratings import build_elo_ratings, save_elo_ratings  # noqa: E402
from src.worldcup_data_loader import load_worldcup_csv  # noqa: E402


def main() -> None:
    matches = load_worldcup_csv("matches")
    elo = build_elo_ratings(matches)
    output_path = save_elo_ratings(elo)
    print("Elo ratings built")
    print(f"teams: {len(elo)}")
    print(f"output: {output_path}")
    print(elo.head(20).to_string(index=False))


if __name__ == "__main__":
    main()
