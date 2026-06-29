"""Build v4.1 model features for future/current fixtures discovered from odds."""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.v4.common import normalize_team, points_for, safe_float  # noqa: E402


DEFAULT_FIXTURES = PROJECT_ROOT / "data" / "processed" / "odds" / "worldcup_future_fixtures_from_odds.csv"
DEFAULT_ELO = PROJECT_ROOT / "data" / "processed" / "v4" / "team_dynamic_elo_asof.csv"
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "processed" / "features" / "v4_1_future_features_from_odds.csv"
DEFAULT_AUDIT = PROJECT_ROOT / "data" / "processed" / "features" / "v4_1_future_features_from_odds_audit.csv"

FEATURE_COLUMNS = [
    "elo_diff",
    "form_points_diff",
    "form_goal_diff",
    "opponent_elo_diff",
    "rest_diff",
    "is_neutral",
    "is_friendly",
    "is_qualifier",
    "is_major_tournament",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build v4.1 future features from odds fixtures.")
    parser.add_argument("--fixtures", default=str(DEFAULT_FIXTURES))
    parser.add_argument("--elo", default=str(DEFAULT_ELO))
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--audit-output", default=str(DEFAULT_AUDIT))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    fixtures = _read_csv(_resolve(args.fixtures))
    elo = _read_csv(_resolve(args.elo))
    features, audit = build_future_features(fixtures, elo)
    output = _resolve(args.output)
    audit_output = _resolve(args.audit_output)
    output.parent.mkdir(parents=True, exist_ok=True)
    audit_output.parent.mkdir(parents=True, exist_ok=True)
    features.to_csv(output, index=False, encoding="utf-8")
    audit.to_csv(audit_output, index=False, encoding="utf-8")
    print(f"written: {output} rows={len(features)}")
    print(f"written: {audit_output} rows={len(audit)}")
    return 0


def build_future_features(
    fixtures: pd.DataFrame,
    elo_history: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build leakage-safe v4.1 features for future odds fixtures."""

    output_columns = [
        "research_fixture_id",
        "source_fixture_id",
        "internal_match_id",
        "kickoff_utc",
        "match_date",
        "home_team",
        "away_team",
        "home_team_norm",
        "away_team_norm",
        *FEATURE_COLUMNS,
        "feature_quality_score",
        "missing_feature_flags",
        "not_predictable",
        "diagnostic_only",
        "diagnostic_only_reason",
    ]
    if fixtures.empty:
        return pd.DataFrame(columns=output_columns), pd.DataFrame()
    history = _prepare_history(elo_history)
    rows: list[dict[str, Any]] = []
    audit_rows: list[dict[str, Any]] = []
    for fixture in fixtures.to_dict("records"):
        cutoff = _fixture_cutoff(fixture)
        home_key = normalize_team(fixture.get("home_team_norm") or fixture.get("home_team_raw"))
        away_key = normalize_team(fixture.get("away_team_norm") or fixture.get("away_team_raw"))
        home_state = _team_state(history, home_key, cutoff)
        away_state = _team_state(history, away_key, cutoff)
        flags = []
        quality = 1.0
        for side, state in (("home", home_state), ("away", away_state)):
            if state["elo_fallback"]:
                flags.append(f"{side}_elo_fallback_1500")
                quality -= 0.20
            if state["matches_available"] < 3:
                flags.append(f"{side}_limited_form_history")
                quality -= 0.10
            if state["days_since_last_match"] is None:
                flags.append(f"{side}_rest_fallback_30_days")
                quality -= 0.05
        quality = round(max(0.0, min(1.0, quality)), 6)
        not_predictable = quality < 0.50 or not home_key or not away_key
        row = {
            "research_fixture_id": fixture.get("research_fixture_id"),
            "source_fixture_id": fixture.get("source_fixture_id"),
            "internal_match_id": fixture.get("internal_match_id"),
            "kickoff_utc": fixture.get("kickoff_utc"),
            "match_date": fixture.get("match_date"),
            "home_team": fixture.get("home_team_raw"),
            "away_team": fixture.get("away_team_raw"),
            "home_team_norm": home_key,
            "away_team_norm": away_key,
            "elo_diff": (home_state["elo"] - away_state["elo"]) / 400.0,
            "form_points_diff": (home_state["last_10_points"] - away_state["last_10_points"]) / 30.0,
            "form_goal_diff": (home_state["goal_diff_last_10"] - away_state["goal_diff_last_10"]) / 30.0,
            "opponent_elo_diff": (
                home_state["average_opponent_elo_last_10"] - away_state["average_opponent_elo_last_10"]
            )
            / 400.0,
            "rest_diff": (
                math.log1p(max(home_state["days_since_last_match"] or 30.0, 0.0))
                - math.log1p(max(away_state["days_since_last_match"] or 30.0, 0.0))
            )
            / 4.0,
            "is_neutral": 1.0 if _bool_or_default(fixture.get("neutral"), True) else 0.0,
            "is_friendly": 0.0,
            "is_qualifier": 0.0,
            "is_major_tournament": 1.0,
            "feature_quality_score": quality,
            "missing_feature_flags": ";".join(flags),
            "not_predictable": bool(not_predictable),
            "diagnostic_only": True,
            "diagnostic_only_reason": "future_fixture_no_result;no_internal_match_id"
            if pd.isna(fixture.get("internal_match_id"))
            else "future_fixture_no_result",
        }
        rows.append(row)
        audit_rows.append(
            {
                "research_fixture_id": fixture.get("research_fixture_id"),
                "source_fixture_id": fixture.get("source_fixture_id"),
                "home_team_norm": home_key,
                "away_team_norm": away_key,
                "cutoff": cutoff.isoformat() if cutoff is not None else None,
                "home_matches_available": home_state["matches_available"],
                "away_matches_available": away_state["matches_available"],
                "feature_quality_score": quality,
                "not_predictable": bool(not_predictable),
                "missing_feature_flags": ";".join(flags),
            }
        )
    return pd.DataFrame(rows, columns=output_columns), pd.DataFrame(audit_rows)


def _prepare_history(elo_history: pd.DataFrame) -> pd.DataFrame:
    if elo_history.empty:
        return pd.DataFrame()
    frame = elo_history.copy()
    frame["match_date_parsed"] = pd.to_datetime(frame["match_date"], errors="coerce", utc=True)
    frame = frame.dropna(subset=["match_date_parsed"]).copy()
    frame["home_key"] = frame["home_team"].map(normalize_team)
    frame["away_key"] = frame["away_team"].map(normalize_team)
    return frame.sort_values("match_date_parsed")


def _team_state(history: pd.DataFrame, team_key: str, cutoff: pd.Timestamp | None) -> dict[str, Any]:
    if history.empty or not team_key or cutoff is None:
        return _fallback_state()
    prior = history[
        (history["match_date_parsed"] < cutoff)
        & ((history["home_key"] == team_key) | (history["away_key"] == team_key))
    ].sort_values("match_date_parsed")
    if prior.empty:
        return _fallback_state()
    latest = prior.iloc[-1].to_dict()
    latest_is_home = latest.get("home_key") == team_key
    elo = safe_float(latest.get("elo_post_home" if latest_is_home else "elo_post_away"), 1500.0)
    last_10 = prior.tail(10)
    points = 0
    goal_diff = 0
    opp_elos = []
    for match in last_10.to_dict("records"):
        is_home = match.get("home_key") == team_key
        gf = int(safe_float(match.get("home_score" if is_home else "away_score"), 0.0))
        ga = int(safe_float(match.get("away_score" if is_home else "home_score"), 0.0))
        points += points_for(gf, ga)
        goal_diff += gf - ga
        opp_elos.append(safe_float(match.get("elo_pre_away" if is_home else "elo_pre_home"), 1500.0))
    days_since = (cutoff - latest["match_date_parsed"]).total_seconds() / 86400.0
    return {
        "elo": elo,
        "last_10_points": float(points),
        "goal_diff_last_10": float(goal_diff),
        "average_opponent_elo_last_10": float(sum(opp_elos) / len(opp_elos)) if opp_elos else 1500.0,
        "days_since_last_match": max(float(days_since), 0.0),
        "matches_available": int(len(prior)),
        "elo_fallback": False,
    }


def _fallback_state() -> dict[str, Any]:
    return {
        "elo": 1500.0,
        "last_10_points": 0.0,
        "goal_diff_last_10": 0.0,
        "average_opponent_elo_last_10": 1500.0,
        "days_since_last_match": None,
        "matches_available": 0,
        "elo_fallback": True,
    }


def _fixture_cutoff(fixture: dict[str, Any]) -> pd.Timestamp | None:
    value = fixture.get("kickoff_utc") or fixture.get("match_date")
    parsed = pd.to_datetime(value, errors="coerce", utc=True)
    if pd.isna(parsed):
        return None
    return parsed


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


def _read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, low_memory=False)


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


if __name__ == "__main__":
    raise SystemExit(main())
