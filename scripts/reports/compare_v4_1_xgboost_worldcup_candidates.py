"""Compare v4.1 draw-adjusted World Cup candidates against XGBoost.

Diagnostic-only research. This script does not place bets, does not call
production endpoints, and does not change /predict/match.
"""

from __future__ import annotations

import argparse
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from pandas.errors import EmptyDataError

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.v4.common import md_table  # noqa: E402

DEFAULT_STABILITY = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_2026_candidate_stability_matrix.csv"
)
DEFAULT_EV_CANDIDATES = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_2026_draw_recalibrated_ev_candidates.csv"
)
DEFAULT_V4_PREDICTIONS = (
    PROJECT_ROOT / "data" / "processed" / "predictions" / "v4_1_predictions_worldcup_odds_fixtures_asof.csv"
)
DEFAULT_XGB_PREDICTIONS = (
    PROJECT_ROOT / "data" / "processed" / "predictions" / "xgboost_predictions_worldcup_odds_fixtures_asof.csv"
)
DEFAULT_ODDS = PROJECT_ROOT / "data" / "processed" / "odds" / "worldcup_odds_feature_store_asof.csv"
DEFAULT_OUTPUT = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_2026_v4_1_vs_xgboost_candidates.csv"
)
DEFAULT_REPORT = PROJECT_ROOT / "reports" / "worldcup_2026_v4_1_vs_xgboost_candidates.md"

OUTCOMES = ("home", "draw", "away")
STATUS_BASELINE = ("primary_strict", "watchlist")
XGB_MODEL_NAME = "xgboost_1x2_challenger"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Compare v4.1 and XGBoost World Cup candidates.")
    parser.add_argument("--stability", default=str(DEFAULT_STABILITY))
    parser.add_argument("--ev-candidates", default=str(DEFAULT_EV_CANDIDATES))
    parser.add_argument("--v4-predictions", default=str(DEFAULT_V4_PREDICTIONS))
    parser.add_argument("--xgb-predictions", default=str(DEFAULT_XGB_PREDICTIONS))
    parser.add_argument("--odds", default=str(DEFAULT_ODDS))
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--report-output", default=str(DEFAULT_REPORT))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    stability = _read_csv(_resolve(args.stability))
    ev_candidates = _read_csv(_resolve(args.ev_candidates))
    v4_predictions = _read_csv(_resolve(args.v4_predictions))
    xgb_predictions = _read_csv(_resolve(args.xgb_predictions))
    odds = _read_csv(_resolve(args.odds))
    comparison = build_candidate_comparison(
        stability,
        ev_candidates,
        v4_predictions,
        xgb_predictions,
        odds,
    )
    report = render_report(comparison)
    output = _resolve(args.output)
    report_output = _resolve(args.report_output)
    output.parent.mkdir(parents=True, exist_ok=True)
    report_output.parent.mkdir(parents=True, exist_ok=True)
    comparison.to_csv(output, index=False, encoding="utf-8")
    report_output.write_text(report, encoding="utf-8")
    print(f"written: {output} rows={len(comparison)}")
    print(f"written: {report_output}")
    print("diagnostic_only=true")
    print("betting_automation=false")
    return 0


def build_candidate_comparison(
    stability: pd.DataFrame,
    ev_candidates: pd.DataFrame,
    v4_predictions: pd.DataFrame,
    xgb_predictions: pd.DataFrame,
    odds: pd.DataFrame,
) -> pd.DataFrame:
    thresholds = infer_thresholds(ev_candidates)
    market_index = build_market_index(odds)
    xgb_index = build_prediction_index(xgb_predictions)
    v4_index = build_prediction_index(v4_predictions)
    rows: list[dict[str, Any]] = []

    baseline = pd.DataFrame(columns=stability.columns)
    if not stability.empty and "final_status" in stability.columns:
        baseline = stability[stability["final_status"].astype(str).isin(STATUS_BASELINE)].copy()
    for row in baseline.to_dict("records"):
        outcome = normalize_outcome(row.get("outcome"))
        xgb = lookup_prediction(xgb_index, row)
        v4 = lookup_prediction(v4_index, row)
        market = lookup_market(market_index, row, outcome)
        p_v4 = first_float(row.get("adjusted_model_prob_segment"), row.get("raw_model_prob"), v4_prob(v4, outcome))
        p_xgb = xgb_prob(xgb, outcome)
        p_market = market.get("p_market_median")
        odds_taken = market.get("odds_taken")
        ev_v4 = first_float(row.get("EV_segment"), ev_from_prob(p_v4, odds_taken))
        ev_xgb = ev_from_prob(p_xgb, odds_taken)
        edge_xgb = None if p_xgb is None or p_market is None else p_xgb - p_market
        agreement = classify_agreement_status(
            p_xgb=p_xgb,
            p_market=p_market,
            ev_xgb=ev_xgb,
            edge_xgb=edge_xgb,
            ev_threshold=thresholds["ev_threshold"],
            edge_threshold=thresholds["edge_threshold"],
        )
        final_status = final_today_status(row.get("final_status"), agreement)
        rows.append(
            comparison_record(
                row,
                outcome=outcome,
                p_v4=p_v4,
                p_xgb=p_xgb,
                p_market=p_market,
                odds_taken=odds_taken,
                ev_v4=ev_v4,
                ev_xgb=ev_xgb,
                agreement_status=agreement,
                final_today_status=final_status,
                reason=reason_for_status(agreement, row.get("final_status"), edge_xgb, ev_xgb),
                baseline_status=str(row.get("final_status", "")),
                source="baseline_candidate",
            )
        )

    baseline_all_keys = {
        (fixture_key(row), normalize_outcome(row.get("outcome")))
        for row in stability.to_dict("records")
    }
    for pred in xgb_predictions.to_dict("records"):
        for outcome in OUTCOMES:
            key = (fixture_key(pred), outcome)
            if key in baseline_all_keys:
                continue
            market = lookup_market(market_index, pred, outcome)
            p_market = market.get("p_market_median")
            odds_taken = market.get("odds_taken")
            p_xgb = xgb_prob(pred, outcome)
            edge_xgb = None if p_xgb is None or p_market is None else p_xgb - p_market
            ev_xgb = ev_from_prob(p_xgb, odds_taken)
            if not is_xgb_candidate(
                edge_xgb=edge_xgb,
                ev_xgb=ev_xgb,
                odds_taken=odds_taken,
                ev_threshold=thresholds["ev_threshold"],
                edge_threshold=thresholds["edge_threshold"],
                min_odds=thresholds["min_odds"],
                max_odds=thresholds["max_odds"],
            ):
                continue
            v4 = lookup_prediction(v4_index, pred)
            p_v4 = v4_prob(v4, outcome)
            ev_v4 = ev_from_prob(p_v4, odds_taken)
            rows.append(
                comparison_record(
                    pred,
                    outcome=outcome,
                    p_v4=p_v4,
                    p_xgb=p_xgb,
                    p_market=p_market,
                    odds_taken=odds_taken,
                    ev_v4=ev_v4,
                    ev_xgb=ev_xgb,
                    agreement_status="xgb_only",
                    final_today_status="needs_manual_review",
                    reason="XGBoost positive-EV candidate not present in v4.1 stability matrix.",
                    baseline_status="not_in_v4_1_candidates",
                    source="xgb_candidate",
                )
            )

    output = pd.DataFrame(rows, columns=output_columns())
    if not output.empty:
        output = output.sort_values(
            ["source_sort", "final_today_status", "fixture", "outcome"],
            ascending=[True, True, True, True],
        ).drop(columns=["source_sort"])
    return output


def classify_agreement_status(
    *,
    p_xgb: float | None,
    p_market: float | None,
    ev_xgb: float | None,
    edge_xgb: float | None,
    ev_threshold: float,
    edge_threshold: float,
) -> str:
    if p_xgb is None or p_market is None or ev_xgb is None or edge_xgb is None:
        return "baseline_only"
    if p_xgb <= p_market:
        return "contradicted_by_xgb"
    if ev_xgb >= ev_threshold and edge_xgb >= edge_threshold:
        return "confirmed_by_xgb"
    if ev_xgb > 0.0:
        return "weakly_confirmed"
    return "baseline_only"


def final_today_status(baseline_status: Any, agreement_status: str) -> str:
    status = str(baseline_status or "").casefold()
    if agreement_status == "confirmed_by_xgb" and status == "primary_strict":
        return "paper_track_primary"
    if agreement_status in {"confirmed_by_xgb", "weakly_confirmed"}:
        return "paper_track_watchlist"
    if agreement_status == "xgb_only":
        return "needs_manual_review"
    if agreement_status == "baseline_only":
        return "needs_manual_review"
    return "hold_out"


def is_xgb_candidate(
    *,
    edge_xgb: float | None,
    ev_xgb: float | None,
    odds_taken: float | None = None,
    ev_threshold: float,
    edge_threshold: float,
    min_odds: float = 1.40,
    max_odds: float = 8.00,
) -> bool:
    odds_ok = odds_taken is None or min_odds <= odds_taken <= max_odds
    return (
        edge_xgb is not None
        and ev_xgb is not None
        and edge_xgb >= edge_threshold
        and ev_xgb >= ev_threshold
        and odds_ok
    )


def comparison_record(
    row: dict[str, Any],
    *,
    outcome: str,
    p_v4: float | None,
    p_xgb: float | None,
    p_market: float | None,
    odds_taken: float | None,
    ev_v4: float | None,
    ev_xgb: float | None,
    agreement_status: str,
    final_today_status: str,
    reason: str,
    baseline_status: str,
    source: str,
) -> dict[str, Any]:
    home = text(row.get("home_team"))
    away = text(row.get("away_team"))
    fixture = text(row.get("fixture")) or f"{home} vs {away}".strip()
    return {
        "research_fixture_id": text(row.get("research_fixture_id")),
        "source_fixture_id": text(row.get("source_fixture_id")),
        "match_date": text(row.get("match_date")),
        "kickoff_utc": text(row.get("kickoff_utc")),
        "fixture": fixture,
        "home_team": home,
        "away_team": away,
        "outcome": outcome,
        "p_v4_1_adjusted": round_or_na(p_v4),
        "p_xgb": round_or_na(p_xgb),
        "p_market_median": round_or_na(p_market),
        "odds_taken": round_or_na(odds_taken),
        "EV_v4_1_adjusted": round_or_na(ev_v4),
        "EV_xgb": round_or_na(ev_xgb),
        "agreement_status": agreement_status,
        "final_today_status": final_today_status,
        "baseline_status": baseline_status,
        "source": source,
        "reason": reason,
        "model_name": XGB_MODEL_NAME,
        "diagnostic_only": True,
        "source_sort": 0 if source == "baseline_candidate" else 1,
    }


def reason_for_status(
    agreement_status: str,
    baseline_status: Any,
    edge_xgb: float | None,
    ev_xgb: float | None,
) -> str:
    if agreement_status == "confirmed_by_xgb":
        return f"XGBoost clears EV/edge thresholds for existing {baseline_status} outcome."
    if agreement_status == "weakly_confirmed":
        return "XGBoost is above market but below one or more candidate thresholds."
    if agreement_status == "contradicted_by_xgb":
        return "XGBoost probability is less than or equal to the market median."
    if agreement_status == "baseline_only":
        return f"v4.1 sees the edge; XGBoost does not clear market/EV checks (edge={edge_xgb}, EV={ev_xgb})."
    return agreement_status


def infer_thresholds(ev_candidates: pd.DataFrame) -> dict[str, float]:
    ev_threshold = first_series_float(ev_candidates, "ev_threshold") or 0.03
    edge_threshold = first_series_float(ev_candidates, "edge_threshold") or 0.02
    min_odds = first_series_float(ev_candidates, "min_odds") or 1.40
    max_odds = first_series_float(ev_candidates, "max_odds") or 8.00
    return {
        "ev_threshold": float(ev_threshold),
        "edge_threshold": float(edge_threshold),
        "min_odds": float(min_odds),
        "max_odds": float(max_odds),
    }


def build_market_index(odds: pd.DataFrame) -> dict[tuple[str, str, str], dict[str, float]]:
    index: dict[tuple[str, str, str], dict[str, float]] = {}
    if odds.empty:
        return index
    for _source_fixture_id, group in odds.groupby("source_fixture_id", dropna=False):
        for outcome in OUTCOMES:
            p_col = f"p_{outcome}_novig_shin"
            odds_col = f"odds_{outcome}"
            market_prob = numeric_series(group.get(p_col, pd.Series(dtype=float))).median()
            valid_odds = numeric_series(group.get(odds_col, pd.Series(dtype=float)))
            valid_odds = valid_odds[valid_odds > 1.01]
            value = {
                "p_market_median": none_if_nan(market_prob),
                "odds_taken": none_if_nan(valid_odds.max() if not valid_odds.empty else math.nan),
            }
            for row in group.to_dict("records"):
                for key_type, key in row_keys(row):
                    index[(key_type, key, outcome)] = value
    return index


def build_prediction_index(predictions: pd.DataFrame) -> dict[tuple[str, str], dict[str, Any]]:
    index: dict[tuple[str, str], dict[str, Any]] = {}
    if predictions.empty:
        return index
    for row in predictions.to_dict("records"):
        for key_type, key in row_keys(row):
            index[(key_type, key)] = row
    return index


def lookup_prediction(index: dict[tuple[str, str], dict[str, Any]], row: dict[str, Any]) -> dict[str, Any]:
    for key_type, key in row_keys(row):
        if (key_type, key) in index:
            return index[(key_type, key)]
    return {}


def lookup_market(
    index: dict[tuple[str, str, str], dict[str, float]],
    row: dict[str, Any],
    outcome: str,
) -> dict[str, float]:
    for key_type, key in row_keys(row):
        if (key_type, key, outcome) in index:
            return index[(key_type, key, outcome)]
    return {}


def xgb_prob(row: dict[str, Any], outcome: str) -> float | None:
    return first_float(row.get(f"p_{outcome}_xgb"), row.get(f"prob_{outcome}"))


def v4_prob(row: dict[str, Any], outcome: str) -> float | None:
    return first_float(row.get(f"p_{outcome}_model"), row.get(f"prob_{outcome}"))


def ev_from_prob(prob: float | None, odds_taken: float | None) -> float | None:
    if prob is None or odds_taken is None:
        return None
    return float(prob * odds_taken - 1.0)


def normalize_outcome(value: Any) -> str:
    outcome = text(value).casefold()
    if outcome in OUTCOMES:
        return outcome
    if outcome == "home_win":
        return "home"
    if outcome == "away_win":
        return "away"
    return outcome or "unknown"


def fixture_key(row: dict[str, Any]) -> str:
    for _key_type, key in row_keys(row):
        return key
    home = text(row.get("home_team")).casefold()
    away = text(row.get("away_team")).casefold()
    return f"{home}|{away}"


def row_keys(row: dict[str, Any]) -> list[tuple[str, str]]:
    keys = []
    for column in ("research_fixture_id", "source_fixture_id", "internal_match_id", "match_id"):
        key = normalize_key(row.get(column))
        if key:
            keys.append((column, key))
    return keys


def first_series_float(frame: pd.DataFrame, column: str) -> float | None:
    if frame.empty or column not in frame.columns:
        return None
    series = numeric_series(frame[column]).dropna()
    if series.empty:
        return None
    return float(series.iloc[0])


def first_float(*values: Any) -> float | None:
    for value in values:
        parsed = float_or_none(value)
        if parsed is not None:
            return parsed
    return None


def float_or_none(value: Any) -> float | None:
    try:
        if pd.isna(value):
            return None
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(parsed) or math.isinf(parsed):
        return None
    return parsed


def none_if_nan(value: Any) -> float | None:
    return float_or_none(value)


def numeric_series(values: Any) -> pd.Series:
    return pd.to_numeric(pd.Series(values), errors="coerce")


def round_or_na(value: float | None) -> Any:
    if value is None:
        return pd.NA
    return round(float(value), 6)


def normalize_key(value: Any) -> str:
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    raw = str(value).strip()
    if not raw or raw.casefold() in {"nan", "none", "<na>"}:
        return ""
    parsed = pd.to_numeric(pd.Series([raw]), errors="coerce").iloc[0]
    if not pd.isna(parsed) and float(parsed).is_integer():
        return str(int(parsed))
    return raw


def text(value: Any) -> str:
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value)


def output_columns() -> list[str]:
    return [
        "research_fixture_id",
        "source_fixture_id",
        "match_date",
        "kickoff_utc",
        "fixture",
        "home_team",
        "away_team",
        "outcome",
        "p_v4_1_adjusted",
        "p_xgb",
        "p_market_median",
        "odds_taken",
        "EV_v4_1_adjusted",
        "EV_xgb",
        "agreement_status",
        "final_today_status",
        "baseline_status",
        "source",
        "reason",
        "model_name",
        "diagnostic_only",
        "source_sort",
    ]


def render_report(comparison: pd.DataFrame) -> str:
    generated_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    counts = comparison["agreement_status"].value_counts().to_dict() if not comparison.empty else {}
    final_counts = comparison["final_today_status"].value_counts().to_dict() if not comparison.empty else {}
    current = comparison[comparison["source"].eq("baseline_candidate")].copy() if not comparison.empty else comparison
    xgb_only = comparison[comparison["agreement_status"].eq("xgb_only")].copy() if not comparison.empty else comparison
    table_columns = [
        "fixture",
        "outcome",
        "p_v4_1_adjusted",
        "p_xgb",
        "p_market_median",
        "EV_v4_1_adjusted",
        "EV_xgb",
        "agreement_status",
        "final_today_status",
    ]
    lines = [
        "# World Cup 2026 v4.1 vs XGBoost Candidates",
        "",
        f"generated_at: `{generated_at}`",
        "",
        "## Summary",
        "",
        md_table(
            ["metric", "value"],
            [
                ["rows", len(comparison)],
                ["agreement_status_counts", counts],
                ["final_today_status_counts", final_counts],
                ["diagnostic_only", True],
                ["betting_automation", False],
                ["production_touched", False],
            ],
        ),
        "",
        "## Current v4.1 Candidates",
        "",
        md_table(table_columns, frame_rows(current, table_columns)),
        "",
        "## XGBoost-only Candidates",
        "",
        md_table(table_columns, frame_rows(xgb_only, table_columns)),
        "",
        "## Warnings",
        "",
        "- diagnostic_only: `true`",
        "- no real bets",
        "- no betting automation",
        "- no realized ROI",
        "- no production promotion",
    ]
    return "\n".join(lines) + "\n"


def frame_rows(frame: pd.DataFrame, columns: list[str]) -> list[list[Any]]:
    if frame.empty:
        return []
    return [[row.get(column) for column in columns] for row in frame[columns].to_dict("records")]


def _read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(path, low_memory=False)
    except EmptyDataError:
        return pd.DataFrame()


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


if __name__ == "__main__":
    raise SystemExit(main())
