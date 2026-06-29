"""Build fixture-level and feature-dump reports for World Cup EV candidates.

Offline audit only. This does not place bets and does not touch production.
"""

from __future__ import annotations

import argparse
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.backtests.backtest_worldcup_market_edge_v4_1 import prepare_worldcup_market_rows  # noqa: E402
from src.odds.ev import expected_value  # noqa: E402


DEFAULT_CANDIDATES = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_2026_paper_tracking_candidates.csv"
)
DEFAULT_FEATURES = PROJECT_ROOT / "data" / "processed" / "features" / "v4_1_future_features_from_odds.csv"
DEFAULT_PREDICTIONS = (
    PROJECT_ROOT / "data" / "processed" / "predictions" / "v4_1_predictions_worldcup_odds_fixtures_asof.csv"
)
DEFAULT_ODDS = PROJECT_ROOT / "data" / "processed" / "odds" / "worldcup_odds_feature_store_asof.csv"
DEFAULT_OUTPUT = PROJECT_ROOT / "reports" / "worldcup_2026_fixture_level_candidates.md"
DEFAULT_FIXTURE_OUTPUT = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_2026_fixture_level_candidates.csv"
)
DEFAULT_FEATURE_DUMP = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_2026_candidate_feature_dump.csv"
)
OUTCOMES = ("home", "draw", "away")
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
    parser = argparse.ArgumentParser(description="Build fixture-level candidate audit report.")
    parser.add_argument("--candidates", default=str(DEFAULT_CANDIDATES))
    parser.add_argument("--features", default=str(DEFAULT_FEATURES))
    parser.add_argument("--predictions", default=str(DEFAULT_PREDICTIONS))
    parser.add_argument("--odds", default=str(DEFAULT_ODDS))
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--fixture-output", default=str(DEFAULT_FIXTURE_OUTPUT))
    parser.add_argument("--feature-dump-output", default=str(DEFAULT_FEATURE_DUMP))
    parser.add_argument("--novig-method", default="shin", choices=["mult", "multiplicative", "shin", "power"])
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    candidates = _read_csv(_resolve(args.candidates))
    features = _read_csv(_resolve(args.features))
    predictions = _read_csv(_resolve(args.predictions))
    odds = _read_csv(_resolve(args.odds))
    fixture_rows, feature_dump = build_fixture_candidate_outputs(
        candidates,
        features,
        predictions,
        odds,
        novig_method=args.novig_method,
    )
    output = _resolve(args.output)
    fixture_output = _resolve(args.fixture_output)
    feature_dump_output = _resolve(args.feature_dump_output)
    output.parent.mkdir(parents=True, exist_ok=True)
    fixture_output.parent.mkdir(parents=True, exist_ok=True)
    feature_dump_output.parent.mkdir(parents=True, exist_ok=True)
    fixture_rows.to_csv(fixture_output, index=False, encoding="utf-8")
    feature_dump.to_csv(feature_dump_output, index=False, encoding="utf-8")
    output.write_text(render_fixture_candidate_report(fixture_rows, feature_dump), encoding="utf-8")
    print(f"written: {output}")
    print(f"written: {fixture_output} rows={len(fixture_rows)}")
    print(f"written: {feature_dump_output} rows={len(feature_dump)}")
    return 0


def build_fixture_candidate_outputs(
    candidates: pd.DataFrame,
    features: pd.DataFrame,
    predictions: pd.DataFrame,
    odds: pd.DataFrame,
    *,
    novig_method: str = "shin",
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return fixture-level rows and one-row-per-candidate feature dump."""

    if candidates.empty:
        return pd.DataFrame(columns=_fixture_columns()), pd.DataFrame(columns=_feature_dump_columns())
    best_index = _multi_key_index(prepare_worldcup_market_rows(odds, price_mode="best", novig_method=novig_method))
    median_index = _multi_key_index(prepare_worldcup_market_rows(odds, price_mode="median", novig_method=novig_method))
    feature_index = _multi_key_index(features)
    prediction_index = _multi_key_index(predictions)
    feature_rows: list[dict[str, Any]] = []
    grouped: dict[str, list[dict[str, Any]]] = {}
    contexts: dict[str, dict[str, dict[str, Any]]] = {}
    for candidate in candidates.to_dict("records"):
        key = _fixture_key(candidate)
        prediction = _lookup(prediction_index, candidate)
        feature = _lookup(feature_index, candidate)
        best_market = _lookup(best_index, candidate)
        median_market = _lookup(median_index, candidate)
        contexts[key] = {"prediction": prediction, "feature": feature, "best": best_market, "median": median_market}
        grouped.setdefault(key, []).append(candidate)
        feature_rows.append(_feature_dump_row(candidate, prediction=prediction, feature=feature))
    fixture_rows = [
        _fixture_row(candidates_for_fixture, contexts[key], novig_method=novig_method)
        for key, candidates_for_fixture in grouped.items()
    ]
    return (
        pd.DataFrame(fixture_rows, columns=_fixture_columns()).sort_values(["match_date", "fixture"]),
        pd.DataFrame(feature_rows, columns=_feature_dump_columns()).sort_values(["match_date", "fixture", "outcome"]),
    )


def render_fixture_candidate_report(fixture_rows: pd.DataFrame, feature_dump: pd.DataFrame) -> str:
    """Render the fixture-level Markdown report."""

    classification_counts = _count_dict(fixture_rows, "candidate_classification")
    lines = [
        "# World Cup 2026 Fixture-Level Candidate Audit",
        "",
        "Offline audit only. These are paper-tracking candidates, not bets, not recommendations, and not realized edge.",
        "",
        "## Summary",
        "",
        _kv_table(
            {
                "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
                "fixture_rows": len(fixture_rows),
                "candidate_rows": len(feature_dump),
                "classification_counts": classification_counts,
                "diagnostic_only": True,
            }
        ),
        "",
        "## Fixture-Level Candidates",
        "",
        _fixture_table(fixture_rows),
        "",
        "## Feature Dump",
        "",
        f"Feature dump CSV: `{DEFAULT_FEATURE_DUMP.relative_to(PROJECT_ROOT)}`",
        "",
        "Includes the 9 v4.1 features, feature quality fields, fixture IDs, kickoff, team order, neutral flag, bookmaker, and price mode for each candidate.",
        "",
        "## Guardrails",
        "",
        "- No production endpoints are called.",
        "- No betting automation is generated.",
        "- No ROI/profit is calculated for these future/current fixtures.",
        "- `diagnostic_only=true` remains the interpretation frame.",
    ]
    return "\n".join(lines) + "\n"


def _fixture_row(
    candidates: list[dict[str, Any]],
    context: dict[str, dict[str, Any]],
    *,
    novig_method: str,
) -> dict[str, Any]:
    first = candidates[0]
    prediction = context.get("prediction", {})
    feature = context.get("feature", {})
    best = context.get("best", {})
    median = context.get("median", {})
    suffix = _novig_suffix(novig_method)
    candidate_outcomes = _ordered_outcomes([str(row.get("outcome") or "") for row in candidates])
    p_model = {outcome: _float_or_none(prediction.get(f"p_{outcome}_model")) for outcome in OUTCOMES}
    median_probs = {
        outcome: _float_or_none(median.get(f"p_{outcome}_novig_{suffix}")) for outcome in OUTCOMES
    }
    best_odds = {outcome: _float_or_none(best.get(f"odds_{outcome}")) for outcome in OUTCOMES}
    evs = {
        outcome: _ev(p_model[outcome], best_odds[outcome]) for outcome in OUTCOMES
    }
    market_favorite = _market_favorite(median_probs, best_odds)
    row = {
        "research_fixture_id": _first(first, prediction, feature, "research_fixture_id"),
        "source_fixture_id": _first(first, prediction, feature, "source_fixture_id"),
        "match_date": _first(first, prediction, feature, "match_date"),
        "kickoff_utc": _first(first, prediction, feature, "kickoff_utc"),
        "fixture": f"{_first(first, prediction, feature, 'home_team')} vs {_first(first, prediction, feature, 'away_team')}",
        "home_team": _first(first, prediction, feature, "home_team"),
        "away_team": _first(first, prediction, feature, "away_team"),
        "candidate_outcomes": ",".join(candidate_outcomes),
        "candidate_count": len(candidate_outcomes),
        "market_favorite": market_favorite,
        "candidate_classification": _candidate_classification(candidate_outcomes, market_favorite),
        "p_home_model": p_model["home"],
        "p_draw_model": p_model["draw"],
        "p_away_model": p_model["away"],
        "market_median_prob_home": median_probs["home"],
        "market_median_prob_draw": median_probs["draw"],
        "market_median_prob_away": median_probs["away"],
        "market_best_odds_home": best_odds["home"],
        "market_best_odds_draw": best_odds["draw"],
        "market_best_odds_away": best_odds["away"],
        "EV_home_best": evs["home"],
        "EV_draw_best": evs["draw"],
        "EV_away_best": evs["away"],
        "feature_quality_score": _float_or_none(feature.get("feature_quality_score")),
        "missing_feature_flags": feature.get("missing_feature_flags"),
        "is_neutral": _float_or_none(feature.get("is_neutral")),
        "price_modes_used": ",".join(sorted(set(str(row.get("price_mode") or "") for row in candidates))),
        "bookmakers_used": ",".join(sorted(set(str(row.get("bookmaker") or "") for row in candidates))),
        "diagnostic_only": True,
    }
    return row


def _feature_dump_row(
    candidate: dict[str, Any],
    *,
    prediction: dict[str, Any],
    feature: dict[str, Any],
) -> dict[str, Any]:
    row = {
        "candidate_id": candidate.get("candidate_id"),
        "research_fixture_id": _first(candidate, prediction, feature, "research_fixture_id"),
        "source_fixture_id": _first(candidate, prediction, feature, "source_fixture_id"),
        "internal_match_id": _first(candidate, prediction, feature, "internal_match_id"),
        "match_date": _first(candidate, prediction, feature, "match_date"),
        "kickoff_utc": _first(candidate, prediction, feature, "kickoff_utc"),
        "fixture": f"{_first(candidate, prediction, feature, 'home_team')} vs {_first(candidate, prediction, feature, 'away_team')}",
        "home_team": _first(candidate, prediction, feature, "home_team"),
        "away_team": _first(candidate, prediction, feature, "away_team"),
        "home_team_norm": feature.get("home_team_norm"),
        "away_team_norm": feature.get("away_team_norm"),
        "team_order": f"home={_first(candidate, prediction, feature, 'home_team')}|away={_first(candidate, prediction, feature, 'away_team')}",
        "outcome": candidate.get("outcome"),
        "bookmaker": candidate.get("bookmaker"),
        "price_mode": candidate.get("price_mode"),
        "model_prob": candidate.get("model_prob"),
        "odds_taken": candidate.get("odds_taken"),
        "ev": candidate.get("ev"),
        "edge_prob": candidate.get("edge_prob"),
        "p_home_model": prediction.get("p_home_model"),
        "p_draw_model": prediction.get("p_draw_model"),
        "p_away_model": prediction.get("p_away_model"),
        "feature_quality_score": _first(candidate, feature, "feature_quality_score"),
        "missing_feature_flags": _first(candidate, feature, "missing_feature_flags"),
        "neutral_flag": feature.get("is_neutral"),
        "diagnostic_only": True,
    }
    for column in FEATURE_COLUMNS:
        row[column] = feature.get(column)
    return row


def _candidate_classification(candidate_outcomes: list[str], market_favorite: str) -> str:
    if len(candidate_outcomes) > 1:
        return "multi_outcome_exposure"
    if not candidate_outcomes:
        return "underdog_edge"
    outcome = candidate_outcomes[0]
    if outcome == market_favorite:
        return "favorite_edge"
    if outcome == "draw":
        return "draw_edge"
    if {outcome, market_favorite} == {"home", "away"}:
        return "favorite_fade"
    return "underdog_edge"


def _market_favorite(median_probs: dict[str, float | None], best_odds: dict[str, float | None]) -> str:
    valid_probs = {key: value for key, value in median_probs.items() if value is not None}
    if valid_probs:
        return max(valid_probs.items(), key=lambda item: item[1])[0]
    valid_odds = {key: value for key, value in best_odds.items() if value is not None and value > 1.0}
    if valid_odds:
        return min(valid_odds.items(), key=lambda item: item[1])[0]
    return ""


def _fixture_table(frame: pd.DataFrame) -> str:
    columns = [
        "match_date",
        "fixture",
        "candidate_outcomes",
        "candidate_classification",
        "p_home_model",
        "p_draw_model",
        "p_away_model",
        "market_median_prob_home",
        "market_median_prob_draw",
        "market_median_prob_away",
        "market_best_odds_home",
        "market_best_odds_draw",
        "market_best_odds_away",
        "EV_home_best",
        "EV_draw_best",
        "EV_away_best",
    ]
    if frame.empty:
        return "_No fixture rows._"
    return _markdown_table(_round_report_columns(frame)[columns].to_dict("records"), columns)


def _kv_table(values: dict[str, Any]) -> str:
    return _markdown_table([{"metric": key, "value": value} for key, value in values.items()], ["metric", "value"])


def _markdown_table(rows: list[dict[str, Any]], columns: list[str]) -> str:
    if not rows:
        return "_No rows._"
    header = "| " + " | ".join(columns) + " |"
    separator = "| " + " | ".join("---" for _ in columns) + " |"
    body = []
    for row in rows:
        body.append("| " + " | ".join(_escape(row.get(column)) for column in columns) + " |")
    return "\n".join([header, separator, *body])


def _round_report_columns(frame: pd.DataFrame) -> pd.DataFrame:
    output = frame.copy()
    for column in output.columns:
        if column.startswith("p_") or column.startswith("market_") or column.startswith("EV_"):
            output[column] = pd.to_numeric(output[column], errors="coerce").round(6)
    return output


def _multi_key_index(frame: pd.DataFrame) -> dict[tuple[str, str], dict[str, Any]]:
    index: dict[tuple[str, str], dict[str, Any]] = {}
    if frame.empty:
        return index
    for row in frame.to_dict("records"):
        for column in ("research_fixture_id", "source_fixture_id", "internal_match_id", "match_id"):
            key = _normalize_key(row.get(column))
            if key and (column, key) not in index:
                index[(column, key)] = row
    return index


def _lookup(index: dict[tuple[str, str], dict[str, Any]], row: dict[str, Any]) -> dict[str, Any]:
    for column in ("research_fixture_id", "source_fixture_id", "internal_match_id", "match_id"):
        key = _normalize_key(row.get(column))
        if key and (column, key) in index:
            return index[(column, key)]
    return {}


def _fixture_key(row: dict[str, Any]) -> str:
    for column in ("research_fixture_id", "source_fixture_id", "internal_match_id", "match_id"):
        key = _normalize_key(row.get(column))
        if key:
            return f"{column}:{key}"
    return "|".join(str(row.get(column) or "") for column in ("match_date", "home_team", "away_team"))


def _ordered_outcomes(outcomes: list[str]) -> list[str]:
    present = {outcome.strip().casefold() for outcome in outcomes}
    return [outcome for outcome in OUTCOMES if outcome in present]


def _ev(model_prob: float | None, odds: float | None) -> float | None:
    if model_prob is None or odds is None:
        return None
    return expected_value(model_prob, odds)


def _first(*items: Any) -> Any:
    keys = []
    dicts = []
    for item in items:
        if isinstance(item, dict):
            dicts.append(item)
        else:
            keys.append(str(item))
    for row in dicts:
        for key in keys:
            value = row.get(key)
            if _normalize_key(value):
                return value
    return pd.NA


def _count_dict(frame: pd.DataFrame, column: str) -> dict[str, int]:
    if frame.empty or column not in frame.columns:
        return {}
    counts = frame[column].fillna("unknown").astype(str).value_counts()
    return {str(index): int(value) for index, value in counts.items()}


def _normalize_key(value: Any) -> str:
    try:
        if pd.isna(value):
            return ""
    except TypeError:
        pass
    text = str(value).strip()
    if not text or text.casefold() in {"nan", "none", "<na>"}:
        return ""
    numeric = pd.to_numeric(pd.Series([text]), errors="coerce").iloc[0]
    if not pd.isna(numeric) and float(numeric).is_integer():
        return str(int(numeric))
    return text


def _float_or_none(value: Any) -> float | None:
    try:
        if pd.isna(value):
            return None
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(parsed) or math.isinf(parsed):
        return None
    return parsed


def _novig_suffix(method: str) -> str:
    normalized = method.strip().casefold()
    if normalized in {"mult", "multiplicative"}:
        return "shin" if normalized == "" else "mult"
    return normalized


def _escape(value: Any) -> str:
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value).replace("|", "\\|").replace("\n", " ")


def _read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, low_memory=False)


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


def _fixture_columns() -> list[str]:
    return [
        "research_fixture_id",
        "source_fixture_id",
        "match_date",
        "kickoff_utc",
        "fixture",
        "home_team",
        "away_team",
        "candidate_outcomes",
        "candidate_count",
        "market_favorite",
        "candidate_classification",
        "p_home_model",
        "p_draw_model",
        "p_away_model",
        "market_median_prob_home",
        "market_median_prob_draw",
        "market_median_prob_away",
        "market_best_odds_home",
        "market_best_odds_draw",
        "market_best_odds_away",
        "EV_home_best",
        "EV_draw_best",
        "EV_away_best",
        "feature_quality_score",
        "missing_feature_flags",
        "is_neutral",
        "price_modes_used",
        "bookmakers_used",
        "diagnostic_only",
    ]


def _feature_dump_columns() -> list[str]:
    return [
        "candidate_id",
        "research_fixture_id",
        "source_fixture_id",
        "internal_match_id",
        "match_date",
        "kickoff_utc",
        "fixture",
        "home_team",
        "away_team",
        "home_team_norm",
        "away_team_norm",
        "team_order",
        "outcome",
        "bookmaker",
        "price_mode",
        "model_prob",
        "odds_taken",
        "ev",
        "edge_prob",
        "p_home_model",
        "p_draw_model",
        "p_away_model",
        *FEATURE_COLUMNS,
        "feature_quality_score",
        "missing_feature_flags",
        "neutral_flag",
        "diagnostic_only",
    ]


if __name__ == "__main__":
    raise SystemExit(main())
