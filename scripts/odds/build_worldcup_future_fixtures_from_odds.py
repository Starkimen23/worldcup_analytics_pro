"""Build future/current World Cup fixture rows from odds snapshots."""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.odds.team_mapping import canonicalize_team, load_team_aliases  # noqa: E402


DEFAULT_ODDS = PROJECT_ROOT / "data" / "processed" / "odds" / "worldcup_odds_feature_store_asof.csv"
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "processed" / "odds" / "worldcup_future_fixtures_from_odds.csv"
DEFAULT_ALIASES = PROJECT_ROOT / "data" / "mappings" / "national_team_aliases.yml"
HOST_COUNTRIES_2026 = {"canada", "mexico", "united states", "usa", "us", "united states of america"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build one fixture row per World Cup odds fixture.")
    parser.add_argument("--odds", default=str(DEFAULT_ODDS))
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--aliases", default=str(DEFAULT_ALIASES))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    odds_path = _resolve(args.odds)
    odds = pd.read_csv(odds_path, low_memory=False) if odds_path.exists() else pd.DataFrame()
    aliases = load_team_aliases(_resolve(args.aliases))
    fixtures = build_future_fixtures_from_odds(odds, aliases=aliases)
    output = _resolve(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    fixtures.to_csv(output, index=False, encoding="utf-8")
    print(f"written: {output} rows={len(fixtures)}")
    return 0


def build_future_fixtures_from_odds(
    odds: pd.DataFrame,
    *,
    aliases: dict[str, str] | None = None,
) -> pd.DataFrame:
    """Return one fixture per 1X2 odds fixture, with stable research IDs."""

    columns = [
        "research_fixture_id",
        "source",
        "source_fixture_id",
        "kickoff_utc",
        "match_date",
        "competition",
        "season",
        "tournament_stage",
        "home_team_raw",
        "away_team_raw",
        "home_team_norm",
        "away_team_norm",
        "neutral",
        "venue",
        "source_url",
        "bookmakers_count",
        "odds_rows_count",
        "has_internal_match_id",
        "internal_match_id",
        "result_1x2",
        "y_true",
        "diagnostic_only",
        "diagnostic_only_reason",
    ]
    if odds.empty:
        return pd.DataFrame(columns=columns)
    frame = odds.copy()
    complete_1x2 = (
        frame["market"].astype(str).str.casefold().eq("1x2")
        & frame[["odds_home", "odds_draw", "odds_away"]].notna().all(axis=1)
    )
    frame = frame[complete_1x2].copy()
    if frame.empty:
        return pd.DataFrame(columns=columns)
    alias_map = aliases or {}
    frame["home_team_norm_fixed"] = [
        _team_norm(row.get("home_team_norm"), row.get("home_team_raw"), alias_map)
        for row in frame.to_dict("records")
    ]
    frame["away_team_norm_fixed"] = [
        _team_norm(row.get("away_team_norm"), row.get("away_team_raw"), alias_map)
        for row in frame.to_dict("records")
    ]
    frame["match_date_fixed"] = [
        _date_string(row.get("match_date") or row.get("kickoff_utc"))
        for row in frame.to_dict("records")
    ]
    group_cols = [
        "source",
        "source_fixture_id",
        "home_team_norm_fixed",
        "away_team_norm_fixed",
        "kickoff_utc",
        "match_date_fixed",
    ]
    rows: list[dict[str, Any]] = []
    for keys, group in frame.groupby(group_cols, dropna=False, sort=True):
        first = group.iloc[0].to_dict()
        internal_values = group.get("internal_match_id", pd.Series(dtype=object)).dropna()
        internal_match_id = internal_values.iloc[0] if not internal_values.empty else pd.NA
        has_internal = not pd.isna(internal_match_id)
        source = str(keys[0] or first.get("source") or "")
        source_fixture_id = str(keys[1] or first.get("source_fixture_id") or "")
        home_norm = str(keys[2] or first.get("home_team_norm_fixed") or "")
        away_norm = str(keys[3] or first.get("away_team_norm_fixed") or "")
        kickoff_utc = first.get("kickoff_utc")
        match_date = str(keys[5] or first.get("match_date_fixed") or "")
        research_fixture_id = (
            str(internal_match_id)
            if has_internal
            else _research_id(source, source_fixture_id, home_norm, away_norm, kickoff_utc, match_date)
        )
        rows.append(
            {
                "research_fixture_id": research_fixture_id,
                "source": source,
                "source_fixture_id": source_fixture_id,
                "kickoff_utc": kickoff_utc,
                "match_date": match_date,
                "competition": first.get("competition") or "FIFA World Cup",
                "season": first.get("season") or "2026",
                "tournament_stage": first.get("tournament_stage"),
                "home_team_raw": first.get("home_team_raw"),
                "away_team_raw": first.get("away_team_raw"),
                "home_team_norm": home_norm,
                "away_team_norm": away_norm,
                "neutral": _worldcup_neutral_default(first, home_norm, away_norm),
                "venue": first.get("venue"),
                "source_url": first.get("source_url"),
                "bookmakers_count": int(group["bookmaker"].dropna().astype(str).nunique()),
                "odds_rows_count": int(len(group)),
                "has_internal_match_id": bool(has_internal),
                "internal_match_id": internal_match_id,
                "result_1x2": pd.NA,
                "y_true": pd.NA,
                "diagnostic_only": True,
                "diagnostic_only_reason": "future_fixture_no_result",
            }
        )
    return pd.DataFrame(rows, columns=columns).sort_values(["match_date", "home_team_norm", "away_team_norm"])


def _team_norm(value: Any, fallback: Any, aliases: dict[str, str]) -> str:
    text = "" if value is None or pd.isna(value) else str(value).strip()
    if text and text.casefold() not in {"nan", "<na>"}:
        return canonicalize_team(text, aliases)
    return canonicalize_team(str(fallback or ""), aliases)


def _research_id(
    source: str,
    source_fixture_id: str,
    home: str,
    away: str,
    kickoff_utc: Any,
    match_date: str,
) -> str:
    key = "|".join(str(item or "") for item in (source, source_fixture_id, home, away, kickoff_utc, match_date))
    digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]
    return f"wc2026_odds_{digest}"


def _date_string(value: Any) -> str | None:
    parsed = pd.to_datetime(value, errors="coerce", utc=True)
    if pd.isna(parsed):
        return None
    return parsed.date().isoformat()


def _bool_or_default(value: Any, default: bool) -> bool:
    if value is None:
        return default
    try:
        if pd.isna(value):
            return default
    except TypeError:
        pass
    if isinstance(value, bool):
        return value
    text = str(value).strip().casefold()
    if text in {"1", "true", "yes", "y"}:
        return True
    if text in {"0", "false", "no", "n"}:
        return False
    return default


def _worldcup_neutral_default(row: dict[str, Any], home_norm: str, away_norm: str) -> bool:
    """Default unknown World Cup venues to neutral, except host-country fixtures."""

    explicit = row.get("neutral")
    venue_signal = any(
        row.get(column) is not None and not pd.isna(row.get(column)) and str(row.get(column)).strip()
        for column in ("venue", "city", "country")
    )
    if venue_signal:
        return _bool_or_default(explicit, True)
    if home_norm in HOST_COUNTRIES_2026 or away_norm in HOST_COUNTRIES_2026:
        return False
    if str(row.get("source") or "").casefold() == "theoddsapi":
        return True
    return _bool_or_default(explicit, True)


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


if __name__ == "__main__":
    raise SystemExit(main())
