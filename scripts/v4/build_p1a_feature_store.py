"""Build the versioned P1A point-in-time match feature store.

All historical features are computed from observations strictly older than the
match date.  Matches sharing a calendar date are evaluated as one batch because
the source dataset has no kickoff time; this prevents accidental same-day
ordering leakage.  Current market snapshots remain present only as explicitly
forecast-only context.
"""

from __future__ import annotations

import argparse
import math
import sys
from bisect import bisect_left
from collections import defaultdict
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common import (  # noqa: E402
    importance_k_factor,
    normalize_team,
    points_for,
    result_label,
    write_metadata,
)

MATCHES_PATH = PROJECT_ROOT / "data" / "processed" / "v4" / "international_matches_clean.csv"
FIFA_PATH = PROJECT_ROOT / "data" / "processed" / "v4" / "fifa_rankings_asof.csv"
MARKET_PATH = PROJECT_ROOT / "data" / "processed" / "v4" / "team_squad_market_asof_features.csv"
XG_SHOTS_PATH = PROJECT_ROOT / "data" / "processed" / "enrichment" / "statsbomb_shots_xg.csv"
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed" / "v4_2"
OUTPUT_PATH = OUTPUT_DIR / "match_feature_store_p1a_asof.csv"

CONFEDERATION_TOKENS = (
    "africa cup",
    "afcon",
    "asian cup",
    "copa america",
    "gold cup",
    "uefa euro",
    "european championship",
    "ofc nations cup",
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the strict point-in-time P1A feature store.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    inputs = [MATCHES_PATH, FIFA_PATH, MARKET_PATH, XG_SHOTS_PATH]
    if args.dry_run:
        print(
            {
                "dry_run": True,
                "inputs": [path.relative_to(PROJECT_ROOT).as_posix() for path in inputs],
                "output": OUTPUT_PATH.relative_to(PROJECT_ROOT).as_posix(),
                "strict_cutoff": "source_event_date < match_date",
                "same_day_policy": "batch_before_update",
            }
        )
        return
    if OUTPUT_PATH.exists() and not args.force:
        print(f"exists: {OUTPUT_PATH.relative_to(PROJECT_ROOT).as_posix()} (use --force to overwrite candidate)")
        return
    matches = pd.read_csv(MATCHES_PATH, low_memory=False)
    fifa = pd.read_csv(FIFA_PATH, low_memory=False) if FIFA_PATH.exists() else pd.DataFrame()
    market = pd.read_csv(MARKET_PATH, low_memory=False) if MARKET_PATH.exists() else pd.DataFrame()
    shots = pd.read_csv(XG_SHOTS_PATH, low_memory=False) if XG_SHOTS_PATH.exists() else pd.DataFrame()
    store = build_feature_store(matches, fifa, market, shots)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    store.to_csv(OUTPUT_PATH, index=False, encoding="utf-8")
    write_metadata(
        "match_feature_store_p1a_asof",
        OUTPUT_PATH,
        "repo_local_existing_data",
        "data/processed/v4/international_matches_clean.csv",
        False,
        len(store),
        "Strict date cutoff; same-date matches are batched. FIFA is historical as-of; StatsBomb xG is match-level as-of; market is forecast-only and excluded from historical training.",
        extra={
            "feature_set_version": "p1a_asof_v1",
            "strict_cutoff": "source_event_date < match_date",
            "same_day_policy": "batch_before_update",
            "historical_training_excludes": ["market_current_snapshot"],
        },
    )
    print(f"written: {OUTPUT_PATH.relative_to(PROJECT_ROOT).as_posix()} rows={len(store)} columns={len(store.columns)}")


def build_feature_store(
    matches: pd.DataFrame,
    fifa: pd.DataFrame | None = None,
    market: pd.DataFrame | None = None,
    shots: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Return one P1A row per match using only information from prior dates."""
    frame = matches.copy()
    frame["match_date_parsed"] = pd.to_datetime(frame["match_date"], errors="coerce")
    frame = (
        frame.dropna(subset=["match_date_parsed", "home_team", "away_team", "home_score", "away_score"])
        .sort_values(["match_date_parsed", "home_team", "away_team", "home_score", "away_score"])
        .reset_index(drop=True)
    )
    fifa_history = build_fifa_history(fifa if fifa is not None else pd.DataFrame())
    market_lookup = build_market_lookup(market if market is not None else pd.DataFrame())
    xg_history = build_xg_history(shots if shots is not None else pd.DataFrame())

    histories: dict[str, list[dict[str, Any]]] = defaultdict(list)
    ratings: dict[str, float] = defaultdict(lambda: 1500.0)
    rows: list[dict[str, Any]] = []
    match_id = 0

    for date, date_matches in frame.groupby("match_date_parsed", sort=True):
        pending_history: list[tuple[str, dict[str, Any]]] = []
        rating_deltas: dict[str, float] = defaultdict(float)
        for match in date_matches.to_dict("records"):
            match_id += 1
            home = str(match["home_team"])
            away = str(match["away_team"])
            home_key = normalize_team(home)
            away_key = normalize_team(away)
            neutral = _as_bool(match.get("neutral"), default=True)
            importance = str(match.get("match_importance") or classify_importance(match.get("tournament")))
            home_advantage = 0.0 if neutral else 50.0
            elo_home = float(ratings[home_key])
            elo_away = float(ratings[away_key])
            elo_diff = elo_home + home_advantage - elo_away
            expected_home = 1.0 / (1.0 + 10.0 ** (-elo_diff / 400.0))
            expected_away = 1.0 - expected_home

            home_features = team_form_features(histories[home_key], pd.Timestamp(date))
            away_features = team_form_features(histories[away_key], pd.Timestamp(date))
            home_fifa = fifa_asof(fifa_history, home_key, pd.Timestamp(date))
            away_fifa = fifa_asof(fifa_history, away_key, pd.Timestamp(date))
            home_market = market_lookup.get(home_key, {})
            away_market = market_lookup.get(away_key, {})
            home_xg = xg_asof(xg_history, home_key, pd.Timestamp(date))
            away_xg = xg_asof(xg_history, away_key, pd.Timestamp(date))

            tournament = str(match.get("tournament") or "")
            is_friendly = importance == "friendly" or _as_bool(match.get("is_friendly"), False)
            is_qualifier = importance == "qualifier" or _as_bool(match.get("is_qualifier"), False)
            is_major = importance == "major_tournament" or _as_bool(match.get("is_major_tournament"), False)
            is_confed = is_confederation_tournament(tournament)
            has_form = bool(home_features["matches_available"] >= 5 and away_features["matches_available"] >= 5)
            has_fifa = bool(home_fifa and away_fifa and _present(home_fifa.get("points")) and _present(away_fifa.get("points")))
            has_market = bool(_present(home_market.get("market_value_total")) and _present(away_market.get("market_value_total")))
            has_xg = bool(home_xg["matches"] > 0 and away_xg["matches"] > 0)
            quality_score = round(0.40 + 0.35 * has_form + 0.15 * has_fifa + 0.10 * has_xg, 4)
            coverage_tier = "strong" if quality_score >= 0.80 else "moderate" if quality_score >= 0.60 else "limited"
            missing = [name for name, available in (("form", has_form), ("fifa", has_fifa), ("xg", has_xg)) if not available]

            row: dict[str, Any] = {
                "match_id": match_id,
                "match_date": pd.Timestamp(date).date().isoformat(),
                "home_team": home,
                "away_team": away,
                "home_score": int(match["home_score"]),
                "away_score": int(match["away_score"]),
                "result": result_label(match["home_score"], match["away_score"]),
                "tournament": tournament,
                "match_importance": importance,
                "neutral": neutral,
                "source": match.get("source"),
                "elo_pre_home": round(elo_home, 6),
                "elo_pre_away": round(elo_away, 6),
                "elo_diff_pre": round(elo_diff, 6),
                "elo_expected_home_pre": round(expected_home, 8),
                "has_elo": True,
                "is_friendly": bool(is_friendly),
                "is_qualifier": bool(is_qualifier),
                "is_major_tournament": bool(is_major),
                "is_confederation_tournament": bool(is_confed),
                "competition_weight": competition_weight(importance, is_confed),
            }
            _add_side_features(row, "home", home_features)
            _add_side_features(row, "away", away_features)
            row.update(
                {
                    "fifa_rank_home_pre": home_fifa.get("rank"),
                    "fifa_rank_away_pre": away_fifa.get("rank"),
                    "fifa_rank_diff": _difference(home_fifa.get("rank"), away_fifa.get("rank")),
                    "fifa_points_home_pre": home_fifa.get("points"),
                    "fifa_points_away_pre": away_fifa.get("points"),
                    "fifa_points_diff": _difference(home_fifa.get("points"), away_fifa.get("points")),
                    "fifa_ranking_date_home": home_fifa.get("ranking_date"),
                    "fifa_ranking_date_away": away_fifa.get("ranking_date"),
                    "fifa_rank_missing_flag": not (_present(home_fifa.get("rank")) and _present(away_fifa.get("rank"))),
                    "fifa_points_missing_flag": not (_present(home_fifa.get("points")) and _present(away_fifa.get("points"))),
                    "market_value_total_home": home_market.get("market_value_total"),
                    "market_value_total_away": away_market.get("market_value_total"),
                    "market_value_median_home": home_market.get("market_value_median"),
                    "market_value_median_away": away_market.get("market_value_median"),
                    "market_value_top26_home": home_market.get("market_value_top26"),
                    "market_value_top26_away": away_market.get("market_value_top26"),
                    "market_coverage_flag": has_market,
                    "market_snapshot_date_home": home_market.get("snapshot_date"),
                    "market_snapshot_date_away": away_market.get("snapshot_date"),
                    "current_snapshot_feature": has_market,
                    "market_historical_training_eligible": False,
                    "xg_for_asof_home": home_xg["xg_for"],
                    "xg_against_asof_home": home_xg["xg_against"],
                    "xg_diff_asof_home": home_xg["xg_diff"],
                    "shots_for_asof_home": home_xg["shots_for"],
                    "xg_for_asof_away": away_xg["xg_for"],
                    "xg_against_asof_away": away_xg["xg_against"],
                    "xg_diff_asof_away": away_xg["xg_diff"],
                    "shots_for_asof_away": away_xg["shots_for"],
                    "xg_matches_home": home_xg["matches"],
                    "xg_matches_away": away_xg["matches"],
                    "xg_cutoff_home": home_xg["cutoff"],
                    "xg_cutoff_away": away_xg["cutoff"],
                    "xg_coverage_flag": has_xg,
                    "xg_source": "StatsBomb Open Data match-level prior matches" if has_xg else "missing",
                    "has_fifa": has_fifa,
                    "has_form": has_form,
                    "has_market": has_market,
                    "has_xg": has_xg,
                    "data_quality_score": quality_score,
                    "coverage_tier": coverage_tier,
                    "fallback_reason": ";".join(f"missing_{item}" for item in missing) if missing else "none",
                    "strictly_before_match_cutoff": True,
                    "feature_set_version": "p1a_asof_v1",
                }
            )
            rows.append(row)

            home_score = int(match["home_score"])
            away_score = int(match["away_score"])
            actual_home = 1.0 if home_score > away_score else 0.5 if home_score == away_score else 0.0
            margin = abs(home_score - away_score)
            margin_multiplier = 1.0 if margin <= 1 else 1.25 if margin == 2 else 1.5
            change = importance_k_factor(importance) * margin_multiplier * (actual_home - expected_home)
            rating_deltas[home_key] += change
            rating_deltas[away_key] -= change
            pending_history.extend(
                [
                    (
                        home_key,
                        history_event(date, home_score, away_score, elo_home, elo_away, expected_home, importance),
                    ),
                    (
                        away_key,
                        history_event(date, away_score, home_score, elo_away, elo_home, expected_away, importance),
                    ),
                ]
            )
        for team_key, delta in rating_deltas.items():
            ratings[team_key] += delta
        for team_key, event in pending_history:
            event["elo_post"] = float(ratings[team_key])
            histories[team_key].append(event)
    return pd.DataFrame(rows)


def history_event(
    date: pd.Timestamp,
    goals_for: int,
    goals_against: int,
    team_elo: float,
    opponent_elo: float,
    elo_expected: float,
    importance: str,
) -> dict[str, Any]:
    actual = 1.0 if goals_for > goals_against else 0.5 if goals_for == goals_against else 0.0
    expected_goals_for = 1.25 * math.exp((team_elo - opponent_elo) / 900.0)
    expected_goals_against = 1.25 * math.exp((opponent_elo - team_elo) / 900.0)
    return {
        "date": pd.Timestamp(date),
        "points": points_for(goals_for, goals_against),
        "goals_for": goals_for,
        "goals_against": goals_against,
        "opponent_elo": opponent_elo,
        "elo_expected": elo_expected,
        "actual_result_share": actual,
        "goals_for_vs_expected": goals_for - expected_goals_for,
        "goals_against_vs_expected": goals_against - expected_goals_against,
        "importance": importance,
    }


def team_form_features(history: list[dict[str, Any]], match_date: pd.Timestamp) -> dict[str, Any]:
    last5 = history[-5:]
    last10 = history[-10:]
    latest = history[-1] if history else None

    def total(field: str, values: list[dict[str, Any]]) -> float:
        return float(sum(float(row[field]) for row in values))

    def avg(field: str, values: list[dict[str, Any]]) -> float:
        return total(field, values) / len(values) if values else 0.0

    def weighted(field: str, values: list[dict[str, Any]]) -> float:
        if not values:
            return 0.0
        weights = [0.82 ** (len(values) - idx - 1) for idx in range(len(values))]
        return sum(float(row[field]) * weight for row, weight in zip(values, weights)) / sum(weights)

    competitive = [row for row in last10 if row["importance"] != "friendly"]
    friendly = [row for row in last10 if row["importance"] == "friendly"]
    weighted_points_10 = weighted("points", last10)
    weighted_gd_10 = weighted_goal_difference(last10)
    return {
        "last_5_points": total("points", last5),
        "last_10_points": total("points", last10),
        "goal_diff_last_10": total("goals_for", last10) - total("goals_against", last10),
        "average_opponent_elo_last_10": avg("opponent_elo", last10) if last10 else 1500.0,
        "weighted_points_last_5": weighted("points", last5),
        "weighted_points_last_10": weighted_points_10,
        "weighted_goal_diff_last_5": weighted_goal_difference(last5),
        "weighted_goal_diff_last_10": weighted_gd_10,
        "recency_weighted_form": weighted_points_10 + 0.35 * weighted_gd_10,
        "days_since_last_match": int((match_date - latest["date"]).days) if latest else pd.NA,
        "goals_for_last_5": total("goals_for", last5),
        "goals_against_last_5": total("goals_against", last5),
        "goals_for_last_10": total("goals_for", last10),
        "goals_against_last_10": total("goals_against", last10),
        "attack_form_last_10": avg("goals_for", last10),
        "defense_form_last_10": avg("goals_against", last10),
        "clean_sheet_rate_last_10": _rate(last10, lambda row: float(row["goals_against"]) == 0.0),
        "failed_to_score_rate_last_10": _rate(last10, lambda row: float(row["goals_for"]) == 0.0),
        "opponent_adjusted_points_last_10": sum(float(row["points"]) * float(row["opponent_elo"]) / 1500.0 for row in last10),
        "opponent_adjusted_goal_diff_last_10": sum((float(row["goals_for"]) - float(row["goals_against"])) * float(row["opponent_elo"]) / 1500.0 for row in last10),
        "result_vs_elo_expectation_last_10": avg_difference(last10, "actual_result_share", "elo_expected"),
        "goals_for_vs_expected_by_elo": avg("goals_for_vs_expected", last10),
        "goals_against_vs_expected_by_elo": avg("goals_against_vs_expected", last10),
        "competitive_only_form_last_10": avg("points", competitive),
        "friendly_only_form_last_10": avg("points", friendly),
        "matches_available": len(history),
        "form_cutoff": latest["date"].date().isoformat() if latest else None,
    }


def weighted_goal_difference(values: list[dict[str, Any]]) -> float:
    if not values:
        return 0.0
    weights = [0.82 ** (len(values) - idx - 1) for idx in range(len(values))]
    return sum((float(row["goals_for"]) - float(row["goals_against"])) * weight for row, weight in zip(values, weights)) / sum(weights)


def avg_difference(values: list[dict[str, Any]], left: str, right: str) -> float:
    return sum(float(row[left]) - float(row[right]) for row in values) / len(values) if values else 0.0


def _add_side_features(target: dict[str, Any], side: str, values: dict[str, Any]) -> None:
    for key, value in values.items():
        target[f"{key}_{side}"] = value


def build_fifa_history(fifa: pd.DataFrame) -> dict[str, dict[str, Any]]:
    if fifa.empty:
        return {}
    frame = fifa.copy()
    frame["ranking_date_parsed"] = pd.to_datetime(frame.get("ranking_date"), errors="coerce")
    frame["points"] = pd.to_numeric(frame.get("points"), errors="coerce")
    if "rank" not in frame.columns:
        frame["rank"] = pd.NA
    frame["rank"] = pd.to_numeric(frame["rank"], errors="coerce")
    derived = frame.groupby("ranking_date_parsed")["points"].rank(method="min", ascending=False)
    frame["rank"] = frame["rank"].fillna(derived)
    frame = frame.dropna(subset=["ranking_date_parsed", "team_normalized"]).sort_values("ranking_date_parsed")
    output: dict[str, dict[str, Any]] = {}
    for key, group in frame.groupby("team_normalized"):
        records = group.to_dict("records")
        output[str(key)] = {"dates": [pd.Timestamp(row["ranking_date_parsed"]) for row in records], "rows": records}
    return output


def fifa_asof(history: dict[str, dict[str, Any]], team_key: str, match_date: pd.Timestamp) -> dict[str, Any]:
    item = history.get(team_key)
    if not item:
        return {}
    idx = bisect_left(item["dates"], match_date) - 1
    if idx < 0:
        return {}
    row = item["rows"][idx]
    return {
        "rank": _nullable_float(row.get("rank")),
        "points": _nullable_float(row.get("points")),
        "ranking_date": pd.Timestamp(row["ranking_date_parsed"]).date().isoformat(),
    }


def build_market_lookup(market: pd.DataFrame) -> dict[str, dict[str, Any]]:
    if market.empty:
        return {}
    output: dict[str, dict[str, Any]] = {}
    for row in market.to_dict("records"):
        key = normalize_team(row.get("team_normalized") or row.get("team"))
        if not key:
            continue
        output[key] = {
            "market_value_total": _nullable_float(row.get("squad_market_value_asof")),
            "market_value_median": _nullable_float(row.get("median_market_value_asof")),
            "market_value_top26": _nullable_float(row.get("top26_market_value_asof")),
            "snapshot_date": _date_or_none(row.get("last_updated")),
        }
    return output


def build_xg_history(shots: pd.DataFrame) -> dict[str, dict[str, Any]]:
    if shots.empty:
        return {}
    frame = shots.copy()
    frame["match_date_parsed"] = pd.to_datetime(frame.get("match_date"), errors="coerce")
    frame["statsbomb_xg"] = pd.to_numeric(frame.get("statsbomb_xg"), errors="coerce").fillna(0.0)
    frame = frame.dropna(subset=["match_date_parsed", "match_id", "team_name"])
    match_info = frame.groupby("match_id").agg(
        match_date=("match_date_parsed", "first"),
        home_team=("home_team", "first"),
        away_team=("away_team", "first"),
    )
    attacking = frame.groupby(["match_id", "team_name"]).agg(xg_for=("statsbomb_xg", "sum"), shots_for=("event_id", "count")).reset_index()
    by_match_team = {(row.match_id, normalize_team(row.team_name)): row for row in attacking.itertuples(index=False)}
    team_rows: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for match_id, info in match_info.iterrows():
        home_key = normalize_team(info["home_team"])
        away_key = normalize_team(info["away_team"])
        home_attack = by_match_team.get((match_id, home_key))
        away_attack = by_match_team.get((match_id, away_key))
        home_xg = float(home_attack.xg_for) if home_attack is not None else 0.0
        away_xg = float(away_attack.xg_for) if away_attack is not None else 0.0
        home_shots = int(home_attack.shots_for) if home_attack is not None else 0
        away_shots = int(away_attack.shots_for) if away_attack is not None else 0
        team_rows[home_key].append({"date": pd.Timestamp(info["match_date"]), "xg_for": home_xg, "xg_against": away_xg, "shots_for": home_shots})
        team_rows[away_key].append({"date": pd.Timestamp(info["match_date"]), "xg_for": away_xg, "xg_against": home_xg, "shots_for": away_shots})
    output: dict[str, dict[str, Any]] = {}
    for key, records in team_rows.items():
        records.sort(key=lambda row: row["date"])
        output[key] = {"dates": [row["date"] for row in records], "rows": records}
    return output


def xg_asof(history: dict[str, dict[str, Any]], team_key: str, match_date: pd.Timestamp) -> dict[str, Any]:
    item = history.get(team_key)
    if not item:
        return {"xg_for": 0.0, "xg_against": 0.0, "xg_diff": 0.0, "shots_for": 0.0, "matches": 0, "cutoff": None}
    end = bisect_left(item["dates"], match_date)
    rows = item["rows"][:end][-10:]
    if not rows:
        return {"xg_for": 0.0, "xg_against": 0.0, "xg_diff": 0.0, "shots_for": 0.0, "matches": 0, "cutoff": None}
    xg_for = sum(float(row["xg_for"]) for row in rows) / len(rows)
    xg_against = sum(float(row["xg_against"]) for row in rows) / len(rows)
    shots_for = sum(float(row["shots_for"]) for row in rows) / len(rows)
    return {
        "xg_for": round(xg_for, 6),
        "xg_against": round(xg_against, 6),
        "xg_diff": round(xg_for - xg_against, 6),
        "shots_for": round(shots_for, 6),
        "matches": len(rows),
        "cutoff": rows[-1]["date"].date().isoformat(),
    }


def classify_importance(tournament: Any) -> str:
    text = str(tournament or "").casefold()
    if "friendly" in text:
        return "friendly"
    if "qualif" in text:
        return "qualifier"
    if "nations league" in text:
        return "competitive"
    if any(token in text for token in ("world cup", *CONFEDERATION_TOKENS)):
        return "major_tournament"
    return "other"


def is_confederation_tournament(tournament: str) -> bool:
    text = str(tournament).casefold()
    return any(token in text for token in CONFEDERATION_TOKENS)


def competition_weight(importance: str, is_confed: bool) -> float:
    if importance == "friendly":
        return 0.50
    if importance == "qualifier":
        return 1.00
    if is_confed:
        return 1.15
    if importance == "major_tournament":
        return 1.25
    if importance == "competitive":
        return 1.05
    return 0.80


def _rate(values: list[dict[str, Any]], predicate: Any) -> float:
    return sum(1 for row in values if predicate(row)) / len(values) if values else 0.0


def _as_bool(value: Any, default: bool) -> bool:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().casefold() in {"true", "1", "yes", "y"}


def _present(value: Any) -> bool:
    return value is not None and not pd.isna(value)


def _difference(left: Any, right: Any) -> float | None:
    return float(left) - float(right) if _present(left) and _present(right) else None


def _nullable_float(value: Any) -> float | None:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(parsed) else parsed


def _date_or_none(value: Any) -> str | None:
    parsed = pd.to_datetime(value, errors="coerce")
    return None if pd.isna(parsed) else parsed.date().isoformat()


if __name__ == "__main__":
    main()
