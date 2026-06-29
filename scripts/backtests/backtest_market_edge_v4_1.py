"""Offline market-edge backtest for v4.1 1X2 probabilities.

No real bets are placed. This is a research-only simulator.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.backtests.generate_v4_1_predictions_asof import (  # noqa: E402
    DEFAULT_OUTPUT as DEFAULT_PREDICTIONS,
    main as generate_predictions_main,
)
from src.odds.bankroll import flat_stake, kelly_fractional_stake  # noqa: E402
from src.odds.clv import clv_decimal, clv_log  # noqa: E402
from src.odds.ev import edge_probability, expected_value, outcome_won, settle_profit, should_bet  # noqa: E402
from src.odds.metrics import (  # noqa: E402
    betting_summary,
    check_predictions_no_market_features,
    equity_curve,
    probability_metrics_from_predictions,
    segment_summary,
)


DEFAULT_ODDS = PROJECT_ROOT / "data" / "processed" / "odds" / "odds_feature_store_asof.csv"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "data" / "processed" / "backtests" / "market_edge_v4_1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Backtest v4.1 against historical 1X2 odds.")
    parser.add_argument("--predictions", default=str(DEFAULT_PREDICTIONS))
    parser.add_argument("--odds", default=str(DEFAULT_ODDS))
    parser.add_argument("--split", default="test")
    parser.add_argument("--market-source", default="pinnacle_closing")
    parser.add_argument("--novig-method", default="shin", choices=["mult", "multiplicative", "shin", "power"])
    parser.add_argument("--stake-mode", default="flat", choices=["flat", "fractional_kelly"])
    parser.add_argument("--flat-stake", type=float, default=1.0)
    parser.add_argument("--ev-threshold", type=float, default=0.03)
    parser.add_argument("--edge-threshold", type=float, default=0.02)
    parser.add_argument("--min-odds", type=float, default=1.60)
    parser.add_argument("--max-odds", type=float, default=5.00)
    parser.add_argument("--initial-bankroll", type=float, default=100.0)
    parser.add_argument("--kelly-fraction", type=float, default=0.25)
    parser.add_argument("--max-stake-pct", type=float, default=0.01)
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT_DIR))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    predictions_path = _resolve(args.predictions)
    if not predictions_path.exists() and predictions_path == DEFAULT_PREDICTIONS:
        generate_predictions_main()
    if not predictions_path.exists():
        raise FileNotFoundError(f"Predictions file not found: {predictions_path}")
    odds_path = _resolve(args.odds)
    if not odds_path.exists():
        raise FileNotFoundError(f"Odds feature store not found: {odds_path}")

    predictions = pd.read_csv(predictions_path, low_memory=False)
    odds = pd.read_csv(odds_path, low_memory=False)
    selected_predictions = predictions[predictions["split"].astype(str) == args.split].copy()
    selected_odds = filter_market_source(odds, args.market_source)
    rows = build_backtest_rows(
        selected_predictions,
        selected_odds,
        novig_method=args.novig_method,
        ev_threshold=args.ev_threshold,
        edge_threshold=args.edge_threshold,
        min_odds=args.min_odds,
        max_odds=args.max_odds,
        stake_mode=args.stake_mode,
        flat_stake_amount=args.flat_stake,
        initial_bankroll=args.initial_bankroll,
        kelly_fraction=args.kelly_fraction,
        max_stake_pct=args.max_stake_pct,
    )
    if rows.empty:
        rows = pd.DataFrame(columns=_expected_backtest_columns())
    output_dir = _resolve(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    rows_path = output_dir / "market_edge_backtest_rows.csv"
    rows.to_csv(rows_path, index=False, encoding="utf-8")

    diagnostic_only, diagnostic_reasons = diagnostic_flags(selected_odds)
    leakage_checks = [check_predictions_no_market_features(selected_predictions)]
    leakage_passed = all(check.passed for check in leakage_checks)
    leakage_reasons = [check.reason for check in leakage_checks if not check.passed]
    leakage_reasons.extend(diagnostic_reasons)
    probability_metrics = probability_metrics_from_predictions(selected_predictions)
    summary = {
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "model_version": "v4_1_weighted_softmax_elo_form",
        "split": args.split,
        "market_source": args.market_source,
        "novig_method": args.novig_method,
        "thresholds": {
            "ev_threshold": args.ev_threshold,
            "edge_threshold": args.edge_threshold,
            "min_odds": args.min_odds,
            "max_odds": args.max_odds,
        },
        "stake_mode": args.stake_mode,
        "diagnostic_only": diagnostic_only,
        "leakage_checks_passed": leakage_passed,
        "reasons": leakage_reasons,
        "coverage": {
            "prediction_matches": int(selected_predictions["match_id"].nunique()),
            "odds_rows_selected": int(len(selected_odds)),
            "joined_opportunities": int(len(rows)),
            "joined_matches": int(rows["match_id"].nunique()) if not rows.empty else 0,
            "matches_without_selected_odds": int(
                selected_predictions["match_id"].nunique()
                - rows["match_id"].nunique()
            )
            if not rows.empty
            else int(selected_predictions["match_id"].nunique()),
        },
        "model_metrics": probability_metrics,
        "betting_metrics": betting_summary(
            rows,
            diagnostic_only=diagnostic_only,
            leakage_checks_passed=leakage_passed,
            leakage_reasons=leakage_reasons,
        ),
    }
    segments = segment_summary(
        rows,
        [
            "outcome",
            "abs_elo_diff_bucket",
            "model_prob_bucket",
            "odds_bucket",
            "match_type_segment",
            "league",
        ],
    )
    segments.to_csv(output_dir / "segment_metrics.csv", index=False, encoding="utf-8")
    equity_curve(rows).to_csv(output_dir / "equity_curve.csv", index=False, encoding="utf-8")
    (output_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"written: {rows_path} rows={len(rows)}")
    print(f"written: {output_dir / 'summary.json'}")
    print(f"conclusion: {summary['betting_metrics']['signal_conclusion']}")
    if diagnostic_only:
        print("diagnostic_only=true")
    return 0


def build_backtest_rows(
    predictions: pd.DataFrame,
    odds: pd.DataFrame,
    *,
    novig_method: str,
    ev_threshold: float,
    edge_threshold: float,
    min_odds: float,
    max_odds: float,
    stake_mode: str,
    flat_stake_amount: float,
    initial_bankroll: float,
    kelly_fraction: float,
    max_stake_pct: float,
) -> pd.DataFrame:
    """Build settled opportunity rows without using result in bet selection."""
    if predictions.empty or odds.empty:
        return pd.DataFrame()
    pred = predictions.copy()
    market = odds.copy()
    pred["match_id"] = pd.to_numeric(pred["match_id"], errors="coerce")
    market["match_id"] = pd.to_numeric(market["match_id"], errors="coerce")
    market = market[market["match_id"].notna()].copy()
    joined = pred.merge(market, on="match_id", how="inner", suffixes=("_pred", "_odds"))
    if joined.empty:
        return pd.DataFrame()
    closing_lookup = _closing_lookup(market)
    records: list[dict[str, Any]] = []
    for row in joined.to_dict("records"):
        for outcome in ("home", "draw", "away"):
            model_prob = float(row[f"p_{outcome}_model"])
            market_prob = float(row[f"p_{outcome}_novig_{_novig_suffix(novig_method)}"])
            odds_taken = float(row[f"odds_{outcome}"])
            edge = edge_probability(model_prob, market_prob)
            ev_value = expected_value(model_prob, odds_taken)
            bet_flag = should_bet(
                ev=ev_value,
                edge_prob=edge,
                odds=odds_taken,
                ev_threshold=ev_threshold,
                edge_threshold=edge_threshold,
                min_odds=min_odds,
                max_odds=max_odds,
            )
            result = str(row.get("y_true") or row.get("result_1x2") or "")
            result_win = outcome_won(outcome, result) if result else False
            closing_odds = closing_lookup.get(
                (row.get("match_id"), row.get("bookmaker"), outcome)
            )
            if bool(row.get("is_closing")):
                clv_dec = None
                clv_l = None
                closing_odds_value = odds_taken
            else:
                closing_odds_value = closing_odds
                clv_dec, clv_l = _safe_clv(odds_taken, closing_odds)
            records.append(
                {
                    "match_id": int(row["match_id"]),
                    "match_date": row.get("match_date_pred") or row.get("match_date"),
                    "league": row.get("league"),
                    "home_team": row.get("home_team_pred") or row.get("home_team"),
                    "away_team": row.get("away_team_pred") or row.get("away_team"),
                    "outcome": outcome,
                    "model_prob": model_prob,
                    "market_prob_novig": market_prob,
                    "odds_taken": odds_taken,
                    "closing_odds": closing_odds_value,
                    "edge_prob": edge,
                    "ev": ev_value,
                    "bet_flag": bet_flag,
                    "stake": 0.0,
                    "profit": 0.0,
                    "result_win": result_win,
                    "clv_decimal": clv_dec,
                    "clv_log": clv_l,
                    "split": row.get("split"),
                    "bookmaker": row.get("bookmaker"),
                    "odds_type": row.get("odds_type"),
                    "is_closing": row.get("is_closing"),
                    "y_true": result,
                    "elo_diff": row.get("elo_diff"),
                    "match_importance": row.get("match_importance"),
                    "neutral": row.get("neutral"),
                }
            )
    output = pd.DataFrame(records)
    output = add_segments(output)
    return settle_stakes(
        output,
        stake_mode=stake_mode,
        flat_stake_amount=flat_stake_amount,
        initial_bankroll=initial_bankroll,
        kelly_fraction=kelly_fraction,
        max_stake_pct=max_stake_pct,
    )


def settle_stakes(
    rows: pd.DataFrame,
    *,
    stake_mode: str,
    flat_stake_amount: float,
    initial_bankroll: float,
    kelly_fraction: float,
    max_stake_pct: float,
) -> pd.DataFrame:
    """Assign stakes and profits sequentially for selected simulated bets."""
    if rows.empty:
        return rows
    frame = rows.sort_values(["match_date", "match_id", "outcome"]).reset_index(drop=True)
    bankroll = float(initial_bankroll)
    stakes = []
    profits = []
    for row in frame.to_dict("records"):
        if not bool(row["bet_flag"]):
            stakes.append(0.0)
            profits.append(0.0)
            continue
        if stake_mode == "fractional_kelly":
            stake = kelly_fractional_stake(
                model_prob=float(row["model_prob"]),
                decimal_odds=float(row["odds_taken"]),
                bankroll=bankroll,
                kelly_fraction=kelly_fraction,
                max_stake_pct=max_stake_pct,
            )
        else:
            stake = flat_stake(flat_stake_amount)
        profit = settle_profit(stake, float(row["odds_taken"]), bool(row["result_win"]))
        bankroll += profit
        stakes.append(stake)
        profits.append(profit)
    frame["stake"] = stakes
    frame["profit"] = profits
    return frame


def filter_market_source(odds: pd.DataFrame, market_source: str) -> pd.DataFrame:
    """Filter odds by requested market source."""
    frame = odds.copy()
    source = market_source.strip().casefold()
    if source == "all":
        return frame
    bookmaker = frame["bookmaker"].astype(str).str.casefold()
    odds_type = frame["odds_type"].astype(str).str.casefold()
    is_closing = frame["is_closing"].astype(str).str.casefold().isin({"true", "1"})
    if source == "pinnacle_closing":
        return frame[(bookmaker == "pinnacle") & is_closing].copy()
    if source in {"pinnacle_pre_close", "pinnacle_opening"}:
        return frame[(bookmaker == "pinnacle") & (odds_type == "pre_close")].copy()
    if source in {"avg", "average", "market_average"}:
        return frame[bookmaker == "market_average"].copy()
    if source in {"max", "maximum", "market_max"}:
        return frame[bookmaker == "market_max"].copy()
    return frame[bookmaker == source].copy()


def add_segments(rows: pd.DataFrame) -> pd.DataFrame:
    """Add required segment labels."""
    frame = rows.copy()
    frame["abs_elo_diff"] = pd.to_numeric(frame.get("elo_diff"), errors="coerce").abs()
    frame["abs_elo_diff_bucket"] = pd.cut(
        frame["abs_elo_diff"],
        bins=[-0.001, 50, 100, 200, float("inf")],
        labels=["0-50", "50-100", "100-200", "200+"],
    ).astype(str)
    frame["model_prob_bucket"] = pd.cut(
        pd.to_numeric(frame["model_prob"], errors="coerce"),
        bins=[-0.001, 0.20, 0.30, 0.40, 0.50, 0.60, float("inf")],
        labels=["0.00-0.20", "0.20-0.30", "0.30-0.40", "0.40-0.50", "0.50-0.60", "0.60+"],
    ).astype(str)
    frame["odds_bucket"] = pd.cut(
        pd.to_numeric(frame["odds_taken"], errors="coerce"),
        bins=[1.199, 1.50, 2.00, 3.00, 5.00, float("inf")],
        labels=["1.20-1.50", "1.50-2.00", "2.00-3.00", "3.00-5.00", "5.00+"],
    ).astype(str)
    frame["match_type_segment"] = [
        _match_type(row) for row in frame.to_dict("records")
    ]
    return frame


def diagnostic_flags(selected_odds: pd.DataFrame) -> tuple[bool, list[str]]:
    """Return diagnostic-only status and reasons."""
    if selected_odds.empty:
        return True, ["no_selected_odds"]
    is_closing = selected_odds["is_closing"].astype(str).str.casefold().isin({"true", "1"})
    if bool(is_closing.any()):
        return True, ["closing_odds_used_as_odds_taken_diagnostic_only"]
    return False, []


def _closing_lookup(odds: pd.DataFrame) -> dict[tuple[Any, Any, str], float]:
    is_closing = odds["is_closing"].astype(str).str.casefold().isin({"true", "1"})
    closing = odds[is_closing].copy()
    lookup: dict[tuple[Any, Any, str], float] = {}
    for row in closing.to_dict("records"):
        for outcome in ("home", "draw", "away"):
            lookup[(row.get("match_id"), row.get("bookmaker"), outcome)] = float(
                row.get(f"odds_{outcome}")
            )
    return lookup


def _safe_clv(odds_taken: float, closing_odds: Any) -> tuple[float | None, float | None]:
    try:
        if closing_odds is None or pd.isna(closing_odds):
            return None, None
        return clv_decimal(odds_taken, float(closing_odds)), clv_log(
            odds_taken,
            float(closing_odds),
        )
    except (TypeError, ValueError):
        return None, None


def _novig_suffix(method: str) -> str:
    normalized = method.strip().casefold()
    if normalized in {"mult", "multiplicative"}:
        return "mult"
    if normalized == "shin":
        return "shin"
    if normalized == "power":
        return "power"
    raise ValueError(f"Unsupported no-vig method: {method}")


def _match_type(row: dict[str, Any]) -> str:
    if str(row.get("neutral")).casefold() == "true":
        return "neutral"
    importance = str(row.get("match_importance") or "").casefold()
    if importance in {"friendly", "qualifier", "major_tournament"}:
        return importance
    if row.get("league"):
        return "league/domestic"
    return importance or "unknown"


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


def _expected_backtest_columns() -> list[str]:
    return [
        "match_id",
        "match_date",
        "league",
        "home_team",
        "away_team",
        "outcome",
        "model_prob",
        "market_prob_novig",
        "odds_taken",
        "closing_odds",
        "edge_prob",
        "ev",
        "bet_flag",
        "stake",
        "profit",
        "result_win",
        "clv_decimal",
        "clv_log",
        "split",
        "bookmaker",
        "odds_type",
        "is_closing",
        "y_true",
        "elo_diff",
        "match_importance",
        "neutral",
        "abs_elo_diff",
        "abs_elo_diff_bucket",
        "model_prob_bucket",
        "odds_bucket",
        "match_type_segment",
    ]


if __name__ == "__main__":
    raise SystemExit(main())
