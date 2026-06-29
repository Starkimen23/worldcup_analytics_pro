"""Build the P2A-WC international odds feature store.

This is an offline research builder. It does not call live bookmaker APIs,
does not place bets, and excludes domestic league odds by default.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.odds.international.competition_mapping import (  # noqa: E402
    exclude_club_rows,
    filter_by_competition_scope,
)
from src.odds.international.club_detection import (  # noqa: E402
    add_club_detection_columns,
    exclude_possible_club_rows,
)
from src.odds.international.fixture_matching import match_odds_to_draft_matches  # noqa: E402
from src.odds.international.local_csv_adapter import load_local_csv_exports  # noqa: E402
from src.odds.international.local_xlsx_adapter import load_local_xlsx_exports  # noqa: E402
from src.odds.international.public_sources.betexplorer_adapter import (  # noqa: E402
    load_betexplorer_exports,
)
from src.odds.international.public_sources.footiqo_adapter import load_footiqo_exports  # noqa: E402
from src.odds.international.public_sources.football_data_worldcup_adapter import (  # noqa: E402
    load_football_data_worldcup_exports,
)
from src.odds.international.public_sources.manual_quick_capture_adapter import (  # noqa: E402
    load_manual_quick_capture_exports,
)
from src.odds.international.public_sources.oddsportal_adapter import (  # noqa: E402
    load_oddsportal_exports,
)
from src.odds.international.public_sources.onexbet_adapter import (  # noqa: E402
    load_onexbet_exports,
)
from src.odds.international.sportmonks_adapter import load_sportmonks_exports  # noqa: E402
from src.odds.international.thestatsapi_adapter import load_thestatsapi_exports  # noqa: E402
from src.odds.international.theoddsapi_adapter import load_theoddsapi_exports  # noqa: E402
from src.odds.international.worldcup_schema import (  # noqa: E402
    canonicalize_worldcup_odds,
    empty_worldcup_odds_frame,
)
from src.odds.team_mapping import load_team_aliases  # noqa: E402


DEFAULT_INPUTS = PROJECT_ROOT / "data" / "raw" / "odds" / "international"
DEFAULT_DRAFT_MATCHES = PROJECT_ROOT / "data" / "processed" / "v4" / "match_feature_store_asof.csv"
LEGACY_DRAFT_MATCHES = PROJECT_ROOT / "data" / "processed" / "match_feature_store_asof.csv"
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "processed" / "odds" / "worldcup_odds_feature_store_asof.csv"
DEFAULT_ALIASES = PROJECT_ROOT / "data" / "mappings" / "national_team_aliases.yml"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build worldcup_odds_feature_store_asof.csv from local international odds exports."
    )
    parser.add_argument("--inputs", default=str(DEFAULT_INPUTS))
    parser.add_argument("--draft-matches", default=str(DEFAULT_DRAFT_MATCHES))
    parser.add_argument(
        "--competition-scope",
        default="international",
        choices=["worldcup", "international", "all"],
    )
    parser.add_argument("--aliases", default=str(DEFAULT_ALIASES))
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--date-tolerance-hours", type=int, default=48)
    parser.add_argument("--fail-on-domestic", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    output_path = _resolve(args.output)
    aliases_path = _resolve(args.aliases)
    aliases = load_team_aliases(aliases_path)
    raw, warnings, import_audit = load_international_adapter_outputs(_resolve(args.inputs))

    if raw.empty:
        odds = empty_worldcup_odds_frame()
        join_audit = pd.DataFrame()
        ambiguous = pd.DataFrame()
        unmatched = pd.DataFrame()
        warnings = _append_warning(
            warnings,
            {
                "warning": "no_international_odds_rows_detected",
                "detail": "Place local JSON/CSV/XLSX exports under data/raw/odds/international.",
            },
        )
    else:
        raw = add_club_detection_columns(
            raw,
            aliases_path=aliases_path,
            competition_scope=args.competition_scope,
        )
        scoped, scope_warnings = filter_by_competition_scope(
            raw,
            scope=args.competition_scope,
            fail_on_domestic=args.fail_on_domestic,
        )
        warnings = _append_warnings(warnings, scope_warnings)
        scoped, club_warnings = exclude_club_rows(scoped, scope=args.competition_scope)
        warnings = _append_warnings(warnings, club_warnings)
        scoped, possible_club_warnings = exclude_possible_club_rows(
            scoped,
            competition_scope=args.competition_scope,
        )
        warnings = _append_warnings(warnings, possible_club_warnings)
        draft_path = _detect_draft_matches_path(_resolve(args.draft_matches))
        if draft_path.exists() and not scoped.empty:
            draft_matches = pd.read_csv(draft_path, low_memory=False)
            matched, join_audit, ambiguous, unmatched = match_odds_to_draft_matches(
                scoped,
                draft_matches,
                aliases=aliases,
                date_tolerance_hours=args.date_tolerance_hours,
            )
        else:
            matched = scoped.copy()
            join_audit = pd.DataFrame()
            ambiguous = pd.DataFrame()
            unmatched = scoped.copy()
            warnings = _append_warning(
                warnings,
                {
                    "warning": "draft_match_feature_store_missing_no_join_attempted",
                    "path": str(draft_path),
                },
            )
        odds = canonicalize_worldcup_odds(matched, aliases=aliases)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    odds.to_csv(output_path, index=False, encoding="utf-8")
    audit_dir = output_path.parent
    join_audit.to_csv(
        audit_dir / "worldcup_match_join_audit.csv",
        index=False,
        encoding="utf-8",
    )
    unmatched.to_csv(
        audit_dir / "worldcup_unmatched_teams.csv",
        index=False,
        encoding="utf-8",
    )
    ambiguous.to_csv(
        audit_dir / "worldcup_ambiguous_team_matches.csv",
        index=False,
        encoding="utf-8",
    )
    warnings.to_csv(
        audit_dir / "worldcup_odds_build_warnings.csv",
        index=False,
        encoding="utf-8",
    )
    coverage = _source_coverage(odds)
    coverage.to_csv(
        audit_dir / "worldcup_odds_source_coverage.csv",
        index=False,
        encoding="utf-8",
    )
    import_audit.to_csv(
        audit_dir / "worldcup_odds_import_audit.csv",
        index=False,
        encoding="utf-8",
    )
    print(f"written: {output_path} rows={len(odds)}")
    print(f"written: {audit_dir / 'worldcup_match_join_audit.csv'} rows={len(join_audit)}")
    print(f"written: {audit_dir / 'worldcup_unmatched_teams.csv'} rows={len(unmatched)}")
    print(f"written: {audit_dir / 'worldcup_ambiguous_team_matches.csv'} rows={len(ambiguous)}")
    print(f"written: {audit_dir / 'worldcup_odds_build_warnings.csv'} rows={len(warnings)}")
    print(f"written: {audit_dir / 'worldcup_odds_source_coverage.csv'} rows={len(coverage)}")
    print(f"written: {audit_dir / 'worldcup_odds_import_audit.csv'} rows={len(import_audit)}")
    return 0


def load_international_adapter_outputs(inputs: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load all supported local international odds exports under inputs."""

    adapter_calls = [
        ("sportmonks", load_sportmonks_exports, inputs / "sportmonks"),
        ("thestatsapi", load_thestatsapi_exports, inputs / "thestatsapi"),
        ("theoddsapi", load_theoddsapi_exports, inputs / "theoddsapi"),
        (
            "betexplorer_worldcup_2026",
            load_betexplorer_exports,
            inputs / "betexplorer_worldcup_2026",
        ),
        (
            "oddsportal_worldcup_2026",
            load_oddsportal_exports,
            inputs / "oddsportal_worldcup_2026",
        ),
        (
            "1xbet_worldcup_2026",
            load_onexbet_exports,
            inputs / "1xbet_worldcup_2026",
        ),
        ("footiqo", load_footiqo_exports, inputs / "footiqo"),
        (
            "footiqo_worldcup_export",
            load_footiqo_exports,
            inputs / "manual_exports" / "footiqo_worldcup_export.csv",
        ),
        (
            "football_data_worldcup",
            load_football_data_worldcup_exports,
            inputs / "football_data_worldcup",
        ),
        ("kaggle", load_local_csv_exports, inputs / "kaggle"),
        ("kaggle_xlsx", load_local_xlsx_exports, inputs / "kaggle"),
        (
            "manual_quick_capture",
            load_manual_quick_capture_exports,
            inputs / "manual_exports",
        ),
        ("manual_exports", load_local_csv_exports, inputs / "manual_exports"),
        ("manual_exports_xlsx", load_local_xlsx_exports, inputs / "manual_exports"),
        ("custom_public_table", load_local_csv_exports, inputs / "custom_public_table"),
        (
            "custom_public_table_xlsx",
            load_local_xlsx_exports,
            inputs / "custom_public_table",
        ),
        ("local_csv", load_local_csv_exports, inputs / "local_csv"),
        ("local_xlsx", load_local_xlsx_exports, inputs / "local_xlsx"),
    ]
    frames: list[pd.DataFrame] = []
    warnings: list[pd.DataFrame] = []
    audit_rows: list[dict[str, Any]] = []
    for _name, loader, path in adapter_calls:
        frame, warning_frame = loader(path, project_root=PROJECT_ROOT)
        audit_rows.append(
            {
                "adapter": _name,
                "path": str(path),
                "raw_rows": int(len(frame)),
                "warning_rows": int(len(warning_frame)),
            }
        )
        if not frame.empty:
            frames.append(frame)
        if not warning_frame.empty:
            warnings.append(warning_frame)
    output = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    if not output.empty:
        output = output.drop_duplicates(
            subset=[
                column
                for column in (
                    "home_team_raw",
                    "away_team_raw",
                    "match_date",
                    "bookmaker",
                    "market",
                    "odds_home",
                    "odds_draw",
                    "odds_away",
                    "collected_at",
                )
                if column in output.columns
            ],
            keep="first",
        )
    warning_output = pd.concat(warnings, ignore_index=True) if warnings else pd.DataFrame()
    return output, warning_output, pd.DataFrame(audit_rows)


def _detect_draft_matches_path(requested: Path) -> Path:
    if requested.exists():
        return requested
    if DEFAULT_DRAFT_MATCHES.exists():
        return DEFAULT_DRAFT_MATCHES
    if LEGACY_DRAFT_MATCHES.exists():
        return LEGACY_DRAFT_MATCHES
    return requested


def _append_warning(frame: pd.DataFrame, warning: dict[str, Any]) -> pd.DataFrame:
    return _append_warnings(frame, [warning])


def _append_warnings(
    frame: pd.DataFrame,
    warnings: list[dict[str, Any]],
) -> pd.DataFrame:
    if not warnings:
        return frame
    warning_frame = pd.DataFrame(warnings)
    if frame.empty:
        return warning_frame
    return pd.concat([frame, warning_frame], ignore_index=True)


def _source_coverage(odds: pd.DataFrame) -> pd.DataFrame:
    if odds.empty:
        return pd.DataFrame(
            columns=["source", "competition", "bookmaker", "market", "rows", "fixtures"]
        )
    frame = odds.copy()
    for column in ("source", "competition", "bookmaker", "market", "internal_match_id"):
        if column not in frame.columns:
            frame[column] = "unknown"
    grouped = (
        frame.groupby(["source", "competition", "bookmaker", "market"], dropna=False)
        .agg(rows=("source", "size"), fixtures=("internal_match_id", "nunique"))
        .reset_index()
    )
    return grouped


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


if __name__ == "__main__":
    raise SystemExit(main())
