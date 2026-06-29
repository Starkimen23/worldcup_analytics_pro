"""P2J-WC draw recalibration stress test for World Cup EV candidates.

Offline research only. This script does not call production endpoints, does
not automate bets, does not place real bets, and does not use future results.
Odds are used only after model probabilities are produced, for EV
recalculation.
"""

from __future__ import annotations

import argparse
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.backtests.backtest_worldcup_market_edge_v4_1 import (  # noqa: E402
    build_worldcup_backtest_rows,
)
from src.odds.metrics import check_predictions_no_market_features  # noqa: E402


DEFAULT_PREDICTIONS = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "predictions"
    / "v4_1_predictions_worldcup_odds_fixtures_asof.csv"
)
DEFAULT_FEATURES = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "features"
    / "v4_1_future_features_from_odds.csv"
)
DEFAULT_ODDS = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "odds"
    / "worldcup_odds_feature_store_asof.csv"
)
DEFAULT_CONSERVATIVE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "backtests"
    / "worldcup_2026_conservative_candidates.csv"
)
DEFAULT_CALIBRATION = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "backtests"
    / "worldcup_2026_draw_calibration_segments.csv"
)
DEFAULT_DRAW_AUDIT = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "backtests"
    / "worldcup_2026_draw_edge_audit.csv"
)
DEFAULT_MULTI_AUDIT = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "backtests"
    / "worldcup_2026_multi_outcome_exposure_audit.csv"
)
DEFAULT_HISTORICAL_PREDICTIONS = (
    PROJECT_ROOT / "data" / "processed" / "predictions" / "v4_1_predictions_asof.csv"
)
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "data" / "processed" / "backtests"
DEFAULT_REPORT = PROJECT_ROOT / "reports" / "worldcup_2026_draw_recalibration_stress_test.md"

METHODS = (
    "raw",
    "global_draw_shrink",
    "segment_draw_shrink",
    "conservative_draw_cap",
    "draw_platt",
)
OUTCOMES = ("home", "draw", "away")
DEFAULT_GLOBAL_DRAW_GAP = 0.08264859117068477


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Stress test World Cup draw probabilities and EV candidates."
    )
    parser.add_argument("--predictions", default=str(DEFAULT_PREDICTIONS))
    parser.add_argument("--features", default=str(DEFAULT_FEATURES))
    parser.add_argument("--odds", default=str(DEFAULT_ODDS))
    parser.add_argument("--conservative-candidates", default=str(DEFAULT_CONSERVATIVE))
    parser.add_argument("--calibration-segments", default=str(DEFAULT_CALIBRATION))
    parser.add_argument("--draw-edge-audit", default=str(DEFAULT_DRAW_AUDIT))
    parser.add_argument("--multi-outcome-audit", default=str(DEFAULT_MULTI_AUDIT))
    parser.add_argument("--historical-predictions", default=str(DEFAULT_HISTORICAL_PREDICTIONS))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--report-output", default=str(DEFAULT_REPORT))
    parser.add_argument("--novig-method", default="shin", choices=["mult", "multiplicative", "shin", "power"])
    parser.add_argument("--price-mode", default="best", choices=["bookmaker", "best", "median", "average"])
    parser.add_argument("--ev-threshold", type=float, default=0.03)
    parser.add_argument("--edge-threshold", type=float, default=0.02)
    parser.add_argument("--min-odds", type=float, default=1.40)
    parser.add_argument("--max-odds", type=float, default=8.00)
    parser.add_argument("--min-bookmakers", type=int, default=3)
    parser.add_argument("--min-feature-quality", type=float, default=0.70)
    parser.add_argument("--min-draw-floor", type=float, default=0.05)
    parser.add_argument("--cap-tolerance", type=float, default=0.04)
    parser.add_argument("--min-segment-n", type=int, default=100)
    parser.add_argument("--min-platt-rows", type=int, default=1000)
    parser.add_argument(
        "--draw-stress-method",
        default="segment_draw_shrink",
        choices=["global_draw_shrink", "segment_draw_shrink", "conservative_draw_cap"],
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    predictions = _read_csv(_resolve(args.predictions))
    features = _read_csv(_resolve(args.features))
    odds = _read_csv(_resolve(args.odds))
    conservative = _read_csv(_resolve(args.conservative_candidates))
    calibration = _read_csv(_resolve(args.calibration_segments))
    draw_audit = _read_csv(_resolve(args.draw_edge_audit))
    multi_audit = _read_csv(_resolve(args.multi_outcome_audit))
    historical = _read_csv(_resolve(args.historical_predictions))

    outputs = build_draw_recalibration_outputs(
        predictions,
        features,
        odds,
        conservative,
        calibration,
        draw_audit=draw_audit,
        multi_audit=multi_audit,
        historical_predictions=historical,
        novig_method=args.novig_method,
        price_mode=args.price_mode,
        ev_threshold=args.ev_threshold,
        edge_threshold=args.edge_threshold,
        min_odds=args.min_odds,
        max_odds=args.max_odds,
        min_bookmakers=args.min_bookmakers,
        min_feature_quality=args.min_feature_quality,
        min_draw_floor=args.min_draw_floor,
        cap_tolerance=args.cap_tolerance,
        min_segment_n=args.min_segment_n,
        min_platt_rows=args.min_platt_rows,
        draw_stress_method=args.draw_stress_method,
    )
    write_outputs(outputs, output_dir=_resolve(args.output_dir), report_output=_resolve(args.report_output))
    summary = outputs["summary"]
    assert isinstance(summary, dict)
    print(f"written: {_resolve(args.output_dir) / 'worldcup_2026_draw_recalibrated_probabilities.csv'}")
    print(f"written: {_resolve(args.output_dir) / 'worldcup_2026_draw_recalibrated_ev_candidates.csv'}")
    print(f"written: {_resolve(args.output_dir) / 'worldcup_2026_candidate_stability_matrix.csv'}")
    print(f"written: {_resolve(args.report_output)}")
    print(f"draw_gap_global: {summary['draw_gap_global']}")
    print(f"raw_candidates: {summary['raw_candidates']}")
    print(f"survive_global_draw_shrink: {summary['survive_global_draw_shrink']}")
    print(f"survive_segment_draw_shrink: {summary['survive_segment_draw_shrink']}")
    print(f"primary_strict: {summary['final_counts'].get('primary_strict', 0)}")
    print(f"watchlist: {summary['final_counts'].get('watchlist', 0)}")
    print(f"excluded: {summary['final_counts'].get('excluded', 0)}")
    print("diagnostic_only=true")
    return 0


def build_draw_recalibration_outputs(
    predictions: pd.DataFrame,
    features: pd.DataFrame,
    odds: pd.DataFrame,
    conservative_candidates: pd.DataFrame,
    calibration_segments: pd.DataFrame,
    *,
    draw_audit: pd.DataFrame | None = None,
    multi_audit: pd.DataFrame | None = None,
    historical_predictions: pd.DataFrame | None = None,
    novig_method: str = "shin",
    price_mode: str = "best",
    ev_threshold: float = 0.03,
    edge_threshold: float = 0.02,
    min_odds: float = 1.40,
    max_odds: float = 8.00,
    min_bookmakers: int = 3,
    min_feature_quality: float = 0.70,
    min_draw_floor: float = 0.05,
    cap_tolerance: float = 0.04,
    min_segment_n: int = 100,
    min_platt_rows: int = 1000,
    draw_stress_method: str = "segment_draw_shrink",
) -> dict[str, pd.DataFrame | dict[str, Any]]:
    """Build recalibrated probabilities, EV rows, stability matrix, and summary."""

    leakage_check = check_predictions_no_market_features(_prediction_leakage_view(predictions))
    future = prepare_future_probability_frame(predictions, features)
    global_gap, global_gap_source = global_draw_gap(calibration_segments, historical_predictions)
    platt = fit_draw_platt_calibrator(
        historical_predictions if historical_predictions is not None else pd.DataFrame(),
        min_rows=min_platt_rows,
    )
    probabilities = build_recalibrated_probabilities(
        future,
        calibration_segments,
        global_draw_gap_value=global_gap,
        global_gap_source=global_gap_source,
        min_draw_floor=min_draw_floor,
        cap_tolerance=cap_tolerance,
        min_segment_n=min_segment_n,
        platt=platt,
    )
    ev_rows = build_recalibrated_ev_rows(
        probabilities,
        odds,
        conservative_candidates=conservative_candidates,
        novig_method=novig_method,
        price_mode=price_mode,
        ev_threshold=ev_threshold,
        edge_threshold=edge_threshold,
        min_odds=min_odds,
        max_odds=max_odds,
        min_bookmakers=min_bookmakers,
        min_feature_quality=min_feature_quality,
    )
    stability = build_candidate_stability_matrix(
        conservative_candidates,
        ev_rows,
        stress_method=draw_stress_method,
    )
    summary = summarize_outputs(
        probabilities,
        ev_rows,
        stability,
        conservative_candidates,
        calibration_segments,
        draw_audit=draw_audit if draw_audit is not None else pd.DataFrame(),
        multi_audit=multi_audit if multi_audit is not None else pd.DataFrame(),
        global_gap=global_gap,
        global_gap_source=global_gap_source,
        platt=platt,
        leakage_check_passed=leakage_check.passed,
        leakage_check_reason=leakage_check.reason,
    )
    report = render_report(
        probabilities,
        ev_rows,
        stability,
        calibration_segments,
        summary,
        multi_audit=multi_audit if multi_audit is not None else pd.DataFrame(),
    )
    return {
        "probabilities": probabilities,
        "ev_candidates": ev_rows,
        "stability": stability,
        "summary": summary,
        "report": {"markdown": report},
    }


def prepare_future_probability_frame(predictions: pd.DataFrame, features: pd.DataFrame) -> pd.DataFrame:
    """Attach leakage-safe future feature segments to one row per fixture."""

    columns = [
        "research_fixture_id",
        "source_fixture_id",
        "internal_match_id",
        "match_id",
        "match_date",
        "kickoff_utc",
        "home_team",
        "away_team",
        "split",
        "p_home_model",
        "p_draw_model",
        "p_away_model",
        "y_true",
        "model_name",
        "model_version",
        "diagnostic_only",
        "feature_quality_score",
        "missing_feature_flags",
        "elo_diff",
        "is_neutral",
        "is_major_tournament",
        "neutral",
        "match_importance",
    ]
    if predictions.empty:
        return pd.DataFrame(columns=columns + _segment_columns())
    feature_index = _multi_key_index(features)
    records: list[dict[str, Any]] = []
    for row in predictions.to_dict("records"):
        feature = _lookup(feature_index, row)
        record: dict[str, Any] = {}
        for column in columns:
            record[column] = _first(row, feature, column)
        for outcome in OUTCOMES:
            record[f"p_{outcome}_raw"] = _float_or_none(row.get(f"p_{outcome}_model"))
        record["elo_bucket"] = _elo_bucket(_elo_points(record.get("elo_diff")))
        neutral_value = _first(row, feature, "is_neutral", "neutral")
        record["neutral_segment"] = "neutral" if _bool_value(neutral_value) else "non_neutral"
        tournament_value = _first(row, feature, "is_major_tournament")
        importance_value = _text(_first(row, feature, "match_importance"))
        is_major = _bool_value(tournament_value) or importance_value == "major_tournament"
        record["tournament_segment"] = "major_tournament" if is_major else "other"
        record["draw_prob_bin"] = _draw_prob_bin(record["p_draw_raw"])
        record["diagnostic_only"] = True
        records.append(record)
    frame = pd.DataFrame(records)
    for outcome in OUTCOMES:
        frame[f"p_{outcome}_raw"] = pd.to_numeric(frame[f"p_{outcome}_raw"], errors="coerce")
    return frame


def global_draw_gap(
    calibration_segments: pd.DataFrame,
    historical_predictions: pd.DataFrame | None = None,
) -> tuple[float, str]:
    """Return historical predicted minus observed draw rate and its source."""

    if not calibration_segments.empty:
        frame = calibration_segments.copy()
        mask = (
            frame.get("segment_type", pd.Series(dtype=object)).astype(str).eq("overall")
            & frame.get("segment", pd.Series(dtype=object)).astype(str).eq("all")
        )
        if mask.any():
            value = _float_or_none(frame.loc[mask, "calibration_gap"].iloc[0])
            if value is not None:
                return max(0.0, value), "calibration_segments:overall/all"
    historical = historical_predictions if historical_predictions is not None else pd.DataFrame()
    if not historical.empty and {"p_draw_model", "y_true"}.issubset(historical.columns):
        labeled = historical[historical["y_true"].astype(str).isin({"home_win", "draw", "away_win"})].copy()
        if not labeled.empty:
            predicted = float(pd.to_numeric(labeled["p_draw_model"], errors="coerce").mean())
            observed = float(labeled["y_true"].astype(str).eq("draw").mean())
            return max(0.0, predicted - observed), "historical_predictions"
    return DEFAULT_GLOBAL_DRAW_GAP, "default_p2i_gap"


def fit_draw_platt_calibrator(historical_predictions: pd.DataFrame, *, min_rows: int) -> dict[str, Any]:
    """Fit a simple one-vs-rest Platt calibrator for draw, or return skipped."""

    if historical_predictions.empty or not {"p_draw_model", "y_true"}.issubset(historical_predictions.columns):
        return {"available": False, "status": "skipped_no_historical_predictions"}
    frame = historical_predictions[
        historical_predictions["y_true"].astype(str).isin({"home_win", "draw", "away_win"})
    ].copy()
    frame["p_draw_model"] = pd.to_numeric(frame["p_draw_model"], errors="coerce")
    frame = frame.dropna(subset=["p_draw_model"])
    if len(frame) < int(min_rows):
        return {"available": False, "status": f"skipped_insufficient_rows_{len(frame)}"}
    y = frame["y_true"].astype(str).eq("draw").astype(float).to_numpy()
    if len(np.unique(y)) < 2:
        return {"available": False, "status": "skipped_single_class"}
    x_raw = np.clip(frame["p_draw_model"].astype(float).to_numpy(), 1e-6, 1.0 - 1e-6)
    x = np.log(x_raw / (1.0 - x_raw))
    x_mean = float(np.mean(x))
    x_std = float(np.std(x)) or 1.0
    x_scaled = (x - x_mean) / x_std
    design = np.column_stack([np.ones(len(x_scaled)), x_scaled])
    beta = np.zeros(2, dtype=float)
    ridge = np.diag([0.0, 1e-4])
    try:
        for _ in range(100):
            eta = np.clip(design @ beta, -30.0, 30.0)
            mu = 1.0 / (1.0 + np.exp(-eta))
            weights = np.maximum(mu * (1.0 - mu), 1e-8)
            gradient = design.T @ (mu - y) + ridge @ beta
            hessian = (design.T * weights) @ design + ridge
            step = np.linalg.solve(hessian, gradient)
            beta -= step
            if float(np.linalg.norm(step)) < 1e-8:
                break
    except np.linalg.LinAlgError as error:
        return {"available": False, "status": f"skipped_linalg_error:{error}"}
    return {
        "available": True,
        "status": "trained_platt_one_vs_rest_draw",
        "n": int(len(frame)),
        "intercept": float(beta[0]),
        "coef": float(beta[1]),
        "x_mean": x_mean,
        "x_std": x_std,
    }


def build_recalibrated_probabilities(
    future: pd.DataFrame,
    calibration_segments: pd.DataFrame,
    *,
    global_draw_gap_value: float,
    global_gap_source: str,
    min_draw_floor: float,
    cap_tolerance: float,
    min_segment_n: int,
    platt: dict[str, Any],
) -> pd.DataFrame:
    """Return long-form fixture probabilities for all stress methods."""

    if future.empty:
        return pd.DataFrame(columns=_probability_columns())
    calibration = _calibration_index(calibration_segments)
    rows: list[dict[str, Any]] = []
    for raw in future.to_dict("records"):
        for method in METHODS:
            adjusted = _adjust_one_probability_row(
                raw,
                method=method,
                calibration=calibration,
                global_draw_gap_value=global_draw_gap_value,
                global_gap_source=global_gap_source,
                min_draw_floor=min_draw_floor,
                cap_tolerance=cap_tolerance,
                min_segment_n=min_segment_n,
                platt=platt,
            )
            rows.append(adjusted)
    output = pd.DataFrame(rows, columns=_probability_columns())
    _assert_probability_frame(output)
    return output


def build_recalibrated_ev_rows(
    probabilities: pd.DataFrame,
    odds: pd.DataFrame,
    *,
    conservative_candidates: pd.DataFrame,
    novig_method: str,
    price_mode: str,
    ev_threshold: float,
    edge_threshold: float,
    min_odds: float,
    max_odds: float,
    min_bookmakers: int,
    min_feature_quality: float,
) -> pd.DataFrame:
    """Recalculate EV opportunities for each probability variant."""

    if probabilities.empty or odds.empty:
        return pd.DataFrame(columns=_ev_output_columns())
    candidate_ids = _candidate_id_lookup(conservative_candidates)
    frames = []
    for method, group in probabilities.groupby("method", sort=False):
        adjusted_predictions = _probabilities_to_predictions(group)
        rows = build_worldcup_backtest_rows(
            adjusted_predictions,
            odds,
            novig_method=novig_method,
            ev_threshold=ev_threshold,
            edge_threshold=edge_threshold,
            min_odds=min_odds,
            max_odds=max_odds,
            price_mode=price_mode,
            min_bookmakers=min_bookmakers,
            min_feature_quality=min_feature_quality,
            stake_mode="flat",
            flat_stake_amount=1.0,
            initial_bankroll=100.0,
            kelly_fraction=0.25,
            max_stake_pct=0.01,
        )
        if rows.empty:
            continue
        rows = rows.copy()
        rows.insert(0, "method", method)
        rows["source_candidate_id"] = rows.apply(lambda row: _candidate_lookup_value(candidate_ids, row), axis=1)
        rows["candidate_id"] = rows.apply(
            lambda row: _text(row["source_candidate_id"])
            or f"wc2026_{_fixture_token(row)}_{row['outcome']}_{method}",
            axis=1,
        )
        rows["model_prob_adjusted"] = rows["model_prob"]
        rows["edge_prob_adjusted"] = rows["edge_prob"]
        rows["EV_adjusted"] = rows["ev"]
        rows["candidate_flag_adjusted"] = rows["candidate_flag"].fillna(False).astype(bool)
        rows["ev_threshold"] = float(ev_threshold)
        rows["edge_threshold"] = float(edge_threshold)
        rows["min_odds"] = float(min_odds)
        rows["max_odds"] = float(max_odds)
        rows["diagnostic_only"] = True
        rows["stake"] = 0.0
        rows["profit"] = pd.NA
        frames.append(rows)
    if not frames:
        return pd.DataFrame(columns=_ev_output_columns())
    output = pd.concat(frames, ignore_index=True)
    output = output[
        output["candidate_flag_adjusted"].fillna(False).astype(bool)
        | output["source_candidate_id"].map(lambda value: bool(_text(value).strip()))
    ].copy()
    for column in _ev_output_columns():
        if column not in output.columns:
            output[column] = pd.NA
    return output[_ev_output_columns()]


def build_candidate_stability_matrix(
    conservative_candidates: pd.DataFrame,
    ev_rows: pd.DataFrame,
    *,
    stress_method: str = "segment_draw_shrink",
) -> pd.DataFrame:
    """Classify original/conservative candidates by sensitivity to draw stress."""

    columns = _stability_columns()
    if conservative_candidates.empty:
        return pd.DataFrame(columns=columns)
    index = _ev_lookup(ev_rows)
    rows: list[dict[str, Any]] = []
    for candidate in conservative_candidates.to_dict("records"):
        method_rows = {
            method: _lookup_ev_row(index, candidate, method)
            for method in ("raw", "global_draw_shrink", "segment_draw_shrink", "conservative_draw_cap")
        }
        raw = method_rows["raw"]
        global_row = method_rows["global_draw_shrink"]
        segment = method_rows["segment_draw_shrink"]
        cap = method_rows["conservative_draw_cap"]
        outcome = _text(candidate.get("outcome")).strip().casefold()
        raw_flag = _candidate_flag(raw)
        global_flag = _candidate_flag(global_row)
        segment_flag = _candidate_flag(segment)
        cap_flag = _candidate_flag(cap)
        raw_ev = _row_float(
            raw,
            "EV_adjusted",
            "ev",
            fallback=_first_non_missing(candidate.get("EV_best"), candidate.get("ev")),
        )
        segment_ev = _row_float(segment, "EV_adjusted", "ev")
        segment_edge = _row_float(segment, "edge_prob_adjusted", "edge_prob")
        stability_class = _stability_class(
            outcome=outcome,
            raw_flag=raw_flag,
            global_flag=global_flag,
            segment_flag=segment_flag,
            segment_ev=segment_ev,
            segment_edge=segment_edge,
        )
        final_status, reason = _final_status(
            conservative_status=_text(candidate.get("conservative_status")),
            outcome=outcome,
            raw_flag=raw_flag,
            global_flag=global_flag,
            segment_flag=segment_flag,
            cap_flag=cap_flag,
            segment_ev=segment_ev,
            segment_edge=segment_edge,
            stress_method=stress_method,
        )
        rows.append(
            {
                "candidate_id": candidate.get("candidate_id"),
                "research_fixture_id": candidate.get("research_fixture_id"),
                "source_fixture_id": candidate.get("source_fixture_id"),
                "match_date": candidate.get("match_date"),
                "kickoff_utc": candidate.get("kickoff_utc"),
                "fixture": candidate.get("fixture")
                or f"{candidate.get('home_team')} vs {candidate.get('away_team')}",
                "home_team": candidate.get("home_team"),
                "away_team": candidate.get("away_team"),
                "outcome": outcome,
                "conservative_status": candidate.get("conservative_status"),
                "raw_candidate_flag": raw_flag,
                "global_candidate_flag": global_flag,
                "segment_candidate_flag": segment_flag,
                "cap_candidate_flag": cap_flag,
                "raw_model_prob": _row_float(raw, "model_prob_adjusted", "model_prob", fallback=candidate.get("model_prob")),
                "adjusted_model_prob_global": _row_float(global_row, "model_prob_adjusted", "model_prob"),
                "adjusted_model_prob_segment": _row_float(segment, "model_prob_adjusted", "model_prob"),
                "adjusted_model_prob_cap": _row_float(cap, "model_prob_adjusted", "model_prob"),
                "raw_EV": raw_ev,
                "EV_global": _row_float(global_row, "EV_adjusted", "ev"),
                "EV_segment": segment_ev,
                "EV_cap": _row_float(cap, "EV_adjusted", "ev"),
                "edge_global": _row_float(global_row, "edge_prob_adjusted", "edge_prob"),
                "edge_segment": segment_edge,
                "edge_cap": _row_float(cap, "edge_prob_adjusted", "edge_prob"),
                "stability_class": stability_class,
                "final_status": final_status,
                "downgrade_reason": reason,
                "diagnostic_only": True,
            }
        )
    output = pd.DataFrame(rows, columns=columns)
    output = _enforce_one_primary_strict_per_fixture(output)
    return output.sort_values(["match_date", "fixture", "final_status", "EV_segment"], ascending=[True, True, True, False])


def summarize_outputs(
    probabilities: pd.DataFrame,
    ev_rows: pd.DataFrame,
    stability: pd.DataFrame,
    conservative_candidates: pd.DataFrame,
    calibration_segments: pd.DataFrame,
    *,
    draw_audit: pd.DataFrame,
    multi_audit: pd.DataFrame,
    global_gap: float,
    global_gap_source: str,
    platt: dict[str, Any],
    leakage_check_passed: bool,
    leakage_check_reason: str,
) -> dict[str, Any]:
    """Return report and final-answer metrics."""

    raw = _method_rows(ev_rows, "raw")
    global_rows = _method_rows(ev_rows, "global_draw_shrink")
    segment_rows = _method_rows(ev_rows, "segment_draw_shrink")
    cap_rows = _method_rows(ev_rows, "conservative_draw_cap")
    summary = {
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "diagnostic_only": True,
        "draw_gap_global": float(global_gap),
        "draw_gap_global_source": global_gap_source,
        "platt_status": platt.get("status"),
        "platt_available": bool(platt.get("available")),
        "leakage_check_passed": bool(leakage_check_passed),
        "leakage_check_reason": leakage_check_reason,
        "original_candidates": int(len(conservative_candidates)),
        "conservative_counts": _count_dict(conservative_candidates, "conservative_status"),
        "draw_candidates_original": int((conservative_candidates.get("outcome", pd.Series(dtype=object)).astype(str) == "draw").sum())
        if not conservative_candidates.empty
        else 0,
        "raw_candidates": _candidate_count(raw),
        "global_draw_shrink_candidates": _candidate_count(global_rows),
        "segment_draw_shrink_candidates": _candidate_count(segment_rows),
        "conservative_draw_cap_candidates": _candidate_count(cap_rows),
        "survive_global_draw_shrink": _stability_bool_count(stability, "global_candidate_flag"),
        "survive_segment_draw_shrink": _stability_bool_count(stability, "segment_candidate_flag"),
        "survive_conservative_draw_cap": _stability_bool_count(stability, "cap_candidate_flag"),
        "final_counts": _count_dict(stability, "final_status"),
        "stability_counts": _count_dict(stability, "stability_class"),
        "draw_candidates_excluded_by_recalibration": int(
            (
                (stability.get("outcome", pd.Series(dtype=object)).astype(str) == "draw")
                & (stability.get("final_status", pd.Series(dtype=object)).astype(str) == "excluded")
            ).sum()
        )
        if not stability.empty
        else 0,
        "non_draw_candidates_survive": int(
            (
                (stability.get("outcome", pd.Series(dtype=object)).astype(str) != "draw")
                & (stability.get("segment_candidate_flag", pd.Series(dtype=bool)).fillna(False).astype(bool))
            ).sum()
        )
        if not stability.empty
        else 0,
        "multi_outcome_fixtures_before": int(len(multi_audit)),
        "multi_outcome_primary_strict_conflicts_after": _primary_conflict_count(stability),
        "fixtures_affected_by_draw_reduction": int(
            (
                probabilities[probabilities["method"].ne("raw")]
                .groupby("research_fixture_id")["draw_reduction"]
                .max()
                .gt(1e-12)
                .sum()
            )
        )
        if not probabilities.empty
        else 0,
        "largest_draw_reduction": _max_or_none(probabilities.get("draw_reduction")),
        "calibration_segment_rows": int(len(calibration_segments)),
        "draw_audit_rows": int(len(draw_audit)),
        "no_production_endpoint_touched": True,
        "no_betting_automation": True,
        "no_real_bets": True,
    }
    return summary


def render_report(
    probabilities: pd.DataFrame,
    ev_rows: pd.DataFrame,
    stability: pd.DataFrame,
    calibration_segments: pd.DataFrame,
    summary: dict[str, Any],
    *,
    multi_audit: pd.DataFrame,
) -> str:
    """Render the Markdown P2J report."""

    primary = stability[stability.get("final_status", pd.Series(dtype=object)).eq("primary_strict")].copy()
    watchlist = stability[stability.get("final_status", pd.Series(dtype=object)).eq("watchlist")].copy()
    excluded = stability[stability.get("final_status", pd.Series(dtype=object)).eq("excluded")].copy()
    biggest_reductions = _biggest_draw_reductions(probabilities)
    segment_gaps = _segment_gap_table(calibration_segments)
    stability_table = _round_frame(stability).head(100)
    draw_rows = stability[stability.get("outcome", pd.Series(dtype=object)).astype(str).eq("draw")].copy()
    non_draw_rows = stability[~stability.get("outcome", pd.Series(dtype=object)).astype(str).eq("draw")].copy()
    lines = [
        "# World Cup 2026 Draw Recalibration Stress Test",
        "",
        "Offline research only. No bets are placed, no betting automation is created, and no production prediction endpoint is touched.",
        "",
        "## Executive Summary",
        "",
        _kv_table(
            {
                "generated_at": summary.get("generated_at"),
                "original_candidates": summary.get("original_candidates"),
                "conservative_counts": summary.get("conservative_counts"),
                "raw_candidates": summary.get("raw_candidates"),
                "survive_global_draw_shrink": summary.get("survive_global_draw_shrink"),
                "survive_segment_draw_shrink": summary.get("survive_segment_draw_shrink"),
                "final_primary_strict": len(primary),
                "final_watchlist": len(watchlist),
                "final_excluded": len(excluded),
                "diagnostic_only": True,
            }
        ),
        "",
        "## Draw Calibration",
        "",
        _kv_table(
            {
                "global_draw_overestimation_gap": summary.get("draw_gap_global"),
                "global_gap_source": summary.get("draw_gap_global_source"),
                "platt_status": summary.get("platt_status"),
                "fixtures_affected_by_draw_reduction": summary.get("fixtures_affected_by_draw_reduction"),
                "largest_draw_reduction": summary.get("largest_draw_reduction"),
                "leakage_check": summary.get("leakage_check_reason"),
            }
        ),
        "",
        "### Segment Gaps",
        "",
        _markdown_table(_round_frame(segment_gaps).to_dict("records"), segment_gaps.columns.tolist())
        if not segment_gaps.empty
        else "_No segment gaps available._",
        "",
        "### Biggest Draw Reductions",
        "",
        _markdown_table(
            _round_frame(biggest_reductions).to_dict("records"),
            biggest_reductions.columns.tolist(),
        )
        if not biggest_reductions.empty
        else "_No draw reductions._",
        "",
        "## Candidate Stability",
        "",
        _stability_markdown_table(stability_table),
        "",
        "## Draw Candidates",
        "",
        _draw_candidate_summary(draw_rows),
        "",
        "## Non-Draw Candidates",
        "",
        _non_draw_summary(non_draw_rows),
        "",
        "## Multi-Outcome Fixtures",
        "",
        _multi_outcome_summary(stability, multi_audit),
        "",
        "## Actionable Conclusion",
        "",
        "- `primary_strict` is the paper-tracking list after draw recalibration stress.",
        "- `watchlist` remains useful for observation, not signal interpretation.",
        "- `excluded` should not be interpreted as a value signal after calibration.",
        "- No ROI/profit is reported for future fixtures.",
        "- diagnostic_only=true.",
    ]
    _ = ev_rows  # Kept in signature for report extensions and parity with summary.
    return "\n".join(lines) + "\n"


def write_outputs(
    outputs: dict[str, pd.DataFrame | dict[str, Any]],
    *,
    output_dir: Path,
    report_output: Path,
) -> None:
    probabilities = outputs["probabilities"]
    ev_candidates = outputs["ev_candidates"]
    stability = outputs["stability"]
    report = outputs["report"]
    assert isinstance(probabilities, pd.DataFrame)
    assert isinstance(ev_candidates, pd.DataFrame)
    assert isinstance(stability, pd.DataFrame)
    assert isinstance(report, dict)
    output_dir.mkdir(parents=True, exist_ok=True)
    report_output.parent.mkdir(parents=True, exist_ok=True)
    probabilities.to_csv(
        output_dir / "worldcup_2026_draw_recalibrated_probabilities.csv",
        index=False,
        encoding="utf-8",
    )
    ev_candidates.to_csv(
        output_dir / "worldcup_2026_draw_recalibrated_ev_candidates.csv",
        index=False,
        encoding="utf-8",
    )
    stability.to_csv(
        output_dir / "worldcup_2026_candidate_stability_matrix.csv",
        index=False,
        encoding="utf-8",
    )
    report_output.write_text(str(report.get("markdown") or ""), encoding="utf-8")


def _adjust_one_probability_row(
    row: dict[str, Any],
    *,
    method: str,
    calibration: dict[tuple[str, str], dict[str, Any]],
    global_draw_gap_value: float,
    global_gap_source: str,
    min_draw_floor: float,
    cap_tolerance: float,
    min_segment_n: int,
    platt: dict[str, Any],
) -> dict[str, Any]:
    p_home = float(row["p_home_raw"])
    p_draw = float(row["p_draw_raw"])
    p_away = float(row["p_away_raw"])
    gap = 0.0
    cap_limit: float | None = None
    source = "raw"
    notes = ""
    if method == "global_draw_shrink":
        gap = max(0.0, float(global_draw_gap_value))
        source = global_gap_source
    elif method == "segment_draw_shrink":
        gap, source, notes = _segment_gap_for_row(
            row,
            calibration,
            global_draw_gap_value=global_draw_gap_value,
            global_gap_source=global_gap_source,
            min_segment_n=min_segment_n,
        )
    elif method == "conservative_draw_cap":
        cap_limit, source, notes = _draw_cap_for_row(
            row,
            calibration,
            global_draw_gap_value=global_draw_gap_value,
            global_gap_source=global_gap_source,
            cap_tolerance=cap_tolerance,
            min_segment_n=min_segment_n,
        )
        gap = max(0.0, p_draw - cap_limit)
    elif method == "draw_platt":
        calibrated = _apply_platt(p_draw, platt)
        if calibrated is None:
            calibrated = p_draw
        calibrated = min(p_draw, calibrated)
        gap = max(0.0, p_draw - calibrated)
        source = str(platt.get("status") or "platt_unavailable")
    elif method != "raw":
        raise ValueError(f"Unsupported draw stress method: {method}")

    if method == "conservative_draw_cap" and cap_limit is not None:
        p_draw_adj = min(p_draw, max(float(min_draw_floor), float(cap_limit)))
    else:
        p_draw_adj = max(float(min_draw_floor), p_draw - gap)
    p_home_adj, p_draw_adj, p_away_adj = _redistribute_draw_mass(
        p_home,
        p_draw,
        p_away,
        p_draw_adj,
    )
    reduction = max(0.0, p_draw - p_draw_adj)
    output = {
        "method": method,
        "research_fixture_id": row.get("research_fixture_id"),
        "source_fixture_id": row.get("source_fixture_id"),
        "internal_match_id": row.get("internal_match_id"),
        "match_id": row.get("match_id"),
        "match_date": row.get("match_date"),
        "kickoff_utc": row.get("kickoff_utc"),
        "fixture": f"{row.get('home_team')} vs {row.get('away_team')}",
        "home_team": row.get("home_team"),
        "away_team": row.get("away_team"),
        "p_home_raw": p_home,
        "p_draw_raw": p_draw,
        "p_away_raw": p_away,
        "p_home_adjusted": p_home_adj,
        "p_draw_adjusted": p_draw_adj,
        "p_away_adjusted": p_away_adj,
        "probability_sum": p_home_adj + p_draw_adj + p_away_adj,
        "draw_gap_applied": reduction,
        "draw_gap_source": source,
        "draw_cap_applied": cap_limit,
        "draw_reduction": reduction,
        "elo_bucket": row.get("elo_bucket"),
        "neutral_segment": row.get("neutral_segment"),
        "tournament_segment": row.get("tournament_segment"),
        "draw_prob_bin": row.get("draw_prob_bin"),
        "segment_gap_details": notes,
        "platt_status": platt.get("status"),
        "feature_quality_score": row.get("feature_quality_score"),
        "missing_feature_flags": row.get("missing_feature_flags"),
        "diagnostic_only": True,
    }
    return output


def _segment_gap_for_row(
    row: dict[str, Any],
    calibration: dict[tuple[str, str], dict[str, Any]],
    *,
    global_draw_gap_value: float,
    global_gap_source: str,
    min_segment_n: int,
) -> tuple[float, str, str]:
    matches = _matching_segment_rows(row, calibration, min_segment_n=min_segment_n)
    if not matches:
        return max(0.0, float(global_draw_gap_value)), global_gap_source, "fallback_global"
    positive = [item for item in matches if item["gap"] > 0]
    chosen = max(positive or matches, key=lambda item: item["gap"])
    details = ";".join(
        f"{item['segment_type']}={item['segment']}:gap={item['gap']:.6f}:n={item['n']}"
        for item in matches
    )
    return max(0.0, float(chosen["gap"])), f"{chosen['segment_type']}:{chosen['segment']}", details


def _draw_cap_for_row(
    row: dict[str, Any],
    calibration: dict[tuple[str, str], dict[str, Any]],
    *,
    global_draw_gap_value: float,
    global_gap_source: str,
    cap_tolerance: float,
    min_segment_n: int,
) -> tuple[float, str, str]:
    matches = _matching_segment_rows(row, calibration, min_segment_n=min_segment_n)
    if not matches:
        predicted = _float_or_none(row.get("p_draw_raw")) or 0.0
        observed = max(0.0, predicted - float(global_draw_gap_value))
        return observed + float(cap_tolerance), f"{global_gap_source}:cap", "fallback_global_cap"
    caps = [
        {
            **item,
            "cap": min(1.0, max(0.0, float(item["observed"]) + float(cap_tolerance))),
        }
        for item in matches
        if item["observed"] is not None
    ]
    if not caps:
        predicted = _float_or_none(row.get("p_draw_raw")) or 0.0
        observed = max(0.0, predicted - float(global_draw_gap_value))
        return observed + float(cap_tolerance), f"{global_gap_source}:cap", "fallback_global_cap"
    chosen = min(caps, key=lambda item: item["cap"])
    details = ";".join(
        f"{item['segment_type']}={item['segment']}:cap={item['cap']:.6f}:n={item['n']}"
        for item in caps
    )
    return float(chosen["cap"]), f"{chosen['segment_type']}:{chosen['segment']}:observed_plus_tolerance", details


def _matching_segment_rows(
    row: dict[str, Any],
    calibration: dict[tuple[str, str], dict[str, Any]],
    *,
    min_segment_n: int,
) -> list[dict[str, Any]]:
    segment_keys = [
        ("draw_probability_bin", row.get("draw_prob_bin")),
        ("elo_bucket", row.get("elo_bucket")),
        ("tournament", row.get("tournament_segment")),
        ("neutral", row.get("neutral_segment")),
    ]
    matches: list[dict[str, Any]] = []
    for segment_type, segment in segment_keys:
        record = calibration.get((segment_type, str(segment)))
        if not record:
            continue
        n = int(_float_or_none(record.get("n")) or 0)
        if n < int(min_segment_n):
            continue
        gap = _float_or_none(record.get("calibration_gap"))
        observed = _float_or_none(record.get("observed_draw_rate"))
        if gap is None:
            continue
        matches.append(
            {
                "segment_type": segment_type,
                "segment": str(segment),
                "n": n,
                "gap": float(gap),
                "observed": observed,
            }
        )
    return matches


def _redistribute_draw_mass(
    p_home: float,
    p_draw: float,
    p_away: float,
    p_draw_new: float,
) -> tuple[float, float, float]:
    p_draw_new = min(1.0, max(0.0, float(p_draw_new)))
    delta = float(p_draw) - p_draw_new
    home_away_total = max(0.0, float(p_home) + float(p_away))
    if abs(delta) < 1e-15:
        return _normalize_probabilities(p_home, p_draw_new, p_away)
    if delta > 0:
        home_share = 0.5 if home_away_total <= 0 else float(p_home) / home_away_total
        away_share = 1.0 - home_share
        return _normalize_probabilities(
            float(p_home) + delta * home_share,
            p_draw_new,
            float(p_away) + delta * away_share,
        )
    increase = abs(delta)
    if home_away_total <= increase:
        p_draw_new = min(1.0, float(p_draw) + home_away_total)
        return _normalize_probabilities(0.0, p_draw_new, 0.0)
    home_share = float(p_home) / home_away_total
    away_share = 1.0 - home_share
    return _normalize_probabilities(
        max(0.0, float(p_home) - increase * home_share),
        p_draw_new,
        max(0.0, float(p_away) - increase * away_share),
    )


def _normalize_probabilities(p_home: float, p_draw: float, p_away: float) -> tuple[float, float, float]:
    values = [max(0.0, float(p_home)), max(0.0, float(p_draw)), max(0.0, float(p_away))]
    total = sum(values)
    if total <= 0:
        return (1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0)
    normalized = [value / total for value in values]
    normalized[-1] = 1.0 - normalized[0] - normalized[1]
    return float(normalized[0]), float(normalized[1]), float(normalized[2])


def _apply_platt(p_draw: float, platt: dict[str, Any]) -> float | None:
    if not bool(platt.get("available")):
        return None
    value = float(np.clip(float(p_draw), 1e-6, 1.0 - 1e-6))
    logit = math.log(value / (1.0 - value))
    x_scaled = (logit - float(platt["x_mean"])) / float(platt["x_std"])
    eta = float(platt["intercept"]) + float(platt["coef"]) * x_scaled
    eta = min(30.0, max(-30.0, eta))
    return float(1.0 / (1.0 + math.exp(-eta)))


def _probabilities_to_predictions(probabilities: pd.DataFrame) -> pd.DataFrame:
    frame = probabilities.copy()
    return pd.DataFrame(
        {
            "research_fixture_id": frame.get("research_fixture_id"),
            "source_fixture_id": frame.get("source_fixture_id"),
            "internal_match_id": frame.get("internal_match_id"),
            "match_id": frame.get("match_id"),
            "match_date": frame.get("match_date"),
            "kickoff_utc": frame.get("kickoff_utc"),
            "home_team": frame.get("home_team"),
            "away_team": frame.get("away_team"),
            "split": "future/current",
            "p_home_model": frame.get("p_home_adjusted"),
            "p_draw_model": frame.get("p_draw_adjusted"),
            "p_away_model": frame.get("p_away_adjusted"),
            "y_true": pd.NA,
            "model_name": "WeightedSoftmaxEloFormModel",
            "model_version": "v4_1_draw_recalibration_stress",
            "diagnostic_only": True,
            "feature_quality_score": frame.get("feature_quality_score"),
            "missing_feature_flags": frame.get("missing_feature_flags"),
        }
    )


def _assert_probability_frame(frame: pd.DataFrame) -> None:
    if frame.empty:
        return
    probs = frame[["p_home_adjusted", "p_draw_adjusted", "p_away_adjusted"]].astype(float)
    if (probs < -1e-12).any().any():
        raise ValueError("Adjusted probabilities must never be negative.")
    sums = probs.sum(axis=1)
    if not np.allclose(sums.to_numpy(), np.ones(len(sums)), atol=1e-8):
        raise ValueError("Adjusted probabilities must sum to one within 1e-8.")


def _prediction_leakage_view(predictions: pd.DataFrame) -> pd.DataFrame:
    keep = [
        column
        for column in (
            "model_name",
            "model_version",
            "match_id",
            "match_date",
            "home_team",
            "away_team",
            "split",
            "p_home_model",
            "p_draw_model",
            "p_away_model",
            "y_true",
        )
        if column in predictions.columns
    ]
    return predictions[keep].copy() if keep else pd.DataFrame()


def _calibration_index(frame: pd.DataFrame) -> dict[tuple[str, str], dict[str, Any]]:
    if frame.empty:
        return {}
    output: dict[tuple[str, str], dict[str, Any]] = {}
    for row in frame.to_dict("records"):
        output[(str(row.get("segment_type")), str(row.get("segment")))] = row
    return output


def _ev_lookup(ev_rows: pd.DataFrame) -> dict[tuple[str, str, str, str], dict[str, Any]]:
    output: dict[tuple[str, str, str, str], dict[str, Any]] = {}
    if ev_rows.empty:
        return output
    for row in ev_rows.to_dict("records"):
        method = _text(row.get("method"))
        outcome = _text(row.get("outcome")).casefold()
        for key_type, key in _row_keys(row):
            output[(method, key_type, key, outcome)] = row
    return output


def _lookup_ev_row(
    index: dict[tuple[str, str, str, str], dict[str, Any]],
    candidate: dict[str, Any],
    method: str,
) -> dict[str, Any]:
    outcome = _text(candidate.get("outcome")).casefold()
    for key_type, key in _row_keys(candidate):
        row = index.get((method, key_type, key, outcome))
        if row:
            return row
    return {}


def _candidate_id_lookup(candidates: pd.DataFrame) -> dict[tuple[str, str, str], str]:
    output: dict[tuple[str, str, str], str] = {}
    if candidates.empty:
        return output
    for row in candidates.to_dict("records"):
        outcome = _text(row.get("outcome")).casefold()
        candidate_id = _text(row.get("candidate_id"))
        for key_type, key in _row_keys(row):
            output[(key_type, key, outcome)] = candidate_id
    return output


def _candidate_lookup_value(index: dict[tuple[str, str, str], str], row: pd.Series) -> str:
    outcome = _text(row.get("outcome")).casefold()
    for key_type, key in _row_keys(row):
        value = index.get((key_type, key, outcome))
        if value:
            return value
    return ""


def _row_keys(row: Any) -> list[tuple[str, str]]:
    keys = []
    getter = row.get
    for column in ("research_fixture_id", "source_fixture_id", "internal_match_id", "match_id"):
        key = _normalize_key(getter(column))
        if key:
            keys.append((column, key))
    return keys


def _multi_key_index(frame: pd.DataFrame) -> dict[tuple[str, str], dict[str, Any]]:
    output: dict[tuple[str, str], dict[str, Any]] = {}
    if frame.empty:
        return output
    for row in frame.to_dict("records"):
        for key_type, key in _row_keys(row):
            output.setdefault((key_type, key), row)
    return output


def _lookup(index: dict[tuple[str, str], dict[str, Any]], row: dict[str, Any]) -> dict[str, Any]:
    for key_type, key in _row_keys(row):
        value = index.get((key_type, key))
        if value:
            return value
    return {}


def _stability_class(
    *,
    outcome: str,
    raw_flag: bool,
    global_flag: bool,
    segment_flag: bool,
    segment_ev: float | None,
    segment_edge: float | None,
) -> str:
    if outcome != "draw" and raw_flag and global_flag and segment_flag:
        return "non_draw_stable"
    if raw_flag and global_flag and segment_flag:
        return "stable_candidate"
    if raw_flag and global_flag and not segment_flag:
        return "segment_sensitive_candidate"
    if raw_flag and not global_flag and not segment_flag:
        return "draw_sensitive_candidate"
    if (segment_ev is not None and segment_ev > 0.0) and (segment_edge is not None and segment_edge > 0.0):
        return "downgraded_to_watchlist"
    if (segment_ev is not None and segment_ev <= 0.0) or (segment_edge is not None and segment_edge <= 0.0):
        return "excluded_after_calibration"
    return "unstable_candidate"


def _final_status(
    *,
    conservative_status: str,
    outcome: str,
    raw_flag: bool,
    global_flag: bool,
    segment_flag: bool,
    cap_flag: bool,
    segment_ev: float | None,
    segment_edge: float | None,
    stress_method: str,
) -> tuple[str, str]:
    status = conservative_status.strip().casefold()
    if status == "excluded":
        return "excluded", "original_conservative_excluded"
    if (segment_ev is not None and segment_ev <= 0.0) or (segment_edge is not None and segment_edge <= 0.0):
        return "excluded", "EV_or_edge_non_positive_after_calibration"
    positive_but_below = (segment_ev is not None and segment_ev > 0.0) and (
        segment_edge is not None and segment_edge > 0.0
    )
    cap_ok = cap_flag or outcome != "draw"
    if raw_flag and global_flag and segment_flag and cap_ok and status == "primary":
        return "primary_strict", f"survives_raw_global_and_{stress_method}"
    if positive_but_below:
        if outcome == "draw" and not cap_flag:
            return "watchlist", "fails_conservative_draw_cap"
        if status == "watchlist":
            return "watchlist", "original_conservative_watchlist"
        return "watchlist", "positive_EV_below_primary_threshold_after_calibration"
    return "excluded", "candidate_disappears_after_calibration"


def _enforce_one_primary_strict_per_fixture(stability: pd.DataFrame) -> pd.DataFrame:
    if stability.empty:
        return stability
    output = stability.copy()
    primary = output[output["final_status"].eq("primary_strict")].copy()
    for _, group in primary.groupby("research_fixture_id", dropna=False):
        if len(group) <= 1:
            continue
        ranked = group.sort_values(["EV_segment", "EV_global", "raw_EV"], ascending=[False, False, False])
        keep_index = ranked.index[0]
        demote = [idx for idx in ranked.index if idx != keep_index]
        output.loc[demote, "final_status"] = "watchlist"
        output.loc[demote, "downgrade_reason"] = "secondary_watchlist_max_one_primary_strict_per_fixture"
    return output


def _method_rows(ev_rows: pd.DataFrame, method: str) -> pd.DataFrame:
    if ev_rows.empty or "method" not in ev_rows.columns:
        return pd.DataFrame()
    return ev_rows[ev_rows["method"].astype(str).eq(method)].copy()


def _candidate_count(frame: pd.DataFrame) -> int:
    if frame.empty or "candidate_flag_adjusted" not in frame.columns:
        return 0
    return int(frame["candidate_flag_adjusted"].fillna(False).astype(bool).sum())


def _stability_bool_count(frame: pd.DataFrame, column: str) -> int:
    if frame.empty or column not in frame.columns:
        return 0
    return int(frame[column].fillna(False).astype(bool).sum())


def _primary_conflict_count(stability: pd.DataFrame) -> int:
    if stability.empty:
        return 0
    primary = stability[stability["final_status"].astype(str).eq("primary_strict")]
    if primary.empty:
        return 0
    return int((primary.groupby("research_fixture_id").size() > 1).sum())


def _candidate_flag(row: dict[str, Any]) -> bool:
    return _bool_value(row.get("candidate_flag_adjusted") if row else False)


def _row_float(row: dict[str, Any], *columns: str, fallback: Any = None) -> float | None:
    if row:
        for column in columns:
            value = _float_or_none(row.get(column))
            if value is not None:
                return value
    return _float_or_none(fallback)


def _fixture_token(row: Any) -> str:
    for _key_type, key in _row_keys(row):
        return key
    home = _normalize_key(row.get("home_team"))
    away = _normalize_key(row.get("away_team"))
    return f"{home}_{away}" if home or away else "unknown_fixture"


def _elo_points(value: Any) -> float | None:
    parsed = _float_or_none(value)
    if parsed is None:
        return None
    return abs(parsed) * 400.0 if abs(parsed) <= 5.0 else abs(parsed)


def _elo_bucket(abs_elo_diff: Any) -> str:
    value = _float_or_none(abs_elo_diff)
    if value is None:
        return "unknown"
    value = abs(value)
    if value < 50:
        return "0-50"
    if value < 100:
        return "50-100"
    if value < 200:
        return "100-200"
    return "200+"


def _draw_prob_bin(value: Any) -> str:
    parsed = _float_or_none(value)
    if parsed is None:
        return "unknown"
    if parsed < 0.20:
        return "0.00-0.20"
    if parsed < 0.25:
        return "0.20-0.25"
    if parsed < 0.30:
        return "0.25-0.30"
    if parsed < 0.35:
        return "0.30-0.35"
    if parsed < 0.40:
        return "0.35-0.40"
    return "0.40-1.00"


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


def _normalize_key(value: Any) -> str:
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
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
    if isinstance(value, bool):
        return value
    return _text(value).strip().casefold() in {"1", "true", "yes", "y"}


def _is_missing(value: Any) -> bool:
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def _text(value: Any, default: str = "") -> str:
    if _is_missing(value):
        return default
    return str(value)


def _first_non_missing(*values: Any) -> Any:
    for value in values:
        if not _is_missing(value) and _text(value).strip():
            return value
    return pd.NA


def _read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, low_memory=False)


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


def _count_dict(frame: pd.DataFrame, column: str) -> dict[str, int]:
    if frame.empty or column not in frame.columns:
        return {}
    counts = frame[column].fillna("unknown").astype(str).value_counts()
    return {str(index): int(value) for index, value in counts.items()}


def _max_or_none(values: Any) -> float | None:
    series = pd.to_numeric(pd.Series(values), errors="coerce").dropna()
    if series.empty:
        return None
    return round(float(series.max()), 6)


def _round_frame(frame: pd.DataFrame) -> pd.DataFrame:
    output = frame.copy()
    for column in output.columns:
        if column.startswith(("p_", "EV", "edge")) or column in {
            "raw_model_prob",
            "adjusted_model_prob_global",
            "adjusted_model_prob_segment",
            "adjusted_model_prob_cap",
            "draw_gap_applied",
            "draw_reduction",
            "draw_cap_applied",
            "observed_draw_rate",
            "predicted_draw_rate",
            "calibration_gap",
        }:
            output[column] = pd.to_numeric(output[column], errors="coerce").round(6)
    return output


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


def _escape(value: Any) -> str:
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value).replace("|", "\\|").replace("\n", " ")


def _biggest_draw_reductions(probabilities: pd.DataFrame) -> pd.DataFrame:
    columns = ["method", "fixture", "p_draw_raw", "p_draw_adjusted", "draw_reduction", "draw_gap_source"]
    if probabilities.empty:
        return pd.DataFrame(columns=columns)
    frame = probabilities[probabilities["method"].ne("raw")].copy()
    frame = frame.sort_values("draw_reduction", ascending=False)
    return frame[columns].head(15)


def _segment_gap_table(calibration_segments: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "segment_type",
        "segment",
        "n",
        "observed_draw_rate",
        "predicted_draw_rate",
        "calibration_gap",
    ]
    if calibration_segments.empty:
        return pd.DataFrame(columns=columns)
    frame = calibration_segments.copy()
    for column in columns:
        if column not in frame.columns:
            frame[column] = pd.NA
    return frame[columns].sort_values(["segment_type", "segment"]).head(100)


def _stability_markdown_table(stability: pd.DataFrame) -> str:
    columns = [
        "fixture",
        "outcome",
        "raw_model_prob",
        "adjusted_model_prob_segment",
        "raw_EV",
        "EV_segment",
        "stability_class",
        "final_status",
        "downgrade_reason",
    ]
    if stability.empty:
        return "_No candidate stability rows._"
    for column in columns:
        if column not in stability.columns:
            stability[column] = ""
    return _markdown_table(stability[columns].to_dict("records"), columns)


def _draw_candidate_summary(draw_rows: pd.DataFrame) -> str:
    if draw_rows.empty:
        return "_No draw candidates in the original conservative set._"
    counts = _count_dict(draw_rows, "final_status")
    survivors = draw_rows[draw_rows["final_status"].eq("primary_strict")]
    watchlist = draw_rows[draw_rows["final_status"].eq("watchlist")]
    excluded = draw_rows[draw_rows["final_status"].eq("excluded")]
    return "\n".join(
        [
            _kv_table(
                {
                    "draw_final_status_counts": counts,
                    "draw_primary_strict": len(survivors),
                    "draw_watchlist": len(watchlist),
                    "draw_excluded": len(excluded),
                }
            ),
            "",
            _stability_markdown_table(_round_frame(draw_rows).head(50)),
        ]
    )


def _non_draw_summary(non_draw_rows: pd.DataFrame) -> str:
    if non_draw_rows.empty:
        return "_No non-draw candidates in the original conservative set._"
    frame = non_draw_rows.copy()
    frame["EV_change_segment_vs_raw"] = pd.to_numeric(frame["EV_segment"], errors="coerce") - pd.to_numeric(
        frame["raw_EV"], errors="coerce"
    )
    columns = [
        "fixture",
        "outcome",
        "raw_EV",
        "EV_segment",
        "EV_change_segment_vs_raw",
        "stability_class",
        "final_status",
    ]
    return _markdown_table(_round_frame(frame)[columns].head(50).to_dict("records"), columns)


def _multi_outcome_summary(stability: pd.DataFrame, multi_audit: pd.DataFrame) -> str:
    primary = stability[stability.get("final_status", pd.Series(dtype=object)).eq("primary_strict")].copy()
    max_primary = int(primary.groupby("research_fixture_id").size().max()) if not primary.empty else 0
    conflict_rows = stability[
        stability.get("downgrade_reason", pd.Series(dtype=object)).astype(str).eq(
            "secondary_watchlist_max_one_primary_strict_per_fixture"
        )
    ]
    return "\n".join(
        [
            _kv_table(
                {
                    "multi_outcome_fixtures_before": len(multi_audit),
                    "max_primary_strict_per_fixture_after": max_primary,
                    "demoted_secondary_primary_conflicts": len(conflict_rows),
                }
            ),
            "",
            _stability_markdown_table(_round_frame(conflict_rows).head(50))
            if not conflict_rows.empty
            else "_No primary_strict conflicts after recalibration._",
        ]
    )


def _segment_columns() -> list[str]:
    return ["elo_bucket", "neutral_segment", "tournament_segment", "draw_prob_bin"]


def _probability_columns() -> list[str]:
    return [
        "method",
        "research_fixture_id",
        "source_fixture_id",
        "internal_match_id",
        "match_id",
        "match_date",
        "kickoff_utc",
        "fixture",
        "home_team",
        "away_team",
        "p_home_raw",
        "p_draw_raw",
        "p_away_raw",
        "p_home_adjusted",
        "p_draw_adjusted",
        "p_away_adjusted",
        "probability_sum",
        "draw_gap_applied",
        "draw_gap_source",
        "draw_cap_applied",
        "draw_reduction",
        "elo_bucket",
        "neutral_segment",
        "tournament_segment",
        "draw_prob_bin",
        "segment_gap_details",
        "platt_status",
        "feature_quality_score",
        "missing_feature_flags",
        "diagnostic_only",
    ]


def _ev_output_columns() -> list[str]:
    return [
        "method",
        "candidate_id",
        "source_candidate_id",
        "match_id",
        "internal_match_id",
        "research_fixture_id",
        "source_fixture_id",
        "join_key_type",
        "match_date",
        "kickoff_utc",
        "competition",
        "competition_type",
        "home_team",
        "away_team",
        "outcome",
        "model_prob_adjusted",
        "market_prob_novig",
        "odds_taken",
        "edge_prob_adjusted",
        "EV_adjusted",
        "candidate_flag_adjusted",
        "bet_flag",
        "stake",
        "profit",
        "has_result",
        "clv_status",
        "bookmaker",
        "price_mode",
        "num_bookmakers",
        "collected_at",
        "source",
        "source_quality_score",
        "feature_quality_score",
        "candidate_filter_reason",
        "result_win",
        "y_true",
        "ev_threshold",
        "edge_threshold",
        "min_odds",
        "max_odds",
        "diagnostic_only",
        "diagnostic_only_reason",
    ]


def _stability_columns() -> list[str]:
    return [
        "candidate_id",
        "research_fixture_id",
        "source_fixture_id",
        "match_date",
        "kickoff_utc",
        "fixture",
        "home_team",
        "away_team",
        "outcome",
        "conservative_status",
        "raw_candidate_flag",
        "global_candidate_flag",
        "segment_candidate_flag",
        "cap_candidate_flag",
        "raw_model_prob",
        "adjusted_model_prob_global",
        "adjusted_model_prob_segment",
        "adjusted_model_prob_cap",
        "raw_EV",
        "EV_global",
        "EV_segment",
        "EV_cap",
        "edge_global",
        "edge_segment",
        "edge_cap",
        "stability_class",
        "final_status",
        "downgrade_reason",
        "diagnostic_only",
    ]


if __name__ == "__main__":
    raise SystemExit(main())
