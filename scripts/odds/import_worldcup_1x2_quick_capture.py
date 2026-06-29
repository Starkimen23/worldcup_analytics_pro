"""Validate and normalize manual World Cup 2026 1X2 quick-capture CSVs."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.odds.implied_probabilities import overround  # noqa: E402
from src.odds.international.club_detection import detect_possible_club_team  # noqa: E402
from src.odds.no_vig import multiplicative_no_vig  # noqa: E402
from src.odds.normalization import normalize_team_name  # noqa: E402
from src.odds.team_mapping import load_team_aliases  # noqa: E402


DEFAULT_INPUT = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "odds"
    / "international"
    / "manual_exports"
    / "worldcup_1x2_quick_capture.csv"
)
DEFAULT_OUTPUT = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "odds"
    / "international"
    / "manual_exports"
    / "normalized_worldcup_1x2_quick_capture.csv"
)
DEFAULT_ALIASES = PROJECT_ROOT / "data" / "mappings" / "national_team_aliases.yml"
DEFAULT_DRAFT_MATCHES = PROJECT_ROOT / "data" / "processed" / "v4" / "match_feature_store_asof.csv"

REQUIRED_COLUMNS = [
    "match_date",
    "home_team",
    "away_team",
    "bookmaker",
    "odds_home",
    "odds_draw",
    "odds_away",
    "collected_at",
    "source_url",
]

OPTIONAL_COLUMNS = [
    "competition",
    "tournament_stage",
    "venue",
    "neutral",
    "odds_home_open",
    "odds_draw_open",
    "odds_away_open",
    "odds_home_close",
    "odds_draw_close",
    "odds_away_close",
    "result_home_goals",
    "result_away_goals",
    "notes",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Import manual World Cup 1X2 quick-capture CSV.")
    parser.add_argument("--input", default=str(DEFAULT_INPUT))
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--aliases", default=str(DEFAULT_ALIASES))
    parser.add_argument("--draft-matches", default=str(DEFAULT_DRAFT_MATCHES))
    parser.add_argument("--audit-output", default="")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    output_path = _resolve(args.output)
    audit_path = _resolve(args.audit_output) if args.audit_output else output_path.with_name(output_path.stem + "_audit.csv")
    normalized, audit = validate_and_normalize_quick_capture(
        _resolve(args.input),
        aliases_path=_resolve(args.aliases),
        draft_matches_path=_resolve(args.draft_matches),
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    audit_path.parent.mkdir(parents=True, exist_ok=True)
    normalized.to_csv(output_path, index=False, encoding="utf-8")
    audit.to_csv(audit_path, index=False, encoding="utf-8")
    print(f"written: {output_path} rows={len(normalized)}")
    print(f"written: {audit_path} rows={len(audit)}")
    return 0


def validate_and_normalize_quick_capture(
    input_path: Path,
    *,
    aliases_path: Path = DEFAULT_ALIASES,
    draft_matches_path: Path = DEFAULT_DRAFT_MATCHES,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Validate quick-capture rows and return source-compatible normalized rows."""

    if not input_path.exists():
        raise FileNotFoundError(f"Quick-capture input not found: {input_path}")
    frame = pd.read_csv(input_path, low_memory=False)
    missing = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError(f"quick_capture_missing_required_columns: {','.join(missing)}")
    known_nations = _known_national_teams(aliases_path, draft_matches_path)
    output_rows: list[dict[str, Any]] = []
    audit_rows: list[dict[str, Any]] = []
    fatal_errors: list[str] = []

    for row_idx, row in frame.iterrows():
        raw = row.to_dict()
        audit_base = {
            "source": "manual_quick_capture",
            "source_row": int(row_idx),
            "home_team": raw.get("home_team"),
            "away_team": raw.get("away_team"),
        }
        odds = tuple(_parse_odds(raw.get(column)) for column in ("odds_home", "odds_draw", "odds_away"))
        if any(value is None for value in odds):
            fatal_errors.append(f"row_{row_idx}:invalid_or_missing_1x2_odds")
            audit_rows.append({**audit_base, "status": "failed", "reason": "invalid_or_missing_1x2_odds"})
            continue
        collected_at = _parse_datetime(raw.get("collected_at"))
        if collected_at is None:
            fatal_errors.append(f"row_{row_idx}:collected_at_unparseable")
            audit_rows.append({**audit_base, "status": "failed", "reason": "collected_at_unparseable"})
            continue
        match_date = _parse_date(raw.get("match_date"))
        if match_date is None:
            fatal_errors.append(f"row_{row_idx}:match_date_unparseable")
            audit_rows.append({**audit_base, "status": "failed", "reason": "match_date_unparseable"})
            continue
        club_checks = [
            detect_possible_club_team(raw.get("home_team"), national_whitelist=known_nations),
            detect_possible_club_team(raw.get("away_team"), national_whitelist=known_nations),
        ]
        if any(check[0] for check in club_checks):
            audit_rows.append(
                {
                    **audit_base,
                    "status": "excluded",
                    "reason": "possible_club_team",
                    "detail": ";".join(check[1] for check in club_checks if check[1]),
                }
            )
            continue
        try:
            market_overround = overround(tuple(float(value) for value in odds if value is not None))
            no_vig = multiplicative_no_vig(tuple(float(value) for value in odds if value is not None))
        except (TypeError, ValueError) as error:
            fatal_errors.append(f"row_{row_idx}:no_vig_failed:{error}")
            audit_rows.append({**audit_base, "status": "failed", "reason": "no_vig_failed", "detail": str(error)})
            continue
        source_url = str(raw.get("source_url") or "").strip()
        needs_review = _needs_team_review(raw.get("home_team"), known_nations) or _needs_team_review(raw.get("away_team"), known_nations)
        if not source_url:
            audit_rows.append({**audit_base, "status": "warning", "reason": "source_url_missing_recommended"})
        output_rows.append(
            {
                "source": "manual_quick_capture",
                "source_file": str(input_path),
                "source_row": int(row_idx),
                "source_url": source_url,
                "source_fixture_id": f"manual_quick_capture_{row_idx}",
                "match_date": match_date,
                "competition": raw.get("competition") or "FIFA World Cup 2026",
                "season": "2026",
                "tournament_stage": raw.get("tournament_stage"),
                "venue": raw.get("venue"),
                "neutral": _parse_bool(raw.get("neutral")),
                "home_team_raw": raw.get("home_team"),
                "away_team_raw": raw.get("away_team"),
                "bookmaker": raw.get("bookmaker") or "manual",
                "market": "1x2",
                "odds_type": "current_snapshot",
                "odds_home": odds[0],
                "odds_draw": odds[1],
                "odds_away": odds[2],
                "odds_home_open": _parse_odds(raw.get("odds_home_open")),
                "odds_draw_open": _parse_odds(raw.get("odds_draw_open")),
                "odds_away_open": _parse_odds(raw.get("odds_away_open")),
                "odds_home_close": _parse_odds(raw.get("odds_home_close")),
                "odds_draw_close": _parse_odds(raw.get("odds_draw_close")),
                "odds_away_close": _parse_odds(raw.get("odds_away_close")),
                "result_home_goals": _parse_int(raw.get("result_home_goals")),
                "result_away_goals": _parse_int(raw.get("result_away_goals")),
                "collected_at": collected_at,
                "is_opening": False,
                "is_closing": False,
                "is_live": False,
                "diagnostic_only": True,
                "needs_review": needs_review,
                "source_quality_score": 0.6 if source_url else 0.4,
                "overround_check": market_overround,
                "p_home_novig_mult_check": no_vig.probabilities[0],
                "p_draw_novig_mult_check": no_vig.probabilities[1],
                "p_away_novig_mult_check": no_vig.probabilities[2],
                "notes": raw.get("notes"),
            }
        )
        audit_rows.append(
            {
                **audit_base,
                "status": "accepted",
                "reason": "parsed_success",
                "needs_review": needs_review,
                "overround": market_overround,
            }
        )

    if fatal_errors:
        raise ValueError("quick_capture_validation_failed: " + ";".join(fatal_errors))
    return pd.DataFrame(output_rows), pd.DataFrame(audit_rows)


def _known_national_teams(aliases_path: Path, draft_matches_path: Path) -> set[str]:
    aliases = load_team_aliases(aliases_path)
    teams = set(aliases.keys()) | set(aliases.values())
    if draft_matches_path.exists():
        try:
            draft = pd.read_csv(draft_matches_path, usecols=lambda column: column in {"home_team", "away_team"}, low_memory=False)
            for column in ("home_team", "away_team"):
                if column in draft.columns:
                    teams.update(normalize_team_name(value) for value in draft[column].dropna().astype(str).unique())
        except Exception:
            pass
    teams.update(
        {
            "argentina",
            "brazil",
            "canada",
            "england",
            "france",
            "germany",
            "mexico",
            "south africa",
            "spain",
            "united states",
        }
    )
    return {team for team in teams if team}


def _needs_team_review(value: Any, known_nations: set[str]) -> bool:
    return normalize_team_name(value) not in known_nations


def _parse_odds(value: Any) -> float | None:
    try:
        if pd.isna(value):
            return None
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 1.0 else None


def _parse_datetime(value: Any) -> str | None:
    parsed = pd.to_datetime(value, errors="coerce", utc=True)
    if pd.isna(parsed):
        return None
    return parsed.isoformat()


def _parse_date(value: Any) -> str | None:
    parsed = pd.to_datetime(value, errors="coerce", utc=True)
    if pd.isna(parsed):
        return None
    return parsed.date().isoformat()


def _parse_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value or "").strip().casefold() in {"1", "true", "yes", "y"}


def _parse_int(value: Any) -> int | None:
    try:
        if pd.isna(value):
            return None
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


if __name__ == "__main__":
    raise SystemExit(main())
