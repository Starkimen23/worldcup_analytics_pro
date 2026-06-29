"""Metrics for offline market-edge backtests."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

from src.odds.schemas import LeakageCheck


def probability_metrics_from_predictions(predictions: pd.DataFrame) -> dict[str, Any]:
    """Compute 1X2 model metrics from one row per match."""
    required = {"p_home_model", "p_draw_model", "p_away_model", "y_true"}
    missing = required.difference(predictions.columns)
    if missing:
        raise ValueError(f"Predictions missing required columns: {sorted(missing)}")
    frame = predictions.drop_duplicates(subset=["match_id"]).copy()
    if frame.empty:
        return {
            "number_of_matches": 0,
            "log_loss": None,
            "brier_score": None,
            "ranked_probability_score": None,
            "ece": None,
            "ece_by_class": {},
            "reliability_by_class": {},
        }
    labels = ["home_win", "draw", "away_win"]
    prob_cols = ["p_home_model", "p_draw_model", "p_away_model"]
    probs = frame[prob_cols].astype(float).to_numpy()
    probs = probs / probs.sum(axis=1, keepdims=True)
    y = frame["y_true"].astype(str).to_list()
    y_index = np.asarray([labels.index(item) for item in y], dtype=int)
    pred_index = probs.argmax(axis=1)
    log_loss = float(-np.log(np.maximum(probs[np.arange(len(probs)), y_index], 1e-12)).mean())
    brier = float(
        np.mean(
            [
                sum(
                    (probs[row_idx, col_idx] - (1.0 if col_idx == y_index[row_idx] else 0.0))
                    ** 2
                    for col_idx in range(3)
                )
                for row_idx in range(len(probs))
            ]
        )
    )
    rps_values = []
    for row_idx in range(len(probs)):
        rps = 0.0
        for col_idx in range(2):
            cum_prob = float(probs[row_idx, : col_idx + 1].sum())
            cum_actual = 1.0 if y_index[row_idx] <= col_idx else 0.0
            rps += (cum_prob - cum_actual) ** 2
        rps_values.append(rps / 2.0)
    ece = expected_calibration_error(
        confidences=probs.max(axis=1),
        correct=(pred_index == y_index).astype(int),
    )
    return {
        "number_of_matches": int(len(frame)),
        "log_loss": round(log_loss, 6),
        "brier_score": round(brier, 6),
        "ranked_probability_score": round(float(np.mean(rps_values)), 6),
        "ece": round(ece, 6),
        "ece_by_class": {
            label: round(
                expected_calibration_error(
                    confidences=probs[:, idx],
                    correct=(y_index == idx).astype(int),
                ),
                6,
            )
            for idx, label in enumerate(labels)
        },
        "reliability_by_class": reliability_by_class(frame),
    }


def betting_summary(
    rows: pd.DataFrame,
    *,
    diagnostic_only: bool,
    leakage_checks_passed: bool,
    leakage_reasons: list[str],
    min_signal_bets: int = 400,
) -> dict[str, Any]:
    """Summarize opportunity and bet-level performance."""
    if rows.empty:
        return {
            "number_of_matches": 0,
            "number_of_opportunities": 0,
            "number_of_bets": 0,
            "signal_conclusion": "muestra insuficiente",
            "diagnostic_only": diagnostic_only,
            "leakage_checks_passed": leakage_checks_passed,
            "leakage_reasons": leakage_reasons,
        }
    bets = rows[rows["bet_flag"].astype(bool)].copy()
    total_staked = float(bets["stake"].sum()) if not bets.empty else 0.0
    total_profit = float(bets["profit"].sum()) if not bets.empty else 0.0
    roi = total_profit / total_staked if total_staked > 0 else None
    clv = pd.to_numeric(bets.get("clv_decimal"), errors="coerce") if not bets.empty else pd.Series(dtype=float)
    clv_log_values = pd.to_numeric(bets.get("clv_log"), errors="coerce") if not bets.empty else pd.Series(dtype=float)
    clv_clean = clv.dropna()
    conclusion = _signal_conclusion(
        number_of_bets=int(len(bets)),
        roi=roi,
        diagnostic_only=diagnostic_only,
        min_signal_bets=min_signal_bets,
    )
    return {
        "number_of_matches": int(rows["match_id"].nunique()),
        "number_of_opportunities": int(len(rows)),
        "number_of_bets": int(len(bets)),
        "hit_rate": _mean_or_none(bets["result_win"]) if not bets.empty else None,
        "average_model_prob": _mean_or_none(rows["model_prob"]),
        "average_market_prob": _mean_or_none(rows["market_prob_novig"]),
        "average_edge_prob": _mean_or_none(rows["edge_prob"]),
        "average_ev": _mean_or_none(rows["ev"]),
        "average_ev_bets": _mean_or_none(bets["ev"]) if not bets.empty else None,
        "total_staked": round(total_staked, 6),
        "total_profit": round(total_profit, 6),
        "roi": round(roi, 6) if roi is not None else None,
        "yield": round(total_profit / len(bets), 6) if len(bets) > 0 else None,
        "max_drawdown": round(max_drawdown(bets["profit"].tolist()), 6) if len(bets) > 0 else 0.0,
        "average_clv_decimal": round(float(clv_clean.mean()), 6) if not clv_clean.empty else None,
        "average_clv_log": round(float(clv_log_values.dropna().mean()), 6)
        if not clv_log_values.dropna().empty
        else None,
        "percent_positive_clv": round(float((clv_clean > 0).mean()), 6)
        if not clv_clean.empty
        else None,
        "closing_line_value_t_stat": closing_line_value_t_stat(clv_clean),
        "bootstrap_roi_ci": bootstrap_roi_ci(bets),
        "diagnostic_only": diagnostic_only,
        "leakage_checks_passed": leakage_checks_passed,
        "leakage_reasons": leakage_reasons,
        "min_signal_bets": int(min_signal_bets),
        "signal_conclusion": conclusion,
    }


def segment_summary(rows: pd.DataFrame, segment_columns: list[str]) -> pd.DataFrame:
    """Return value metrics by configured segment columns."""
    records: list[dict[str, Any]] = []
    for column in segment_columns:
        if column not in rows.columns:
            continue
        for segment, group in rows.groupby(column, dropna=False):
            bets = group[group["bet_flag"].astype(bool)]
            staked = float(bets["stake"].sum()) if not bets.empty else 0.0
            profit = float(bets["profit"].sum()) if not bets.empty else 0.0
            records.append(
                {
                    "segment_type": column,
                    "segment": str(segment),
                    "number_of_opportunities": int(len(group)),
                    "number_of_bets": int(len(bets)),
                    "hit_rate": _mean_or_none(bets["result_win"]) if not bets.empty else None,
                    "average_edge_prob": _mean_or_none(group["edge_prob"]),
                    "average_ev": _mean_or_none(group["ev"]),
                    "total_staked": round(staked, 6),
                    "total_profit": round(profit, 6),
                    "roi": round(profit / staked, 6) if staked > 0 else None,
                    "average_clv_decimal": _mean_or_none(bets.get("clv_decimal"))
                    if not bets.empty
                    else None,
                    "sample_warning": "insufficient_sample" if len(bets) < 400 else "",
                }
            )
    return pd.DataFrame(records)


def max_drawdown(profits: list[float]) -> float:
    """Return max drawdown from a sequence of bet profits."""
    equity = 0.0
    peak = 0.0
    worst = 0.0
    for profit in profits:
        equity += float(profit)
        peak = max(peak, equity)
        worst = min(worst, equity - peak)
    return abs(worst)


def equity_curve(rows: pd.DataFrame) -> pd.DataFrame:
    """Return cumulative profit and drawdown for selected bets."""
    if rows.empty or "bet_flag" not in rows.columns:
        return pd.DataFrame(columns=["bet_number", "cumulative_profit", "drawdown"])
    bets = rows[rows["bet_flag"].astype(bool)].copy()
    if bets.empty:
        return pd.DataFrame(columns=["bet_number", "cumulative_profit", "drawdown"])
    bets = bets.sort_values(["match_date", "match_id", "outcome"]).reset_index(drop=True)
    bets["bet_number"] = bets.index + 1
    bets["cumulative_profit"] = bets["profit"].astype(float).cumsum()
    bets["running_peak"] = bets["cumulative_profit"].cummax().clip(lower=0.0)
    bets["drawdown"] = bets["running_peak"] - bets["cumulative_profit"]
    return bets[["bet_number", "cumulative_profit", "drawdown"]]


def expected_calibration_error(
    *,
    confidences: np.ndarray,
    correct: np.ndarray,
    n_bins: int = 10,
) -> float:
    """Compute ECE from confidences and correctness indicators."""
    ece = 0.0
    for bin_idx in range(n_bins):
        low = bin_idx / n_bins
        high = (bin_idx + 1) / n_bins
        if bin_idx == n_bins - 1:
            mask = (confidences >= low) & (confidences <= high)
        else:
            mask = (confidences >= low) & (confidences < high)
        if not mask.any():
            continue
        ece += float(mask.mean()) * abs(float(confidences[mask].mean()) - float(correct[mask].mean()))
    return ece


def reliability_by_class(predictions: pd.DataFrame, n_bins: int = 10) -> dict[str, list[dict[str, Any]]]:
    """Return calibration bucket data by class."""
    labels = [
        ("home_win", "p_home_model"),
        ("draw", "p_draw_model"),
        ("away_win", "p_away_model"),
    ]
    output: dict[str, list[dict[str, Any]]] = {}
    for label, column in labels:
        buckets = []
        for bin_idx in range(n_bins):
            low = bin_idx / n_bins
            high = (bin_idx + 1) / n_bins
            values = pd.to_numeric(predictions[column], errors="coerce")
            if bin_idx == n_bins - 1:
                mask = (values >= low) & (values <= high)
            else:
                mask = (values >= low) & (values < high)
            bucket = predictions[mask]
            if bucket.empty:
                continue
            buckets.append(
                {
                    "bin_low": low,
                    "bin_high": high,
                    "n": int(len(bucket)),
                    "avg_probability": round(float(values[mask].mean()), 6),
                    "actual_rate": round(float((bucket["y_true"] == label).mean()), 6),
                }
            )
        output[label] = buckets
    return output


def closing_line_value_t_stat(values: pd.Series) -> float | None:
    """Return one-sample t-stat for CLV > 0 when enough values exist."""
    clean = pd.to_numeric(values, errors="coerce").dropna()
    if len(clean) < 2:
        return None
    std = float(clean.std(ddof=1))
    if std == 0:
        return None
    return round(float(clean.mean()) / (std / math.sqrt(len(clean))), 6)


def bootstrap_roi_ci(bets: pd.DataFrame, *, n_bootstrap: int = 1000) -> dict[str, float] | None:
    """Return a simple bootstrap 95% CI for ROI."""
    if bets.empty or float(bets["stake"].sum()) <= 0 or len(bets) < 30:
        return None
    rng = np.random.default_rng(42)
    profits = bets["profit"].astype(float).to_numpy()
    stakes = bets["stake"].astype(float).to_numpy()
    rois = []
    for _ in range(n_bootstrap):
        idx = rng.integers(0, len(bets), len(bets))
        staked = float(stakes[idx].sum())
        if staked > 0:
            rois.append(float(profits[idx].sum()) / staked)
    if not rois:
        return None
    return {
        "low": round(float(np.quantile(rois, 0.025)), 6),
        "high": round(float(np.quantile(rois, 0.975)), 6),
    }


def check_predictions_no_market_features(predictions: pd.DataFrame) -> LeakageCheck:
    """Fail if offline predictions contain market/closing odds as features."""
    forbidden_tokens = ("closing", "odds", "market_prob", "bookmaker", "vig")
    allowed_columns = {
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
    }
    suspicious = [
        column
        for column in predictions.columns
        if column not in allowed_columns
        and any(token in column.casefold() for token in forbidden_tokens)
    ]
    return LeakageCheck(
        name="predictions_no_market_features",
        passed=not suspicious,
        reason="ok" if not suspicious else f"Forbidden prediction columns: {suspicious}",
    )


def _signal_conclusion(
    *,
    number_of_bets: int,
    roi: float | None,
    diagnostic_only: bool,
    min_signal_bets: int,
) -> str:
    if diagnostic_only or number_of_bets < min_signal_bets:
        return "muestra insuficiente"
    if roi is None:
        return "muestra insuficiente"
    if roi > 0:
        return "hay señal preliminar"
    return "no hay señal"


def _mean_or_none(values: Any) -> float | None:
    if values is None:
        return None
    series = pd.to_numeric(pd.Series(values), errors="coerce").dropna()
    if series.empty:
        return None
    return round(float(series.mean()), 6)
