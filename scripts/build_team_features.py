"""Build historical team features from canonical World Cup tables."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.competition_scope import normalize_competition_scope  # noqa: E402
from src.config import DEFAULT_COMPETITION_SCOPE  # noqa: E402
from src.features import (  # noqa: E402
    build_team_historical_features,
    load_canonical_tables,
    save_team_features,
)


def _print_top_table(title: str, dataframe, columns: list[str]) -> None:
    print(title)
    if dataframe.empty:
        print("  None")
        return

    print(dataframe[columns].to_string(index=False))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build historical team features from canonical tables."
    )
    parser.add_argument(
        "--scope",
        default=DEFAULT_COMPETITION_SCOPE,
        help="Competition scope used to rebuild canonical tables.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    scope = normalize_competition_scope(args.scope)
    tables = load_canonical_tables()
    features = build_team_historical_features(tables)
    output_path = save_team_features(features)

    print("Team historical features generated")
    print(f"Competition scope: {scope}")
    print(f"Teams processed: {len(features)}")
    print(f"Columns generated: {len(features.columns)}")

    top_by_matches = features.sort_values(
        ["matches_played", "team_name"],
        ascending=[False, True],
    ).head(10)
    _print_top_table(
        "Top 10 teams by matches played:",
        top_by_matches,
        ["team_name", "matches_played", "wins", "draws", "losses"],
    )

    eligible_by_win_rate = features[features["matches_played"] >= 10].sort_values(
        ["win_rate", "matches_played", "team_name"],
        ascending=[False, False, True],
    ).head(10)
    _print_top_table(
        "Top 10 teams by win rate, minimum 10 matches:",
        eligible_by_win_rate,
        ["team_name", "matches_played", "wins", "win_rate"],
    )

    print(f"Output file: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
