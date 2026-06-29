"""Build domestic football-data 1X2 odds feature store with join audit.

This is the original P2A structural/sandbox pipeline for domestic-club league
CSV files. Use scripts/odds/build_international_odds_feature_store.py for
World Cup and national-team odds.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.odds.matching import (  # noqa: E402
    football_data_to_long_odds,
    infer_league_season_from_path,
    join_odds_to_feature_store,
)
from src.odds.team_mapping import load_team_aliases  # noqa: E402


DEFAULT_RAW_DIR = PROJECT_ROOT / "data" / "raw" / "odds" / "football_data"
DEFAULT_FEATURE_STORE = PROJECT_ROOT / "data" / "processed" / "v4" / "match_feature_store_asof.csv"
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "processed" / "odds" / "odds_feature_store_asof.csv"
DEFAULT_ALIASES = PROJECT_ROOT / "data" / "mappings" / "team_name_aliases.yml"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build domestic football-data odds_feature_store_asof.csv."
    )
    parser.add_argument("--raw-dir", default=str(DEFAULT_RAW_DIR))
    parser.add_argument("--feature-store", default=str(DEFAULT_FEATURE_STORE))
    parser.add_argument("--aliases", default=str(DEFAULT_ALIASES))
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--date-tolerance-days", type=int, default=2)
    parser.add_argument("--leagues", default="", help="Optional comma-separated league filter.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    raw_dir = _resolve(args.raw_dir)
    output_path = _resolve(args.output)
    aliases = load_team_aliases(_resolve(args.aliases))
    league_filter = {
        item.strip().upper()
        for item in str(args.leagues).split(",")
        if item.strip()
    }
    csv_paths = sorted(path for path in raw_dir.rglob("*.csv") if path.is_file())
    if league_filter:
        csv_paths = [
            path
            for path in csv_paths
            if infer_league_season_from_path(path)[0].upper() in league_filter
        ]
    normalized_frames = []
    warning_frames = []
    for path in csv_paths:
        league, season = infer_league_season_from_path(path)
        try:
            frame = pd.read_csv(path, low_memory=False)
        except Exception as error:
            warning_frames.append(
                pd.DataFrame(
                    [
                        {
                            "source_file": str(path),
                            "warning": "csv_read_failed",
                            "detail": str(error),
                        }
                    ]
                )
            )
            continue
        normalized, warnings = football_data_to_long_odds(
            frame,
            source_file=str(path.relative_to(PROJECT_ROOT)),
            league=league,
            season=season,
            aliases=aliases,
        )
        if not normalized.empty:
            normalized_frames.append(normalized)
        if not warnings.empty:
            warning_frames.append(warnings)

    odds = pd.concat(normalized_frames, ignore_index=True) if normalized_frames else pd.DataFrame()
    warnings = pd.concat(warning_frames, ignore_index=True) if warning_frames else pd.DataFrame()

    feature_store_path = _resolve(args.feature_store)
    if feature_store_path.exists() and not odds.empty:
        feature_store = pd.read_csv(feature_store_path, low_memory=False)
        odds, join_audit, ambiguous, unmatched = join_odds_to_feature_store(
            odds,
            feature_store,
            aliases=aliases,
            date_tolerance_days=args.date_tolerance_days,
        )
    else:
        join_audit = pd.DataFrame()
        ambiguous = pd.DataFrame()
        unmatched = pd.DataFrame()
        if not feature_store_path.exists():
            warnings = pd.concat(
                [
                    warnings,
                    pd.DataFrame(
                        [
                            {
                                "source_file": str(feature_store_path),
                                "warning": "feature_store_missing_no_join_attempted",
                            }
                        ]
                    ),
                ],
                ignore_index=True,
            )

    created_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    if not odds.empty:
        odds["created_at"] = created_at
        odds["home_team"] = odds.get("home_team", odds["home_team_raw"]).fillna(
            odds["home_team_raw"]
        )
        odds["away_team"] = odds.get("away_team", odds["away_team_raw"]).fillna(
            odds["away_team_raw"]
        )
        odds = _order_columns(odds)
    else:
        odds = pd.DataFrame(columns=_expected_odds_columns())

    output_path.parent.mkdir(parents=True, exist_ok=True)
    odds.to_csv(output_path, index=False, encoding="utf-8")
    audit_dir = output_path.parent
    join_audit.to_csv(audit_dir / "match_join_audit.csv", index=False, encoding="utf-8")
    ambiguous.to_csv(
        audit_dir / "ambiguous_team_matches.csv",
        index=False,
        encoding="utf-8",
    )
    unmatched.to_csv(audit_dir / "unmatched_teams.csv", index=False, encoding="utf-8")
    warnings.to_csv(audit_dir / "odds_build_warnings.csv", index=False, encoding="utf-8")
    print(f"written: {output_path} rows={len(odds)}")
    print(f"written: {audit_dir / 'match_join_audit.csv'} rows={len(join_audit)}")
    print(f"written: {audit_dir / 'unmatched_teams.csv'} rows={len(unmatched)}")
    print(f"written: {audit_dir / 'ambiguous_team_matches.csv'} rows={len(ambiguous)}")
    print(f"written: {audit_dir / 'odds_build_warnings.csv'} rows={len(warnings)}")
    return 0


def _resolve(path: str) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


def _order_columns(frame: pd.DataFrame) -> pd.DataFrame:
    first = _expected_odds_columns()
    remaining = [column for column in frame.columns if column not in first]
    return frame[[column for column in first if column in frame.columns] + remaining]


def _expected_odds_columns() -> list[str]:
    return [
        "match_id",
        "match_date",
        "league",
        "season",
        "home_team",
        "away_team",
        "home_team_raw",
        "away_team_raw",
        "home_team_norm",
        "away_team_norm",
        "bookmaker",
        "odds_type",
        "odds_home",
        "odds_draw",
        "odds_away",
        "is_opening",
        "is_closing",
        "p_home_raw",
        "p_draw_raw",
        "p_away_raw",
        "overround",
        "p_home_novig_mult",
        "p_draw_novig_mult",
        "p_away_novig_mult",
        "p_home_novig_shin",
        "p_draw_novig_shin",
        "p_away_novig_shin",
        "p_home_novig_power",
        "p_draw_novig_power",
        "p_away_novig_power",
        "result_1x2",
        "source_file",
        "created_at",
    ]


if __name__ == "__main__":
    raise SystemExit(main())
