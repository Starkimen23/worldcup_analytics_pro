"""Audit World Cup EV candidates for sanity, robustness, and model-risk flags.

Offline research only. This script does not place bets and does not touch
production endpoints.
"""

from __future__ import annotations

import argparse
import math
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.backtests.backtest_worldcup_market_edge_v4_1 import prepare_worldcup_market_rows  # noqa: E402
from scripts.v4.common import normalize_team  # noqa: E402
from src.odds.ev import edge_probability, expected_value  # noqa: E402


DEFAULT_CANDIDATES = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_2026_paper_tracking_candidates.csv"
)
DEFAULT_FEATURES = PROJECT_ROOT / "data" / "processed" / "features" / "v4_1_future_features_from_odds.csv"
DEFAULT_PREDICTIONS = (
    PROJECT_ROOT / "data" / "processed" / "predictions" / "v4_1_predictions_worldcup_odds_fixtures_asof.csv"
)
DEFAULT_ODDS = PROJECT_ROOT / "data" / "processed" / "odds" / "worldcup_odds_feature_store_asof.csv"
DEFAULT_REPORT = PROJECT_ROOT / "reports" / "worldcup_2026_ev_candidates_audit.md"
DEFAULT_AUDIT = PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_2026_ev_candidates_audit.csv"
DEFAULT_FLAGS = PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_2026_ev_candidates_flags.csv"
HOST_COUNTRIES_2026 = {"canada", "mexico", "united states", "usa", "us", "united states of america"}
CRITICAL_FLAGS = {
    "possible_team_order_issue",
    "probabilities_not_sum_to_one",
    "missing_critical_features",
    "no_valid_market_median",
    "club_team_contamination",
    "odds_invalid",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit World Cup 2026 EV candidates.")
    parser.add_argument("--candidates", default=str(DEFAULT_CANDIDATES))
    parser.add_argument("--features", default=str(DEFAULT_FEATURES))
    parser.add_argument("--predictions", default=str(DEFAULT_PREDICTIONS))
    parser.add_argument("--odds", default=str(DEFAULT_ODDS))
    parser.add_argument("--output", default=str(DEFAULT_REPORT))
    parser.add_argument("--audit-output", default=str(DEFAULT_AUDIT))
    parser.add_argument("--flags-output", default=str(DEFAULT_FLAGS))
    parser.add_argument("--novig-method", default="shin", choices=["mult", "multiplicative", "shin", "power"])
    parser.add_argument("--ev-threshold", type=float, default=0.03)
    parser.add_argument("--edge-threshold", type=float, default=0.02)
    parser.add_argument("--min-odds", type=float, default=1.40)
    parser.add_argument("--max-odds", type=float, default=8.00)
    parser.add_argument("--min-bookmakers", type=int, default=3)
    parser.add_argument("--min-feature-quality", type=float, default=0.70)
    parser.add_argument("--outlier-gap-threshold", type=float, default=0.10)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    candidates = _read_csv(_resolve(args.candidates))
    features = _read_csv(_resolve(args.features))
    predictions = _read_csv(_resolve(args.predictions))
    odds = _read_csv(_resolve(args.odds))
    audit, flags, summary = build_candidate_audit(
        candidates,
        features,
        predictions,
        odds,
        novig_method=args.novig_method,
        ev_threshold=args.ev_threshold,
        edge_threshold=args.edge_threshold,
        min_odds=args.min_odds,
        max_odds=args.max_odds,
        min_bookmakers=args.min_bookmakers,
        min_feature_quality=args.min_feature_quality,
        outlier_gap_threshold=args.outlier_gap_threshold,
    )
    audit_output = _resolve(args.audit_output)
    flags_output = _resolve(args.flags_output)
    report_output = _resolve(args.output)
    audit_output.parent.mkdir(parents=True, exist_ok=True)
    flags_output.parent.mkdir(parents=True, exist_ok=True)
    report_output.parent.mkdir(parents=True, exist_ok=True)
    audit.to_csv(audit_output, index=False, encoding="utf-8")
    flags.to_csv(flags_output, index=False, encoding="utf-8")
    report_output.write_text(render_audit_report(audit, flags, summary), encoding="utf-8")
    print(f"written: {report_output}")
    print(f"written: {audit_output} rows={len(audit)}")
    print(f"written: {flags_output} rows={len(flags)}")
    return 0


def build_candidate_audit(
    candidates: pd.DataFrame,
    features: pd.DataFrame,
    predictions: pd.DataFrame,
    odds: pd.DataFrame,
    *,
    novig_method: str = "shin",
    ev_threshold: float = 0.03,
    edge_threshold: float = 0.02,
    min_odds: float = 1.40,
    max_odds: float = 8.00,
    min_bookmakers: int = 3,
    min_feature_quality: float = 0.70,
    outlier_gap_threshold: float = 0.10,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Return candidate audit rows, long-form flags, and summary metadata."""

    if candidates.empty:
        empty = pd.DataFrame(columns=_audit_columns())
        return empty, pd.DataFrame(columns=_flag_columns()), _summary(empty, pd.DataFrame())
    feature_index = _multi_key_index(features)
    prediction_index = _multi_key_index(predictions)
    raw_odds_index = _multi_key_index(_fixture_first_rows(odds))
    market_indexes = {
        mode: _multi_key_index(prepare_worldcup_market_rows(odds, price_mode=mode, novig_method=novig_method))
        for mode in ("best", "median", "average")
    }
    rows: list[dict[str, Any]] = []
    flag_rows: list[dict[str, Any]] = []
    for idx, candidate in enumerate(candidates.to_dict("records")):
        prediction = _lookup(prediction_index, candidate)
        feature = _lookup(feature_index, candidate)
        raw_odds = _lookup(raw_odds_index, candidate)
        markets = {mode: _lookup(index, candidate) for mode, index in market_indexes.items()}
        audit_row, candidate_flags = _audit_one_candidate(
            candidate,
            prediction=prediction,
            feature=feature,
            raw_odds=raw_odds,
            markets=markets,
            novig_method=novig_method,
            ev_threshold=ev_threshold,
            edge_threshold=edge_threshold,
            min_odds=min_odds,
            max_odds=max_odds,
            min_bookmakers=min_bookmakers,
            min_feature_quality=min_feature_quality,
            outlier_gap_threshold=outlier_gap_threshold,
            fallback_number=idx + 1,
        )
        rows.append(audit_row)
        for flag, severity in candidate_flags:
            flag_rows.append(
                {
                    "candidate_id": audit_row["candidate_id"],
                    "research_fixture_id": audit_row["research_fixture_id"],
                    "source_fixture_id": audit_row["source_fixture_id"],
                    "fixture": audit_row["fixture"],
                    "outcome": audit_row["outcome"],
                    "flag": flag,
                    "severity": severity,
                }
            )
    audit = pd.DataFrame(rows, columns=_audit_columns())
    flags = pd.DataFrame(flag_rows, columns=_flag_columns())
    return audit, flags, _summary(audit, flags)


def render_audit_report(audit: pd.DataFrame, flags: pd.DataFrame, summary: dict[str, Any]) -> str:
    """Render a conservative Markdown audit report."""

    lines = [
        "# World Cup 2026 EV Candidate Sanity Audit",
        "",
        "This is an offline model-risk audit for paper tracking candidates. It does not recommend bets and does not declare realized edge.",
        "",
        "## Executive Summary",
        "",
        _kv_table(
            {
                "generated_at": summary.get("generated_at"),
                "total_candidates": summary.get("total_candidates"),
                "grade_counts": summary.get("grade_counts"),
                "robust_candidates": summary.get("robust_candidates"),
                "best_only_candidates": summary.get("best_only_candidates"),
                "candidates_rejected": summary.get("candidates_rejected"),
                "main_risk": summary.get("main_risk"),
                "diagnostic_only": True,
            }
        ),
        "",
        "## Top Candidates",
        "",
        _candidate_table(audit),
        "",
        "## Feature Audit",
        "",
        _kv_table(
            {
                "low_feature_quality": _flag_count(flags, "low_feature_quality"),
                "missing_or_fallback_features": _flag_count(flags, "missing_or_fallback_features"),
                "missing_critical_features": _flag_count(flags, "missing_critical_features"),
                "extreme_elo_diff": _flag_count(flags, "extreme_elo_diff"),
                "extreme_form_diff": _flag_count(flags, "extreme_form_diff"),
                "extreme_rest_diff": _flag_count(flags, "extreme_rest_diff"),
            }
        ),
        "",
        "## Market Audit",
        "",
        _kv_table(
            {
                "bookmakers_detected_max": _max_or_zero(audit.get("num_bookmakers")),
                "candidate_bookmakers": _count_dict(audit, "bookmaker"),
                "best_price_outlier": _flag_count(flags, "best_price_outlier"),
                "best_only_candidate": int((audit.get("robustness_class") == "best_only_candidate").sum()) if not audit.empty else 0,
                "weak_market_support": _flag_count(flags, "weak_market_support"),
                "low_bookmaker_count": _flag_count(flags, "low_bookmaker_count"),
            }
        ),
        "",
        "## Actionable Conclusion",
        "",
        "- Paper track all candidates for process data.",
        "- Paper track only A/B for primary monitoring.",
        "- Manual review C candidates before trusting them.",
        "- Ignore D/REJECT for signal interpretation unless manual review clears the issue.",
        "- No realized ROI or final CLV is available for these future/current fixtures.",
    ]
    return "\n".join(lines) + "\n"


def _audit_one_candidate(
    candidate: dict[str, Any],
    *,
    prediction: dict[str, Any],
    feature: dict[str, Any],
    raw_odds: dict[str, Any],
    markets: dict[str, dict[str, Any]],
    novig_method: str,
    ev_threshold: float,
    edge_threshold: float,
    min_odds: float,
    max_odds: float,
    min_bookmakers: int,
    min_feature_quality: float,
    outlier_gap_threshold: float,
    fallback_number: int,
) -> tuple[dict[str, Any], list[tuple[str, str]]]:
    outcome = str(candidate.get("outcome") or "").strip().casefold()
    candidate_id = str(candidate.get("candidate_id") or f"candidate_{fallback_number}")
    home_team = _first(candidate, prediction, raw_odds, "home_team", "home_team_raw")
    away_team = _first(candidate, prediction, raw_odds, "away_team", "away_team_raw")
    model_probs = {
        "home": _float_or_none(prediction.get("p_home_model")),
        "draw": _float_or_none(prediction.get("p_draw_model")),
        "away": _float_or_none(prediction.get("p_away_model")),
    }
    if model_probs[outcome] is None:
        model_probs[outcome] = _float_or_none(candidate.get("model_prob"))
    model_prob = model_probs.get(outcome)
    probability_sum = sum(value for value in model_probs.values() if value is not None)
    max_prob = max((value for value in model_probs.values() if value is not None), default=None)
    market_values = {
        mode: _market_values(markets.get(mode, {}), outcome, novig_method)
        for mode in ("best", "median", "average")
    }
    if market_values["best"]["odds"] is None:
        market_values["best"]["odds"] = _float_or_none(candidate.get("odds_taken"))
        market_values["best"]["market_prob"] = _float_or_none(candidate.get("market_prob_novig"))
    for mode, values in market_values.items():
        values["ev"] = _ev(model_prob, values["odds"])
        values["edge"] = _edge(model_prob, values["market_prob"])
    odds_best = market_values["best"]["odds"]
    odds_median = market_values["median"]["odds"]
    odds_average = market_values["average"]["odds"]
    best_vs_median_gap = _relative_gap(odds_best, odds_median)
    best_vs_average_gap = _relative_gap(odds_best, odds_average)
    num_bookmakers = int(
        _float_or_none(candidate.get("num_bookmakers"))
        or _float_or_none(markets.get("best", {}).get("num_bookmakers"))
        or 0
    )
    quality_values = [
        value
        for value in (
            _float_or_none(candidate.get("feature_quality_score")),
            _float_or_none(feature.get("feature_quality_score")),
        )
        if value is not None
    ]
    feature_quality = min(quality_values) if quality_values else 0.0
    flags = _candidate_flags(
        candidate,
        prediction=prediction,
        feature=feature,
        raw_odds=raw_odds,
        model_probs=model_probs,
        probability_sum=probability_sum,
        max_prob=max_prob,
        outcome=outcome,
        model_prob=model_prob,
        odds_best=odds_best,
        odds_median=odds_median,
        odds_average=odds_average,
        num_bookmakers=num_bookmakers,
        feature_quality=feature_quality,
        best_vs_median_gap=best_vs_median_gap,
        best_vs_average_gap=best_vs_average_gap,
        min_odds=min_odds,
        max_odds=max_odds,
        min_bookmakers=min_bookmakers,
        min_feature_quality=min_feature_quality,
        outlier_gap_threshold=outlier_gap_threshold,
    )
    flag_names = [flag for flag, _severity in flags]
    robustness_class = _robustness_class(
        flags=flag_names,
        ev_best=market_values["best"]["ev"],
        ev_median=market_values["median"]["ev"],
        ev_average=market_values["average"]["ev"],
        edge_best=market_values["best"]["edge"],
        edge_median=market_values["median"]["edge"],
        edge_average=market_values["average"]["edge"],
        ev_threshold=ev_threshold,
        edge_threshold=edge_threshold,
    )
    grade = _candidate_grade(robustness_class, flag_names, feature_quality)
    row = {
        "candidate_id": candidate_id,
        "research_fixture_id": _first(candidate, prediction, feature, "research_fixture_id"),
        "source_fixture_id": _first(candidate, prediction, feature, raw_odds, "source_fixture_id"),
        "internal_match_id": _first(candidate, prediction, feature, raw_odds, "internal_match_id"),
        "match_date": _first(candidate, prediction, raw_odds, "match_date"),
        "kickoff_utc": _first(candidate, prediction, raw_odds, "kickoff_utc"),
        "fixture": f"{home_team} vs {away_team}",
        "home_team": home_team,
        "away_team": away_team,
        "outcome": outcome,
        "bookmaker": candidate.get("bookmaker"),
        "num_bookmakers": num_bookmakers,
        "model_prob": model_prob,
        "p_home_model": model_probs["home"],
        "p_draw_model": model_probs["draw"],
        "p_away_model": model_probs["away"],
        "probability_sum": probability_sum,
        "max_prob": max_prob,
        "odds_taken": _float_or_none(candidate.get("odds_taken")),
        "odds_best": odds_best,
        "odds_median": odds_median,
        "odds_average": odds_average,
        "market_prob_best": market_values["best"]["market_prob"],
        "market_prob_median": market_values["median"]["market_prob"],
        "market_prob_average": market_values["average"]["market_prob"],
        "EV_best": market_values["best"]["ev"],
        "EV_median": market_values["median"]["ev"],
        "EV_average": market_values["average"]["ev"],
        "edge_best": market_values["best"]["edge"],
        "edge_median": market_values["median"]["edge"],
        "edge_average": market_values["average"]["edge"],
        "best_vs_median_gap": best_vs_median_gap,
        "best_vs_average_gap": best_vs_average_gap,
        "elo_diff": _float_or_none(feature.get("elo_diff")),
        "form_points_diff": _float_or_none(feature.get("form_points_diff")),
        "form_goal_diff": _float_or_none(feature.get("form_goal_diff")),
        "opponent_elo_diff": _float_or_none(feature.get("opponent_elo_diff")),
        "rest_diff": _float_or_none(feature.get("rest_diff")),
        "is_neutral": _float_or_none(feature.get("is_neutral")),
        "is_major_tournament": _float_or_none(feature.get("is_major_tournament")),
        "feature_quality_score": feature_quality,
        "missing_feature_flags": _first(candidate, feature, "missing_feature_flags"),
        "swapped_teams": _first(raw_odds, "swapped_teams"),
        "robustness_class": robustness_class,
        "candidate_grade": grade,
        "flags": ";".join(flag_names),
        "critical_flags": ";".join(flag for flag in flag_names if flag in CRITICAL_FLAGS),
        "diagnostic_only": True,
    }
    return row, flags


def _candidate_flags(
    candidate: dict[str, Any],
    *,
    prediction: dict[str, Any],
    feature: dict[str, Any],
    raw_odds: dict[str, Any],
    model_probs: dict[str, float | None],
    probability_sum: float,
    max_prob: float | None,
    outcome: str,
    model_prob: float | None,
    odds_best: float | None,
    odds_median: float | None,
    odds_average: float | None,
    num_bookmakers: int,
    feature_quality: float,
    best_vs_median_gap: float | None,
    best_vs_average_gap: float | None,
    min_odds: float,
    max_odds: float,
    min_bookmakers: int,
    min_feature_quality: float,
    outlier_gap_threshold: float,
) -> list[tuple[str, str]]:
    flags: list[tuple[str, str]] = []
    if _team_order_issue(candidate, prediction, raw_odds):
        flags.append(("possible_team_order_issue", "critical"))
    if any(value is None for value in model_probs.values()) or abs(probability_sum - 1.0) > 0.005:
        flags.append(("probabilities_not_sum_to_one", "critical"))
    feature_values = [
        feature.get("elo_diff"),
        feature.get("form_points_diff"),
        feature.get("form_goal_diff"),
        feature.get("opponent_elo_diff"),
        feature.get("rest_diff"),
    ]
    if any(_float_or_none(value) is None for value in feature_values):
        flags.append(("missing_critical_features", "critical"))
    if abs(_float_or_none(feature.get("elo_diff")) or 0.0) > 1.25:
        flags.append(("extreme_elo_diff", "warning"))
    if (
        abs(_float_or_none(feature.get("form_points_diff")) or 0.0) > 1.0
        or abs(_float_or_none(feature.get("form_goal_diff")) or 0.0) > 1.0
        or abs(_float_or_none(feature.get("opponent_elo_diff")) or 0.0) > 1.0
    ):
        flags.append(("extreme_form_diff", "warning"))
    if abs(_float_or_none(feature.get("rest_diff")) or 0.0) > 1.25:
        flags.append(("extreme_rest_diff", "warning"))
    missing_flags_value = _first(candidate, feature, "missing_feature_flags")
    missing_flags = "" if _is_missing(missing_flags_value) else str(missing_flags_value).strip()
    if missing_flags:
        flags.append(("missing_or_fallback_features", "warning"))
    if feature_quality < min_feature_quality:
        flags.append(("low_feature_quality", "warning"))
    if _neutral_home_advantage_suspicious(candidate, feature):
        flags.append(("neutral_home_advantage_suspicious", "warning"))
    if max_prob is not None and max_prob > 0.80:
        flags.append(("extreme_model_probability", "warning"))
    if (model_probs.get("draw") or 0.0) > 0.38:
        flags.append(("draw_probability_high", "warning"))
    if outcome in {"home", "away"} and (model_prob or 0.0) > 0.25 and (odds_best or 0.0) >= 4.5:
        flags.append(("underdog_probability_high", "warning"))
    if odds_best is None or odds_best <= 1.0:
        flags.append(("odds_invalid", "critical"))
    else:
        if odds_best > max_odds:
            flags.append(("odds_too_high", "warning"))
        if odds_best < min_odds:
            flags.append(("odds_too_low", "warning"))
    if odds_median is None or odds_median <= 1.0:
        flags.append(("no_valid_market_median", "critical"))
    if odds_average is None or odds_average <= 1.0:
        flags.append(("no_valid_market_average", "warning"))
    if best_vs_median_gap is not None and best_vs_median_gap > outlier_gap_threshold:
        flags.append(("best_price_outlier", "warning"))
    if best_vs_average_gap is not None and best_vs_average_gap > outlier_gap_threshold:
        flags.append(("best_price_outlier", "warning"))
    if num_bookmakers <= 1:
        flags.append(("single_bookmaker_candidate", "warning"))
    if num_bookmakers < min_bookmakers:
        flags.append(("low_bookmaker_count", "warning"))
        flags.append(("weak_market_support", "warning"))
    if _bool_value(raw_odds.get("possible_club")) or _bool_value(raw_odds.get("needs_review")):
        flags.append(("club_team_contamination", "critical"))
    return _dedupe_flags(flags)


def _robustness_class(
    *,
    flags: list[str],
    ev_best: float | None,
    ev_median: float | None,
    ev_average: float | None,
    edge_best: float | None,
    edge_median: float | None,
    edge_average: float | None,
    ev_threshold: float,
    edge_threshold: float,
) -> str:
    if any(flag in CRITICAL_FLAGS for flag in flags):
        return "reject_candidate"
    best_ok = (ev_best is not None and ev_best >= ev_threshold) and (edge_best is not None and edge_best >= edge_threshold)
    median_ok = (ev_median is not None and ev_median >= ev_threshold) and (edge_median is not None and edge_median >= edge_threshold)
    average_ok = (ev_average is not None and ev_average >= ev_threshold) and (edge_average is not None and edge_average >= edge_threshold)
    if best_ok and median_ok and average_ok:
        return "robust_candidate"
    if best_ok and not median_ok and not average_ok:
        return "best_only_candidate"
    if best_ok and not median_ok:
        return "fragile_candidate"
    return "non_robust_candidate"


def _candidate_grade(robustness_class: str, flags: list[str], feature_quality: float) -> str:
    if robustness_class == "reject_candidate" or any(flag in CRITICAL_FLAGS for flag in flags):
        return "REJECT"
    warning_count = len([flag for flag in flags if flag not in CRITICAL_FLAGS])
    if robustness_class == "robust_candidate" and warning_count == 0 and feature_quality >= 0.85:
        return "A"
    if robustness_class == "robust_candidate" and warning_count <= 2 and feature_quality >= 0.70:
        return "B"
    if robustness_class in {"best_only_candidate", "fragile_candidate"} or warning_count <= 4:
        return "C"
    return "D"


def _market_values(row: dict[str, Any], outcome: str, novig_method: str) -> dict[str, float | None]:
    suffix = _novig_suffix(novig_method)
    return {
        "odds": _float_or_none(row.get(f"odds_{outcome}")),
        "market_prob": _float_or_none(row.get(f"p_{outcome}_novig_{suffix}")),
    }


def _ev(model_prob: float | None, odds: float | None) -> float | None:
    if model_prob is None or odds is None:
        return None
    return expected_value(model_prob, odds)


def _edge(model_prob: float | None, market_prob: float | None) -> float | None:
    if model_prob is None or market_prob is None:
        return None
    return edge_probability(model_prob, market_prob)


def _relative_gap(best: float | None, reference: float | None) -> float | None:
    if best is None or reference is None or reference <= 0:
        return None
    return (best - reference) / reference


def _team_order_issue(candidate: dict[str, Any], prediction: dict[str, Any], raw_odds: dict[str, Any]) -> bool:
    candidate_home = _team_key(candidate.get("home_team"))
    candidate_away = _team_key(candidate.get("away_team"))
    for row in (prediction, raw_odds):
        home = _team_key(row.get("home_team") or row.get("home_team_raw"))
        away = _team_key(row.get("away_team") or row.get("away_team_raw"))
        if home and away and candidate_home and candidate_away and (home != candidate_home or away != candidate_away):
            return True
    return _bool_value(raw_odds.get("swapped_teams"))


def _neutral_home_advantage_suspicious(candidate: dict[str, Any], feature: dict[str, Any]) -> bool:
    if (_float_or_none(feature.get("is_major_tournament")) or 0.0) < 0.5:
        return False
    if (_float_or_none(feature.get("is_neutral")) or 0.0) >= 0.5:
        return False
    home = _team_key(candidate.get("home_team"))
    away = _team_key(candidate.get("away_team"))
    return home not in HOST_COUNTRIES_2026 and away not in HOST_COUNTRIES_2026


def _fixture_first_rows(odds: pd.DataFrame) -> pd.DataFrame:
    if odds.empty:
        return odds.copy()
    frame = odds.copy()
    if "market" in frame.columns:
        frame = frame[frame["market"].astype(str).str.casefold().eq("1x2")].copy()
    if frame.empty:
        return frame
    for column in ("source_fixture_id", "research_fixture_id", "internal_match_id", "match_id"):
        if column in frame.columns:
            keys = frame[column].map(_normalize_key)
            if (keys != "").any():
                frame["__fixture_key"] = keys
                return frame.sort_values("collected_at" if "collected_at" in frame.columns else column).drop_duplicates("__fixture_key")
    return frame.head(0)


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


def _summary(audit: pd.DataFrame, flags: pd.DataFrame) -> dict[str, Any]:
    grade_counts = _count_dict(audit, "candidate_grade")
    flag_counts = _count_dict(flags, "flag")
    main_risk = "none"
    if flag_counts:
        main_risk = max(flag_counts.items(), key=lambda item: item[1])[0]
    return {
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "total_candidates": int(len(audit)),
        "grade_counts": grade_counts,
        "robust_candidates": int((audit.get("robustness_class") == "robust_candidate").sum()) if not audit.empty else 0,
        "best_only_candidates": int((audit.get("robustness_class") == "best_only_candidate").sum()) if not audit.empty else 0,
        "candidates_rejected": int((audit.get("candidate_grade") == "REJECT").sum()) if not audit.empty else 0,
        "main_risk": main_risk,
        "flag_counts": flag_counts,
    }


def _candidate_table(audit: pd.DataFrame) -> str:
    columns = ["fixture", "outcome", "model_prob", "odds_best", "EV_best", "EV_median", "candidate_grade", "flags"]
    if audit.empty:
        return "_No candidates._"
    frame = audit.copy()
    grade_order = {"A": 0, "B": 1, "C": 2, "D": 3, "REJECT": 4}
    frame["__grade_order"] = frame["candidate_grade"].map(grade_order).fillna(9)
    frame = frame.sort_values(["__grade_order", "EV_median", "EV_best"], ascending=[True, False, False])
    frame = _round_columns(frame)
    return _markdown_table(frame[columns].head(100).to_dict("records"), columns)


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


def _round_columns(frame: pd.DataFrame) -> pd.DataFrame:
    output = frame.copy()
    for column in output.columns:
        if column.startswith("EV") or column.startswith("edge") or column in {
            "model_prob",
            "odds_best",
            "odds_median",
            "odds_average",
            "best_vs_median_gap",
            "best_vs_average_gap",
        }:
            output[column] = pd.to_numeric(output[column], errors="coerce").round(6)
    return output


def _flag_count(flags: pd.DataFrame, flag: str) -> int:
    if flags.empty or "flag" not in flags.columns:
        return 0
    return int((flags["flag"] == flag).sum())


def _max_or_zero(values: Any) -> int:
    series = pd.to_numeric(pd.Series(values), errors="coerce").dropna()
    if series.empty:
        return 0
    return int(series.max())


def _count_dict(frame: pd.DataFrame, column: str) -> dict[str, int]:
    if frame.empty or column not in frame.columns:
        return {}
    counts = frame[column].fillna("unknown").astype(str).value_counts()
    return {str(index): int(value) for index, value in counts.items()}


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


def _team_key(value: Any) -> str:
    return normalize_team(str(value or "")).strip()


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


def _bool_value(value: Any) -> bool:
    return str(value or "").strip().casefold() in {"1", "true", "yes", "y"}


def _dedupe_flags(flags: list[tuple[str, str]]) -> list[tuple[str, str]]:
    seen = set()
    output = []
    for flag, severity in flags:
        if flag in seen:
            continue
        seen.add(flag)
        output.append((flag, severity))
    return output


def _novig_suffix(method: str) -> str:
    normalized = method.strip().casefold()
    if normalized in {"mult", "multiplicative"}:
        return "mult"
    return normalized


def _escape(value: Any) -> str:
    if _is_missing(value):
        return ""
    return str(value).replace("|", "\\|").replace("\n", " ")


def _is_missing(value: Any) -> bool:
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def _read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, low_memory=False)


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


def _audit_columns() -> list[str]:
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
        "outcome",
        "bookmaker",
        "num_bookmakers",
        "model_prob",
        "p_home_model",
        "p_draw_model",
        "p_away_model",
        "probability_sum",
        "max_prob",
        "odds_taken",
        "odds_best",
        "odds_median",
        "odds_average",
        "market_prob_best",
        "market_prob_median",
        "market_prob_average",
        "EV_best",
        "EV_median",
        "EV_average",
        "edge_best",
        "edge_median",
        "edge_average",
        "best_vs_median_gap",
        "best_vs_average_gap",
        "elo_diff",
        "form_points_diff",
        "form_goal_diff",
        "opponent_elo_diff",
        "rest_diff",
        "is_neutral",
        "is_major_tournament",
        "feature_quality_score",
        "missing_feature_flags",
        "swapped_teams",
        "robustness_class",
        "candidate_grade",
        "flags",
        "critical_flags",
        "diagnostic_only",
    ]


def _flag_columns() -> list[str]:
    return ["candidate_id", "research_fixture_id", "source_fixture_id", "fixture", "outcome", "flag", "severity"]


if __name__ == "__main__":
    raise SystemExit(main())
