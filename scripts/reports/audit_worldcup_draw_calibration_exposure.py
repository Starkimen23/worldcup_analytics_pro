"""Audit draw calibration and multi-outcome exposure for World Cup candidates.

Offline research only. This script does not place bets, automate betting, or
touch production endpoints.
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


DEFAULT_FIXTURE_CANDIDATES = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_2026_fixture_level_candidates.csv"
)
DEFAULT_FEATURE_DUMP = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_2026_candidate_feature_dump.csv"
)
DEFAULT_PREDICTIONS = (
    PROJECT_ROOT / "data" / "processed" / "predictions" / "v4_1_predictions_worldcup_odds_fixtures_asof.csv"
)
DEFAULT_ODDS = PROJECT_ROOT / "data" / "processed" / "odds" / "worldcup_odds_feature_store_asof.csv"
DEFAULT_MATCH_FEATURES = PROJECT_ROOT / "data" / "processed" / "v4" / "match_feature_store_asof.csv"
DEFAULT_HISTORICAL_PREDICTIONS = (
    PROJECT_ROOT / "data" / "processed" / "predictions" / "v4_1_predictions_asof.csv"
)
DEFAULT_AUDIT = PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_2026_ev_candidates_audit.csv"
DEFAULT_DRAW_REPORT = PROJECT_ROOT / "reports" / "worldcup_2026_draw_edge_audit.md"
DEFAULT_MULTI_REPORT = PROJECT_ROOT / "reports" / "worldcup_2026_multi_outcome_exposure_audit.md"
DEFAULT_CONSERVATIVE = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_2026_conservative_candidates.csv"
)
DEFAULT_DRAW_AUDIT = PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_2026_draw_edge_audit.csv"
DEFAULT_MULTI_AUDIT = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_2026_multi_outcome_exposure_audit.csv"
)
DEFAULT_CALIBRATION = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_2026_draw_calibration_segments.csv"
)
OUTCOMES = ("home", "draw", "away")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit draw calibration and multi-outcome exposure.")
    parser.add_argument("--fixture-candidates", default=str(DEFAULT_FIXTURE_CANDIDATES))
    parser.add_argument("--feature-dump", default=str(DEFAULT_FEATURE_DUMP))
    parser.add_argument("--predictions", default=str(DEFAULT_PREDICTIONS))
    parser.add_argument("--odds", default=str(DEFAULT_ODDS))
    parser.add_argument("--match-features", default=str(DEFAULT_MATCH_FEATURES))
    parser.add_argument("--historical-predictions", default=str(DEFAULT_HISTORICAL_PREDICTIONS))
    parser.add_argument("--candidate-audit", default=str(DEFAULT_AUDIT))
    parser.add_argument("--draw-report", default=str(DEFAULT_DRAW_REPORT))
    parser.add_argument("--multi-report", default=str(DEFAULT_MULTI_REPORT))
    parser.add_argument("--conservative-output", default=str(DEFAULT_CONSERVATIVE))
    parser.add_argument("--draw-audit-output", default=str(DEFAULT_DRAW_AUDIT))
    parser.add_argument("--multi-audit-output", default=str(DEFAULT_MULTI_AUDIT))
    parser.add_argument("--calibration-output", default=str(DEFAULT_CALIBRATION))
    parser.add_argument("--bad-calibration-gap", type=float, default=0.05)
    parser.add_argument("--min-segment-n", type=int, default=100)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    fixture_candidates = _read_csv(_resolve(args.fixture_candidates))
    feature_dump = _read_csv(_resolve(args.feature_dump))
    predictions = _read_csv(_resolve(args.predictions))
    odds = _read_csv(_resolve(args.odds))
    match_features = _read_csv(_resolve(args.match_features))
    historical_predictions = _read_csv(_resolve(args.historical_predictions))
    candidate_audit = _read_csv(_resolve(args.candidate_audit))
    outputs = build_draw_calibration_outputs(
        fixture_candidates,
        feature_dump,
        predictions,
        odds,
        match_features,
        historical_predictions,
        candidate_audit=candidate_audit,
        bad_calibration_gap=args.bad_calibration_gap,
        min_segment_n=args.min_segment_n,
    )
    _write_outputs(args, outputs)
    return 0


def build_draw_calibration_outputs(
    fixture_candidates: pd.DataFrame,
    feature_dump: pd.DataFrame,
    predictions: pd.DataFrame,
    odds: pd.DataFrame,
    match_features: pd.DataFrame,
    historical_predictions: pd.DataFrame,
    *,
    candidate_audit: pd.DataFrame | None = None,
    bad_calibration_gap: float = 0.05,
    min_segment_n: int = 100,
) -> dict[str, pd.DataFrame | dict[str, Any]]:
    """Build draw calibration, multi-outcome, and conservative candidate outputs."""

    _ = predictions, odds  # Inputs are part of the report contract; current calculations use derived files.
    historical = prepare_historical_draw_frame(historical_predictions, match_features)
    calibration = build_draw_calibration_tables(historical)
    draw_audit = build_draw_edge_audit(
        fixture_candidates,
        feature_dump,
        calibration,
        bad_calibration_gap=bad_calibration_gap,
        min_segment_n=min_segment_n,
    )
    multi_audit = build_multi_outcome_audit(fixture_candidates, feature_dump)
    conservative = build_conservative_candidates(
        feature_dump,
        fixture_candidates,
        draw_audit,
        multi_audit,
        candidate_audit=candidate_audit if candidate_audit is not None else pd.DataFrame(),
    )
    return {
        "draw_audit": draw_audit,
        "multi_audit": multi_audit,
        "conservative": conservative,
        "calibration": calibration,
        "summary": {
            "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
            "draw_candidates": int(len(draw_audit)),
            "multi_outcome_fixtures": int(len(multi_audit)),
            "historical_rows": int(len(historical)),
            "diagnostic_only": True,
        },
    }


def prepare_historical_draw_frame(predictions: pd.DataFrame, match_features: pd.DataFrame) -> pd.DataFrame:
    """Return historical predictions with draw labels and calibration segments."""

    if predictions.empty:
        return pd.DataFrame(columns=_historical_columns())
    frame = predictions.copy()
    if "match_id" in frame.columns and not match_features.empty:
        extras = match_features[[column for column in ("match_id", "match_importance", "neutral", "elo_diff_pre") if column in match_features.columns]].copy()
        frame = frame.merge(extras, on="match_id", how="left", suffixes=("", "_features"))
        if "match_importance_features" in frame.columns:
            frame["match_importance"] = frame.get("match_importance").fillna(frame["match_importance_features"])
        if "neutral_features" in frame.columns:
            frame["neutral"] = frame.get("neutral").fillna(frame["neutral_features"])
        if "elo_diff_pre" in frame.columns and "elo_diff" not in frame.columns:
            frame["elo_diff"] = frame["elo_diff_pre"]
    frame = frame[frame.get("y_true", pd.Series(dtype=object)).astype(str).isin({"home_win", "draw", "away_win"})].copy()
    if frame.empty:
        return pd.DataFrame(columns=_historical_columns())
    frame["p_draw_model"] = pd.to_numeric(frame["p_draw_model"], errors="coerce")
    frame["draw_actual"] = frame["y_true"].astype(str).eq("draw").astype(float)
    frame["draw_brier_component"] = (frame["p_draw_model"] - frame["draw_actual"]) ** 2
    frame["abs_elo_diff_raw"] = pd.to_numeric(frame.get("elo_diff"), errors="coerce").abs()
    frame["elo_bucket"] = frame["abs_elo_diff_raw"].map(_elo_bucket)
    frame["neutral_segment"] = frame.get("neutral", False).map(_bool_value).map(lambda value: "neutral" if value else "non_neutral")
    frame["tournament_segment"] = frame.get("match_importance", "").astype(str).map(
        lambda value: "major_tournament" if value == "major_tournament" else "other"
    )
    frame["draw_prob_bin"] = frame["p_draw_model"].map(_draw_prob_bin)
    return frame[_historical_columns()]


def build_draw_calibration_tables(historical: pd.DataFrame) -> pd.DataFrame:
    """Return segment-level draw calibration rows."""

    columns = [
        "segment_type",
        "segment",
        "n",
        "draw_brier",
        "draw_ece",
        "observed_draw_rate",
        "predicted_draw_rate",
        "calibration_gap",
    ]
    if historical.empty:
        return pd.DataFrame(columns=columns)
    rows: list[dict[str, Any]] = []
    for segment_type, column in (
        ("elo_bucket", "elo_bucket"),
        ("neutral", "neutral_segment"),
        ("tournament", "tournament_segment"),
        ("draw_probability_bin", "draw_prob_bin"),
    ):
        for segment, group in historical.groupby(column, dropna=False):
            rows.append(_calibration_row(group, segment_type, str(segment)))
    rows.append(_calibration_row(historical, "overall", "all"))
    return pd.DataFrame(rows, columns=columns)


def build_draw_edge_audit(
    fixture_candidates: pd.DataFrame,
    feature_dump: pd.DataFrame,
    calibration: pd.DataFrame,
    *,
    bad_calibration_gap: float,
    min_segment_n: int,
) -> pd.DataFrame:
    """Return one row per draw candidate with historical calibration context."""

    draw_candidates = feature_dump[feature_dump.get("outcome", pd.Series(dtype=object)).astype(str).eq("draw")].copy()
    fixture_index = _multi_key_index(fixture_candidates)
    rows: list[dict[str, Any]] = []
    for candidate in draw_candidates.to_dict("records"):
        fixture = _lookup(fixture_index, candidate)
        p_draw = _float_or_none(_first(candidate, fixture, "p_draw_model"))
        market_draw = _float_or_none(fixture.get("market_median_prob_draw"))
        draw_edge = None if p_draw is None or market_draw is None else p_draw - market_draw
        elo_bucket = _elo_bucket((_float_or_none(candidate.get("elo_diff")) or 0.0) * 400.0)
        neutral_segment = "neutral" if _bool_value(candidate.get("is_neutral") if "is_neutral" in candidate else candidate.get("neutral_flag")) else "non_neutral"
        tournament_segment = "major_tournament" if _bool_value(candidate.get("is_major_tournament")) else "other"
        draw_prob_bin = _draw_prob_bin(p_draw)
        segment_rows = _segment_matches(calibration, elo_bucket, neutral_segment, tournament_segment, draw_prob_bin)
        worst_gap = _worst_abs_gap(segment_rows)
        low_n = bool((pd.to_numeric(segment_rows.get("n"), errors="coerce") < min_segment_n).any()) if not segment_rows.empty else True
        calibration_bad = bool(worst_gap is not None and worst_gap > bad_calibration_gap)
        rows.append(
            {
                "candidate_id": candidate.get("candidate_id"),
                "research_fixture_id": candidate.get("research_fixture_id"),
                "source_fixture_id": candidate.get("source_fixture_id"),
                "match_date": candidate.get("match_date"),
                "kickoff_utc": candidate.get("kickoff_utc"),
                "fixture": candidate.get("fixture"),
                "home_team": candidate.get("home_team"),
                "away_team": candidate.get("away_team"),
                "p_home_model": _float_or_none(_first(candidate, fixture, "p_home_model")),
                "p_draw_model": p_draw,
                "p_away_model": _float_or_none(_first(candidate, fixture, "p_away_model")),
                "market_median_prob_home": _float_or_none(fixture.get("market_median_prob_home")),
                "market_median_prob_draw": market_draw,
                "market_median_prob_away": _float_or_none(fixture.get("market_median_prob_away")),
                "draw_edge": draw_edge,
                "draw_edge_class": _draw_edge_class(draw_edge),
                "elo_bucket": elo_bucket,
                "neutral_segment": neutral_segment,
                "tournament_segment": tournament_segment,
                "draw_prob_bin": draw_prob_bin,
                "historical_worst_abs_calibration_gap": worst_gap,
                "historical_segment_low_n": low_n,
                "draw_calibration_bad": calibration_bad,
                "confidence_adjustment": "lower_confidence" if calibration_bad or low_n else "ok",
                "diagnostic_only": True,
            }
        )
    return pd.DataFrame(rows, columns=_draw_audit_columns())


def build_multi_outcome_audit(fixture_candidates: pd.DataFrame, feature_dump: pd.DataFrame) -> pd.DataFrame:
    """Return one row per fixture with 2+ candidate outcomes."""

    if fixture_candidates.empty:
        return pd.DataFrame(columns=_multi_audit_columns())
    rows = []
    candidate_groups = feature_dump.groupby("research_fixture_id", dropna=False)
    for fixture in fixture_candidates.to_dict("records"):
        if int(_float_or_none(fixture.get("candidate_count")) or 0) < 2:
            continue
        key = fixture.get("research_fixture_id")
        candidates = candidate_groups.get_group(key).copy() if key in candidate_groups.groups else pd.DataFrame()
        candidate_outcomes = _outcome_list(fixture.get("candidate_outcomes"))
        market_favorite = str(fixture.get("market_favorite") or "")
        model_sum = float(pd.to_numeric(candidates.get("model_prob"), errors="coerce").sum()) if not candidates.empty else 0.0
        market_prob_sum = _market_sum_for_outcomes(fixture, candidate_outcomes)
        ev_median_best = _best_ev_median(candidates, fixture)
        rows.append(
            {
                "research_fixture_id": fixture.get("research_fixture_id"),
                "source_fixture_id": fixture.get("source_fixture_id"),
                "match_date": fixture.get("match_date"),
                "kickoff_utc": fixture.get("kickoff_utc"),
                "fixture": fixture.get("fixture"),
                "candidate_outcomes": ",".join(candidate_outcomes),
                "candidate_count": len(candidate_outcomes),
                "market_favorite": market_favorite,
                "sum_model_prob_candidates": model_sum,
                "sum_market_median_prob_candidates": market_prob_sum,
                "exposure_type": _exposure_type(candidate_outcomes, market_favorite),
                "best_EV_median_in_fixture": ev_median_best,
                "diagnostic_only": True,
            }
        )
    return pd.DataFrame(rows, columns=_multi_audit_columns())


def build_conservative_candidates(
    feature_dump: pd.DataFrame,
    fixture_candidates: pd.DataFrame,
    draw_audit: pd.DataFrame,
    multi_audit: pd.DataFrame,
    *,
    candidate_audit: pd.DataFrame,
) -> pd.DataFrame:
    """Return conservative candidate selection with max one primary per fixture."""

    candidate_index = _candidate_index(candidate_audit)
    fixture_index = _multi_key_index(fixture_candidates)
    draw_index = {str(row.get("candidate_id")): row for row in draw_audit.to_dict("records")}
    multi_fixture_ids = set(multi_audit.get("research_fixture_id", pd.Series(dtype=object)).astype(str))
    rows = []
    for candidate in feature_dump.to_dict("records"):
        audit = candidate_index.get(str(candidate.get("candidate_id")), {})
        fixture = _lookup(fixture_index, candidate)
        draw = draw_index.get(str(candidate.get("candidate_id")), {})
        grade = str(audit.get("candidate_grade") or "UNRATED")
        ev_median = _ev_median_for_candidate(candidate, fixture)
        draw_extreme_bad = (
            str(candidate.get("outcome")) == "draw"
            and str(draw.get("draw_edge_class")) == "extreme"
            and _bool_value(draw.get("draw_calibration_bad"))
        )
        eligible = grade in {"A", "B"} and not draw_extreme_bad
        risk_penalty = _risk_penalty(candidate, audit, draw, str(candidate.get("research_fixture_id")) in multi_fixture_ids)
        rows.append(
            {
                "candidate_id": candidate.get("candidate_id"),
                "research_fixture_id": candidate.get("research_fixture_id"),
                "source_fixture_id": candidate.get("source_fixture_id"),
                "match_date": candidate.get("match_date"),
                "kickoff_utc": candidate.get("kickoff_utc"),
                "fixture": candidate.get("fixture"),
                "home_team": candidate.get("home_team"),
                "away_team": candidate.get("away_team"),
                "outcome": candidate.get("outcome"),
                "candidate_grade": grade,
                "model_prob": _float_or_none(candidate.get("model_prob")),
                "odds_taken": _float_or_none(candidate.get("odds_taken")),
                "EV_best": _float_or_none(audit.get("EV_best") if audit else candidate.get("ev")),
                "EV_median": ev_median,
                "risk_penalty": risk_penalty,
                "risk_adjusted_EV_median": None if ev_median is None else ev_median - risk_penalty,
                "draw_edge_class": draw.get("draw_edge_class"),
                "draw_calibration_bad": bool(_bool_value(draw.get("draw_calibration_bad"))),
                "exposure_type": _fixture_exposure_type(candidate.get("research_fixture_id"), multi_audit),
                "eligible_for_primary": bool(eligible),
                "conservative_status": "watchlist" if eligible else "excluded",
                "selection_reason": "" if eligible else _exclusion_reason(grade, draw_extreme_bad),
                "diagnostic_only": True,
            }
        )
    output = pd.DataFrame(rows)
    if output.empty:
        return pd.DataFrame(columns=_conservative_columns())
    primary_ids = []
    for _fixture_id, group in output[output["eligible_for_primary"]].groupby("research_fixture_id", dropna=False):
        ranked = group.sort_values(["risk_adjusted_EV_median", "EV_median"], ascending=[False, False])
        if not ranked.empty:
            primary_ids.append(ranked.iloc[0]["candidate_id"])
    output.loc[output["candidate_id"].isin(primary_ids), "conservative_status"] = "primary"
    output.loc[output["candidate_id"].isin(primary_ids), "selection_reason"] = "best_risk_adjusted_EV_median_for_fixture"
    output.loc[(output["eligible_for_primary"]) & (~output["candidate_id"].isin(primary_ids)), "selection_reason"] = "secondary_watchlist_max_one_primary_per_fixture"
    return output[_conservative_columns()].sort_values(["match_date", "fixture", "conservative_status", "risk_adjusted_EV_median"])


def render_draw_report(draw_audit: pd.DataFrame, calibration: pd.DataFrame, summary: dict[str, Any]) -> str:
    lines = [
        "# World Cup 2026 Draw Edge Calibration Audit",
        "",
        "Offline audit only. Draw candidates are paper-tracking signals, not bets or realized edge.",
        "",
        "## Summary",
        "",
        _kv_table(
            {
                "generated_at": summary.get("generated_at"),
                "draw_candidates": len(draw_audit),
                "draw_edge_classes": _count_dict(draw_audit, "draw_edge_class"),
                "draw_calibration_bad_rows": int(draw_audit.get("draw_calibration_bad", pd.Series(dtype=bool)).sum()) if not draw_audit.empty else 0,
                "historical_rows": summary.get("historical_rows"),
                "diagnostic_only": True,
            }
        ),
        "",
        "## Draw Candidates",
        "",
        _markdown_table(_round(draw_audit)[[
            "match_date",
            "fixture",
            "p_home_model",
            "p_draw_model",
            "p_away_model",
            "market_median_prob_home",
            "market_median_prob_draw",
            "market_median_prob_away",
            "draw_edge",
            "draw_edge_class",
            "confidence_adjustment",
        ]].to_dict("records") if not draw_audit.empty else [], [
            "match_date",
            "fixture",
            "p_home_model",
            "p_draw_model",
            "p_away_model",
            "market_median_prob_home",
            "market_median_prob_draw",
            "market_median_prob_away",
            "draw_edge",
            "draw_edge_class",
            "confidence_adjustment",
        ]),
        "",
        "## Historical Draw Calibration",
        "",
        _markdown_table(_round(calibration).to_dict("records"), calibration.columns.tolist()),
        "",
        "## Interpretation",
        "",
        "- Positive `draw_edge` means model draw probability is above no-vig market median probability.",
        "- `mild`, `moderate`, `aggressive`, and `extreme` describe size of disagreement, not recommendation strength.",
        "- If historical calibration gap is poor in similar segments, confidence is lowered.",
        "- No ROI/profit is calculated for future fixtures.",
    ]
    return "\n".join(lines) + "\n"


def render_multi_report(multi_audit: pd.DataFrame, conservative: pd.DataFrame, summary: dict[str, Any]) -> str:
    lines = [
        "# World Cup 2026 Multi-Outcome Exposure Audit",
        "",
        "Offline audit only. Multi-outcome exposure is a model-risk view, not a betting instruction.",
        "",
        "## Summary",
        "",
        _kv_table(
            {
                "generated_at": summary.get("generated_at"),
                "multi_outcome_fixtures": len(multi_audit),
                "exposure_types": _count_dict(multi_audit, "exposure_type"),
                "primary_conservative_candidates": int((conservative.get("conservative_status", pd.Series(dtype=object)) == "primary").sum()) if not conservative.empty else 0,
                "watchlist_candidates": int((conservative.get("conservative_status", pd.Series(dtype=object)) == "watchlist").sum()) if not conservative.empty else 0,
                "excluded_candidates": int((conservative.get("conservative_status", pd.Series(dtype=object)) == "excluded").sum()) if not conservative.empty else 0,
                "diagnostic_only": True,
            }
        ),
        "",
        "## Multi-Outcome Fixtures",
        "",
        _markdown_table(_round(multi_audit).to_dict("records"), multi_audit.columns.tolist()),
        "",
        "## Conservative Candidate Split",
        "",
        _markdown_table(_round(conservative)[[
            "match_date",
            "fixture",
            "outcome",
            "candidate_grade",
            "EV_median",
            "risk_adjusted_EV_median",
            "conservative_status",
            "selection_reason",
        ]].to_dict("records") if not conservative.empty else [], [
            "match_date",
            "fixture",
            "outcome",
            "candidate_grade",
            "EV_median",
            "risk_adjusted_EV_median",
            "conservative_status",
            "selection_reason",
        ]),
        "",
        "## Interpretation",
        "",
        "- Conservative primary selection allows at most one primary candidate per fixture.",
        "- Secondary/watchlist rows remain useful for monitoring but are not primary signals.",
        "- Multi-outcome exposure can indicate a broad market-favorite fade or an inconsistent signal.",
        "- No betting automation is generated.",
    ]
    return "\n".join(lines) + "\n"


def _write_outputs(args: argparse.Namespace, outputs: dict[str, pd.DataFrame | dict[str, Any]]) -> None:
    draw_audit = outputs["draw_audit"]  # type: ignore[assignment]
    multi_audit = outputs["multi_audit"]  # type: ignore[assignment]
    conservative = outputs["conservative"]  # type: ignore[assignment]
    calibration = outputs["calibration"]  # type: ignore[assignment]
    summary = outputs["summary"]  # type: ignore[assignment]
    assert isinstance(draw_audit, pd.DataFrame)
    assert isinstance(multi_audit, pd.DataFrame)
    assert isinstance(conservative, pd.DataFrame)
    assert isinstance(calibration, pd.DataFrame)
    assert isinstance(summary, dict)
    for path in (
        args.draw_report,
        args.multi_report,
        args.conservative_output,
        args.draw_audit_output,
        args.multi_audit_output,
        args.calibration_output,
    ):
        _resolve(path).parent.mkdir(parents=True, exist_ok=True)
    draw_audit.to_csv(_resolve(args.draw_audit_output), index=False, encoding="utf-8")
    multi_audit.to_csv(_resolve(args.multi_audit_output), index=False, encoding="utf-8")
    conservative.to_csv(_resolve(args.conservative_output), index=False, encoding="utf-8")
    calibration.to_csv(_resolve(args.calibration_output), index=False, encoding="utf-8")
    _resolve(args.draw_report).write_text(render_draw_report(draw_audit, calibration, summary), encoding="utf-8")
    _resolve(args.multi_report).write_text(render_multi_report(multi_audit, conservative, summary), encoding="utf-8")
    print(f"written: {_resolve(args.draw_report)}")
    print(f"written: {_resolve(args.multi_report)}")
    print(f"written: {_resolve(args.conservative_output)} rows={len(conservative)}")


def _calibration_row(group: pd.DataFrame, segment_type: str, segment: str) -> dict[str, Any]:
    observed = float(group["draw_actual"].mean()) if not group.empty else math.nan
    predicted = float(group["p_draw_model"].mean()) if not group.empty else math.nan
    return {
        "segment_type": segment_type,
        "segment": segment,
        "n": int(len(group)),
        "draw_brier": float(group["draw_brier_component"].mean()) if not group.empty else math.nan,
        "draw_ece": abs(predicted - observed) if not group.empty else math.nan,
        "observed_draw_rate": observed,
        "predicted_draw_rate": predicted,
        "calibration_gap": predicted - observed,
    }


def _segment_matches(calibration: pd.DataFrame, elo_bucket: str, neutral_segment: str, tournament_segment: str, draw_prob_bin: str) -> pd.DataFrame:
    if calibration.empty:
        return calibration
    mask = (
        ((calibration["segment_type"] == "elo_bucket") & (calibration["segment"] == elo_bucket))
        | ((calibration["segment_type"] == "neutral") & (calibration["segment"] == neutral_segment))
        | ((calibration["segment_type"] == "tournament") & (calibration["segment"] == tournament_segment))
        | ((calibration["segment_type"] == "draw_probability_bin") & (calibration["segment"] == draw_prob_bin))
    )
    return calibration[mask].copy()


def _worst_abs_gap(segment_rows: pd.DataFrame) -> float | None:
    if segment_rows.empty:
        return None
    values = pd.to_numeric(segment_rows["calibration_gap"], errors="coerce").abs().dropna()
    return None if values.empty else float(values.max())


def _draw_edge_class(edge: float | None) -> str:
    if edge is None:
        return "unknown"
    if edge < 0.03:
        return "mild"
    if edge < 0.07:
        return "moderate"
    if edge < 0.12:
        return "aggressive"
    return "extreme"


def _exposure_type(candidate_outcomes: list[str], market_favorite: str) -> str:
    outcomes = set(candidate_outcomes)
    if "draw" in outcomes and market_favorite in outcomes:
        return "favorite_plus_draw"
    if "draw" in outcomes and any(outcome in outcomes and outcome != market_favorite for outcome in ("home", "away")):
        return "draw_plus_underdog"
    if market_favorite and market_favorite not in outcomes and len(outcomes) >= 2:
        return "broad_fade_market_favorite"
    return "inconsistent_signal"


def _market_sum_for_outcomes(fixture: dict[str, Any], outcomes: list[str]) -> float:
    return sum(_float_or_none(fixture.get(f"market_median_prob_{outcome}")) or 0.0 for outcome in outcomes)


def _best_ev_median(candidates: pd.DataFrame, fixture: dict[str, Any]) -> float | None:
    values = []
    for row in candidates.to_dict("records"):
        values.append(_ev_median_for_candidate(row, fixture))
    clean = [value for value in values if value is not None]
    return max(clean) if clean else None


def _ev_median_for_candidate(candidate: dict[str, Any], fixture: dict[str, Any]) -> float | None:
    outcome = str(candidate.get("outcome") or "")
    model_prob = _float_or_none(candidate.get("model_prob"))
    if model_prob is None:
        return None
    market_prob = _float_or_none(fixture.get(f"market_median_prob_{outcome}"))
    if market_prob is None or market_prob <= 0:
        return None
    return model_prob * (1.0 / market_prob) - 1.0


def _risk_penalty(candidate: dict[str, Any], audit: dict[str, Any], draw: dict[str, Any], is_multi_fixture: bool) -> float:
    penalty = 0.0
    if str(audit.get("candidate_grade")) == "B":
        penalty += 0.01
    if str(draw.get("draw_edge_class")) == "aggressive":
        penalty += 0.03
    if str(draw.get("draw_edge_class")) == "extreme":
        penalty += 0.08
    if _bool_value(draw.get("draw_calibration_bad")):
        penalty += 0.05
    if is_multi_fixture:
        penalty += 0.02
    if str(candidate.get("missing_feature_flags") or "").strip():
        penalty += 0.03
    return penalty


def _exclusion_reason(grade: str, draw_extreme_bad: bool) -> str:
    reasons = []
    if grade not in {"A", "B"}:
        reasons.append("grade_not_A_or_B")
    if draw_extreme_bad:
        reasons.append("extreme_draw_edge_bad_historical_calibration")
    return ";".join(reasons) or "not_eligible"


def _fixture_exposure_type(research_fixture_id: Any, multi_audit: pd.DataFrame) -> Any:
    if multi_audit.empty:
        return ""
    match = multi_audit[multi_audit["research_fixture_id"].astype(str) == str(research_fixture_id)]
    if match.empty:
        return ""
    return match.iloc[0]["exposure_type"]


def _candidate_index(candidate_audit: pd.DataFrame) -> dict[str, dict[str, Any]]:
    if candidate_audit.empty or "candidate_id" not in candidate_audit.columns:
        return {}
    return {str(row.get("candidate_id")): row for row in candidate_audit.to_dict("records")}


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


def _outcome_list(value: Any) -> list[str]:
    raw = [item.strip().casefold() for item in str(value or "").split(",") if item.strip()]
    return [outcome for outcome in ("home", "draw", "away") if outcome in raw]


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


def _count_dict(frame: pd.DataFrame, column: str) -> dict[str, int]:
    if frame.empty or column not in frame.columns:
        return {}
    counts = frame[column].fillna("unknown").astype(str).value_counts()
    return {str(index): int(value) for index, value in counts.items()}


def _round(frame: pd.DataFrame) -> pd.DataFrame:
    output = frame.copy()
    numeric_columns = {
        "p_home_model",
        "p_draw_model",
        "p_away_model",
        "market_median_prob_home",
        "market_median_prob_draw",
        "market_median_prob_away",
        "draw_edge",
        "historical_worst_abs_calibration_gap",
        "sum_model_prob_candidates",
        "sum_market_median_prob_candidates",
        "best_EV_median_in_fixture",
        "EV_best",
        "EV_median",
        "risk_penalty",
        "risk_adjusted_EV_median",
        "draw_brier",
        "draw_ece",
        "observed_draw_rate",
        "predicted_draw_rate",
        "calibration_gap",
    }
    for column in output.columns:
        if column in numeric_columns:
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


def _historical_columns() -> list[str]:
    return [
        "match_id",
        "match_date",
        "split",
        "p_draw_model",
        "y_true",
        "draw_actual",
        "draw_brier_component",
        "abs_elo_diff_raw",
        "elo_bucket",
        "neutral_segment",
        "tournament_segment",
        "draw_prob_bin",
    ]


def _draw_audit_columns() -> list[str]:
    return [
        "candidate_id",
        "research_fixture_id",
        "source_fixture_id",
        "match_date",
        "kickoff_utc",
        "fixture",
        "home_team",
        "away_team",
        "p_home_model",
        "p_draw_model",
        "p_away_model",
        "market_median_prob_home",
        "market_median_prob_draw",
        "market_median_prob_away",
        "draw_edge",
        "draw_edge_class",
        "elo_bucket",
        "neutral_segment",
        "tournament_segment",
        "draw_prob_bin",
        "historical_worst_abs_calibration_gap",
        "historical_segment_low_n",
        "draw_calibration_bad",
        "confidence_adjustment",
        "diagnostic_only",
    ]


def _multi_audit_columns() -> list[str]:
    return [
        "research_fixture_id",
        "source_fixture_id",
        "match_date",
        "kickoff_utc",
        "fixture",
        "candidate_outcomes",
        "candidate_count",
        "market_favorite",
        "sum_model_prob_candidates",
        "sum_market_median_prob_candidates",
        "exposure_type",
        "best_EV_median_in_fixture",
        "diagnostic_only",
    ]


def _conservative_columns() -> list[str]:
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
        "candidate_grade",
        "model_prob",
        "odds_taken",
        "EV_best",
        "EV_median",
        "risk_penalty",
        "risk_adjusted_EV_median",
        "draw_edge_class",
        "draw_calibration_bad",
        "exposure_type",
        "eligible_for_primary",
        "conservative_status",
        "selection_reason",
        "diagnostic_only",
    ]


if __name__ == "__main__":
    raise SystemExit(main())
