"""World Cup / international market-edge backtest for v4.1.

Research-only. No real bets are placed or automated.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.odds.bankroll import flat_stake, kelly_fractional_stake  # noqa: E402
from src.odds.clv import clv_decimal, clv_log  # noqa: E402
from src.odds.ev import edge_probability, expected_value, outcome_won, should_bet  # noqa: E402
from src.odds.international.competition_mapping import filter_by_competition_scope  # noqa: E402
from src.odds.metrics import (  # noqa: E402
    check_predictions_no_market_features,
    equity_curve,
    probability_metrics_from_predictions,
    segment_summary,
)
from src.odds.no_vig import no_vig_probabilities  # noqa: E402


DEFAULT_PREDICTIONS = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "predictions"
    / "v4_1_predictions_international_asof.csv"
)
FALLBACK_PREDICTIONS = (
    PROJECT_ROOT / "data" / "processed" / "predictions" / "v4_1_predictions_asof.csv"
)
DEFAULT_ODDS = PROJECT_ROOT / "data" / "processed" / "odds" / "worldcup_odds_feature_store_asof.csv"
DEFAULT_OUTPUT_DIR = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_market_edge_v4_1"
)
VALID_RESULTS = {"home_win", "draw", "away_win"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Backtest v4.1 against World Cup / international 1X2 odds."
    )
    parser.add_argument("--predictions", default=str(DEFAULT_PREDICTIONS))
    parser.add_argument("--odds", default=str(DEFAULT_ODDS))
    parser.add_argument(
        "--competition-scope",
        default="international",
        choices=["worldcup", "international", "all"],
    )
    parser.add_argument("--split", default="test")
    parser.add_argument("--market-source", default="pinnacle")
    parser.add_argument(
        "--novig-method",
        default="shin",
        choices=["mult", "multiplicative", "shin", "power"],
    )
    parser.add_argument("--stake-mode", default="flat", choices=["flat", "fractional_kelly"])
    parser.add_argument("--flat-stake", type=float, default=1.0)
    parser.add_argument("--ev-threshold", type=float, default=0.03)
    parser.add_argument("--edge-threshold", type=float, default=0.02)
    parser.add_argument("--min-odds", type=float, default=1.40)
    parser.add_argument("--max-odds", type=float, default=8.00)
    parser.add_argument(
        "--price-mode",
        default="best",
        choices=["bookmaker", "best", "median", "average"],
    )
    parser.add_argument("--min-bookmakers", type=int, default=3)
    parser.add_argument("--min-feature-quality", type=float, default=0.70)
    parser.add_argument("--initial-bankroll", type=float, default=100.0)
    parser.add_argument("--kelly-fraction", type=float, default=0.25)
    parser.add_argument("--max-stake-pct", type=float, default=0.01)
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT_DIR))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    predictions_path = _detect_predictions_path(_resolve(args.predictions))
    odds_path = _resolve(args.odds)
    if not predictions_path.exists():
        raise FileNotFoundError(f"Predictions file not found: {predictions_path}")
    if not odds_path.exists():
        raise FileNotFoundError(f"World Cup odds feature store not found: {odds_path}")

    predictions = pd.read_csv(predictions_path, low_memory=False)
    odds = pd.read_csv(odds_path, low_memory=False)
    predictions = _filter_predictions_split(predictions, args.split)
    scoped_odds, scope_warnings = filter_by_competition_scope(
        odds,
        scope=args.competition_scope,
    )
    selected_odds = filter_market_source(scoped_odds, args.market_source)
    rows = build_worldcup_backtest_rows(
        predictions,
        selected_odds,
        novig_method=args.novig_method,
        ev_threshold=args.ev_threshold,
        edge_threshold=args.edge_threshold,
        min_odds=args.min_odds,
        max_odds=args.max_odds,
        price_mode=args.price_mode,
        min_bookmakers=args.min_bookmakers,
        min_feature_quality=args.min_feature_quality,
        stake_mode=args.stake_mode,
        flat_stake_amount=args.flat_stake,
        initial_bankroll=args.initial_bankroll,
        kelly_fraction=args.kelly_fraction,
        max_stake_pct=args.max_stake_pct,
    )
    summary = summarize_worldcup_backtest(
        rows,
        predictions=predictions,
        odds=selected_odds,
        competition_scope=args.competition_scope,
        market_source=args.market_source,
        novig_method=args.novig_method,
        scope_warnings=scope_warnings,
    )
    output_dir = _resolve(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    rows_path = output_dir / "worldcup_market_edge_backtest_rows.csv"
    rows.to_csv(rows_path, index=False, encoding="utf-8")
    segments = segment_summary(
        rows,
        ["outcome", "competition", "competition_type", "bookmaker", "source"],
    )
    segments.to_csv(output_dir / "segment_metrics.csv", index=False, encoding="utf-8")
    equity_curve(rows).to_csv(output_dir / "equity_curve.csv", index=False, encoding="utf-8")
    (output_dir / "summary.json").write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8",
    )
    print(f"written: {rows_path} rows={len(rows)}")
    print(f"written: {output_dir / 'summary.json'}")
    print(f"conclusion: {summary['conclusion']}")
    if summary["diagnostic_only"]:
        print("diagnostic_only=true")
    return 0


def build_worldcup_backtest_rows(
    predictions: pd.DataFrame,
    odds: pd.DataFrame,
    *,
    novig_method: str,
    ev_threshold: float,
    edge_threshold: float,
    min_odds: float,
    max_odds: float,
    price_mode: str = "bookmaker",
    min_bookmakers: int = 1,
    min_feature_quality: float = 0.0,
    stake_mode: str = "flat",
    flat_stake_amount: float = 1.0,
    initial_bankroll: float = 100.0,
    kelly_fraction: float = 0.25,
    max_stake_pct: float = 0.01,
) -> pd.DataFrame:
    """Build opportunity rows; settle only rows with known results."""

    if predictions.empty or odds.empty:
        return pd.DataFrame(columns=_expected_columns())
    pred = predictions.copy()
    market = prepare_worldcup_market_rows(
        odds,
        price_mode=price_mode,
        novig_method=novig_method,
    )
    if market.empty:
        return pd.DataFrame(columns=_expected_columns())
    pred, market, join_column, join_key_type = _prepare_fixture_join(pred, market)
    if not join_column:
        return pd.DataFrame(columns=_expected_columns())
    joined = pred.merge(market, on=join_column, how="inner", suffixes=("_pred", "_odds"))
    if joined.empty:
        return pd.DataFrame(columns=_expected_columns())
    records: list[dict[str, Any]] = []
    suffix = _novig_suffix(novig_method)
    for row in joined.to_dict("records"):
        result = _result_for_row(row)
        has_result = result in VALID_RESULTS
        for outcome in ("home", "draw", "away"):
            model_prob = _float_or_none(row.get(f"p_{outcome}_model"))
            market_prob = _float_or_none(row.get(f"p_{outcome}_novig_{suffix}"))
            odds_taken = _float_or_none(row.get(f"odds_{outcome}"))
            if model_prob is None or market_prob is None or odds_taken is None:
                continue
            edge = edge_probability(model_prob, market_prob)
            ev_value = expected_value(model_prob, odds_taken)
            base_candidate = should_bet(
                ev=ev_value,
                edge_prob=edge,
                odds=odds_taken,
                ev_threshold=ev_threshold,
                edge_threshold=edge_threshold,
                min_odds=min_odds,
                max_odds=max_odds,
            )
            num_bookmakers = int(_float_or_none(row.get("num_bookmakers")) or 0)
            feature_quality = _float_or_none(
                _first_value(row, ("feature_quality_score", "feature_quality_score_pred"))
            )
            if feature_quality is None:
                feature_quality = 1.0
            bookmakers_ok = num_bookmakers >= int(min_bookmakers)
            quality_ok = feature_quality >= float(min_feature_quality)
            candidate_flag = bool(base_candidate and bookmakers_ok and quality_ok)
            closing_odds = _float_or_none(row.get(f"odds_{outcome}_close"))
            clv_dec, clv_l, clv_status = _safe_worldcup_clv(
                odds_taken,
                closing_odds,
                is_closing=_bool_value(row.get("is_closing")),
            )
            match_id = _first_value(row, ("match_id_pred", "match_id_odds", "match_id"))
            internal_match_id = _first_value(
                row,
                ("internal_match_id_pred", "internal_match_id_odds", "internal_match_id"),
            )
            research_fixture_id = _first_value(
                row,
                ("research_fixture_id_pred", "research_fixture_id_odds", "research_fixture_id"),
            )
            source_fixture_id = _first_value(
                row,
                ("source_fixture_id_pred", "source_fixture_id_odds", "source_fixture_id"),
            )
            diagnostic_only = _diagnostic_only_for_row(row, has_result=has_result)
            diagnostic_reason = _diagnostic_reason_for_row(row, has_result=has_result)
            records.append(
                {
                    "match_id": _fixture_id_value(match_id),
                    "internal_match_id": _fixture_id_value(internal_match_id),
                    "research_fixture_id": research_fixture_id,
                    "source_fixture_id": source_fixture_id,
                    "join_key_type": join_key_type,
                    "match_date": row.get("match_date_pred")
                    or row.get("match_date_odds")
                    or row.get("match_date"),
                    "kickoff_utc": _first_value(
                        row,
                        ("kickoff_utc_pred", "kickoff_utc_odds", "kickoff_utc"),
                    ),
                    "competition": row.get("competition"),
                    "competition_type": row.get("competition_type"),
                    "home_team": row.get("home_team_pred")
                    or row.get("home_team_raw")
                    or row.get("home_team"),
                    "away_team": row.get("away_team_pred")
                    or row.get("away_team_raw")
                    or row.get("away_team"),
                    "outcome": outcome,
                    "model_prob": model_prob,
                    "market_prob_novig": market_prob,
                    "odds_taken": odds_taken,
                    "closing_odds": closing_odds,
                    "edge_prob": edge,
                    "ev": ev_value,
                    "candidate_flag": candidate_flag,
                    "bet_flag": bool(candidate_flag and has_result),
                    "stake": 0.0,
                    "profit": pd.NA,
                    "result_win": outcome_won(outcome, result) if has_result else pd.NA,
                    "has_result": has_result,
                    "clv_decimal": clv_dec,
                    "clv_log": clv_l,
                    "clv_status": clv_status,
                    "split": row.get("split"),
                    "bookmaker": row.get("bookmaker"),
                    "price_mode": row.get("price_mode") or price_mode,
                    "num_bookmakers": num_bookmakers,
                    "best_odds_home": row.get("best_odds_home"),
                    "best_odds_draw": row.get("best_odds_draw"),
                    "best_odds_away": row.get("best_odds_away"),
                    "best_bookmaker_home": row.get("best_bookmaker_home"),
                    "best_bookmaker_draw": row.get("best_bookmaker_draw"),
                    "best_bookmaker_away": row.get("best_bookmaker_away"),
                    "market_avg_odds_home": row.get("market_avg_odds_home"),
                    "market_avg_odds_draw": row.get("market_avg_odds_draw"),
                    "market_avg_odds_away": row.get("market_avg_odds_away"),
                    "market_median_odds_home": row.get("market_median_odds_home"),
                    "market_median_odds_draw": row.get("market_median_odds_draw"),
                    "market_median_odds_away": row.get("market_median_odds_away"),
                    "market": row.get("market"),
                    "odds_type": row.get("odds_type"),
                    "is_closing": row.get("is_closing"),
                    "collected_at": row.get("collected_at"),
                    "source_url": row.get("source_url"),
                    "source": row.get("source"),
                    "source_quality_score": row.get("source_quality_score"),
                    "feature_quality_score": feature_quality,
                    "missing_feature_flags": _first_value(
                        row,
                        ("missing_feature_flags", "missing_feature_flags_pred"),
                    ),
                    "candidate_filter_reason": _candidate_filter_reason(
                        base_candidate=base_candidate,
                        candidate_flag=candidate_flag,
                        bookmakers_ok=bookmakers_ok,
                        quality_ok=quality_ok,
                        has_result=has_result,
                    ),
                    "diagnostic_only": diagnostic_only,
                    "y_true": result if has_result else pd.NA,
                    "diagnostic_only_reason": diagnostic_reason,
                    "neutral": row.get("neutral"),
                }
            )
    output = pd.DataFrame(records)
    if output.empty:
        return pd.DataFrame(columns=_expected_columns())
    return _settle_worldcup_stakes(
        output,
        stake_mode=stake_mode,
        flat_stake_amount=flat_stake_amount,
        initial_bankroll=initial_bankroll,
        kelly_fraction=kelly_fraction,
        max_stake_pct=max_stake_pct,
    )[_expected_columns()]


def prepare_worldcup_market_rows(
    odds: pd.DataFrame,
    *,
    price_mode: str,
    novig_method: str,
) -> pd.DataFrame:
    """Return bookmaker or consensus 1X2 market rows ready for EV joins."""

    if odds.empty:
        return pd.DataFrame()
    mode = str(price_mode or "bookmaker").strip().casefold()
    if mode not in {"bookmaker", "best", "median", "average"}:
        raise ValueError(f"Unsupported price mode: {price_mode}")
    frame = odds.copy()
    if "market" not in frame.columns:
        frame["market"] = "1x2"
    mask = (
        frame["market"].astype(str).str.casefold().eq("1x2")
        & frame[["odds_home", "odds_draw", "odds_away"]].notna().all(axis=1)
    )
    frame = frame[mask].copy()
    if frame.empty:
        return frame
    for column in ("odds_home", "odds_draw", "odds_away"):
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame = frame[(frame[["odds_home", "odds_draw", "odds_away"]] > 1.0).all(axis=1)].copy()
    if frame.empty:
        return frame
    frame["__market_fixture_key"] = frame.apply(_market_fixture_key, axis=1)
    group_cols = ["__market_fixture_key"]
    stats = _market_consensus_stats(frame, group_cols)
    frame = frame.merge(stats, on=group_cols, how="left")
    frame["price_mode"] = "bookmaker"
    frame["num_bookmakers"] = frame["num_bookmakers"].fillna(1).astype(int)
    frame = _add_novig_columns(frame, novig_method=novig_method)
    if mode == "bookmaker":
        return frame.drop(columns=["__market_fixture_key"], errors="ignore")

    rows: list[dict[str, Any]] = []
    for _, group in frame.groupby(group_cols, dropna=False, sort=True):
        first = group.iloc[0].to_dict()
        record = dict(first)
        if mode == "best":
            for outcome in ("home", "draw", "away"):
                price_column = f"odds_{outcome}"
                best_idx = pd.to_numeric(group[price_column], errors="coerce").idxmax()
                record[price_column] = float(group.loc[best_idx, price_column])
            record["bookmaker"] = "market_best"
        elif mode == "median":
            record["odds_home"] = float(pd.to_numeric(group["odds_home"], errors="coerce").median())
            record["odds_draw"] = float(pd.to_numeric(group["odds_draw"], errors="coerce").median())
            record["odds_away"] = float(pd.to_numeric(group["odds_away"], errors="coerce").median())
            record["bookmaker"] = "market_median"
        else:
            record["odds_home"] = float(pd.to_numeric(group["odds_home"], errors="coerce").mean())
            record["odds_draw"] = float(pd.to_numeric(group["odds_draw"], errors="coerce").mean())
            record["odds_away"] = float(pd.to_numeric(group["odds_away"], errors="coerce").mean())
            record["bookmaker"] = "market_average"
        record["price_mode"] = mode
        record["num_bookmakers"] = int(group["bookmaker"].dropna().astype(str).nunique())
        if "collected_at" in group.columns:
            latest = group["collected_at"].dropna().astype(str)
            if not latest.empty:
                record["collected_at"] = latest.max()
        rows.append(record)
    return _add_novig_columns(pd.DataFrame(rows), novig_method=novig_method).drop(
        columns=["__market_fixture_key"],
        errors="ignore",
    )


def _market_group_columns(frame: pd.DataFrame) -> list[str]:
    preferred = [
        "research_fixture_id",
        "source",
        "source_fixture_id",
        "internal_match_id",
        "match_id",
        "kickoff_utc",
        "match_date",
        "home_team_raw",
        "away_team_raw",
        "home_team_norm",
        "away_team_norm",
    ]
    columns = [column for column in preferred if column in frame.columns]
    if columns:
        return columns
    frame["_fixture_group_key"] = range(len(frame))
    return ["_fixture_group_key"]


def _market_fixture_key(row: pd.Series) -> str:
    for column in ("research_fixture_id", "source_fixture_id", "internal_match_id", "match_id"):
        value = _normalize_join_key(row.get(column))
        if value:
            source = _normalize_join_key(row.get("source"))
            return f"{column}:{source}:{value}"
    source = _normalize_join_key(row.get("source"))
    home = _normalize_join_key(row.get("home_team_norm")) or _normalize_join_key(row.get("home_team_raw"))
    away = _normalize_join_key(row.get("away_team_norm")) or _normalize_join_key(row.get("away_team_raw"))
    kickoff = _normalize_join_key(row.get("kickoff_utc"))
    match_date = _normalize_join_key(row.get("match_date"))
    return "|".join([source, home, away, kickoff, match_date])


def _market_consensus_stats(frame: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for keys, group in frame.groupby(group_cols, dropna=False, sort=True):
        key_values = keys if isinstance(keys, tuple) else (keys,)
        record = dict(zip(group_cols, key_values, strict=False))
        for outcome in ("home", "draw", "away"):
            price_column = f"odds_{outcome}"
            prices = pd.to_numeric(group[price_column], errors="coerce")
            record[f"market_avg_odds_{outcome}"] = float(prices.mean())
            record[f"market_median_odds_{outcome}"] = float(prices.median())
            best_idx = prices.idxmax()
            record[f"best_odds_{outcome}"] = float(prices.loc[best_idx])
            record[f"best_bookmaker_{outcome}"] = group.loc[best_idx, "bookmaker"] if "bookmaker" in group.columns else ""
        record["num_bookmakers"] = (
            int(group["bookmaker"].dropna().astype(str).nunique()) if "bookmaker" in group.columns else len(group)
        )
        rows.append(record)
    return pd.DataFrame(rows)


def _add_novig_columns(frame: pd.DataFrame, *, novig_method: str) -> pd.DataFrame:
    if frame.empty:
        return frame
    output = frame.copy()
    suffix = _novig_suffix(novig_method)
    raw_home = []
    raw_draw = []
    raw_away = []
    overrounds = []
    novig_home = []
    novig_draw = []
    novig_away = []
    warnings = []
    for row in output.to_dict("records"):
        odds_tuple = (
            _float_or_none(row.get("odds_home")),
            _float_or_none(row.get("odds_draw")),
            _float_or_none(row.get("odds_away")),
        )
        if any(value is None or value <= 1.0 for value in odds_tuple):
            raw_home.append(pd.NA)
            raw_draw.append(pd.NA)
            raw_away.append(pd.NA)
            overrounds.append(pd.NA)
            novig_home.append(pd.NA)
            novig_draw.append(pd.NA)
            novig_away.append(pd.NA)
            warnings.append("invalid_decimal_odds")
            continue
        odds_values = [float(value) for value in odds_tuple if value is not None]
        raw = [1.0 / value for value in odds_values]
        try:
            result = no_vig_probabilities(odds_values, novig_method)
            probs = result.probabilities
            warning = result.warning or ("fallback_used" if result.fallback_used else "")
        except (TypeError, ValueError, ZeroDivisionError) as error:
            probs = tuple(value / sum(raw) for value in raw)
            warning = f"novig_fallback_multiplicative: {error}"
        raw_home.append(raw[0])
        raw_draw.append(raw[1])
        raw_away.append(raw[2])
        overrounds.append(sum(raw))
        novig_home.append(probs[0])
        novig_draw.append(probs[1])
        novig_away.append(probs[2])
        warnings.append(warning)
    output["p_home_raw"] = raw_home
    output["p_draw_raw"] = raw_draw
    output["p_away_raw"] = raw_away
    output["overround"] = overrounds
    output[f"p_home_novig_{suffix}"] = novig_home
    output[f"p_draw_novig_{suffix}"] = novig_draw
    output[f"p_away_novig_{suffix}"] = novig_away
    output["novig_warning"] = warnings
    return output


def _prepare_fixture_join(
    predictions: pd.DataFrame,
    market: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, str | None, str | None]:
    pred = predictions.copy()
    odds = market.copy()
    join_candidates = [
        ("research_fixture_id", "__join_research_fixture_id", ("research_fixture_id",)),
        ("source_fixture_id", "__join_source_fixture_id", ("source_fixture_id",)),
        ("match_id", "__join_match_id", ("match_id", "internal_match_id")),
    ]
    for _, join_col, source_cols in join_candidates:
        pred[join_col] = _join_key_series(pred, source_cols)
        odds[join_col] = _join_key_series(odds, source_cols)
    for key_type, join_col, _ in join_candidates:
        left = set(pred[join_col][pred[join_col] != ""])
        right = set(odds[join_col][odds[join_col] != ""])
        if left.intersection(right):
            pred = pred[pred[join_col] != ""].copy()
            odds = odds[odds[join_col] != ""].copy()
            return pred, odds, join_col, key_type
    return pred, odds, None, None


def _join_key_series(frame: pd.DataFrame, columns: tuple[str, ...]) -> pd.Series:
    keys = pd.Series([""] * len(frame), index=frame.index, dtype=object)
    for column in columns:
        if column not in frame.columns:
            continue
        values = frame[column].map(_normalize_join_key)
        keys = keys.where(keys != "", values)
    return keys


def _normalize_join_key(value: Any) -> str:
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


def _first_value(row: dict[str, Any], keys: tuple[str, ...]) -> Any:
    for key in keys:
        value = row.get(key)
        try:
            if pd.isna(value):
                continue
        except TypeError:
            pass
        if value is not None and str(value).strip() not in {"", "nan", "None", "<NA>"}:
            return value
    return pd.NA


def _fixture_id_value(value: Any) -> Any:
    normalized = _normalize_join_key(value)
    if not normalized:
        return pd.NA
    numeric = pd.to_numeric(pd.Series([normalized]), errors="coerce").iloc[0]
    if not pd.isna(numeric) and float(numeric).is_integer():
        return int(numeric)
    return normalized


def _diagnostic_only_for_row(row: dict[str, Any], *, has_result: bool) -> bool:
    if not has_result:
        return True
    value = _first_value(row, ("diagnostic_only_pred", "diagnostic_only_odds", "diagnostic_only"))
    if value is pd.NA:
        return False
    return _bool_value(value)


def _diagnostic_reason_for_row(row: dict[str, Any], *, has_result: bool) -> str:
    reasons = []
    for key in ("diagnostic_only_reason_pred", "diagnostic_only_reason_odds", "diagnostic_only_reason"):
        value = row.get(key)
        if value is not None and not pd.isna(value) and str(value).strip():
            reasons.extend(part.strip() for part in str(value).split(";") if part.strip())
    if not has_result:
        reasons.append("future_fixture_no_result")
    return ";".join(dict.fromkeys(reasons))


def _candidate_filter_reason(
    *,
    base_candidate: bool,
    candidate_flag: bool,
    bookmakers_ok: bool,
    quality_ok: bool,
    has_result: bool,
) -> str:
    reasons = []
    if candidate_flag:
        reasons.append("candidate")
    elif not base_candidate:
        reasons.append("below_ev_edge_or_odds_filter")
    if not bookmakers_ok:
        reasons.append("below_min_bookmakers")
    if not quality_ok:
        reasons.append("below_min_feature_quality")
    if not has_result:
        reasons.append("future_fixture_no_result")
    return ";".join(reasons)


def summarize_worldcup_backtest(
    rows: pd.DataFrame,
    *,
    predictions: pd.DataFrame,
    odds: pd.DataFrame,
    competition_scope: str,
    market_source: str,
    novig_method: str,
    scope_warnings: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Summarize WC/international market-edge rows with safety conclusions."""

    leakage_check = check_predictions_no_market_features(predictions)
    leakage_passed = leakage_check.passed
    reasons: list[str] = []
    if not leakage_passed:
        reasons.append(leakage_check.reason)
    if odds.empty:
        reasons.append("no_odds_data")
    if rows.empty:
        reasons.append("no_joined_opportunities")
    if not rows.empty and not bool(rows["has_result"].fillna(False).any()):
        reasons.append("no_results_yet")
    if not rows.empty and _bool_series(rows.get("is_closing")).any():
        reasons.append("closing_odds_used_as_odds_taken")
    if not rows.empty and len(rows) < 400:
        reasons.append("sample_insufficient_lt_400_opportunities")
    candidate_count = int(rows["candidate_flag"].fillna(False).sum()) if not rows.empty else 0
    bet_count = int(rows["bet_flag"].fillna(False).sum()) if not rows.empty else 0
    if bet_count and bet_count < 100:
        reasons.append("high_variance_lt_100_bets")
    if not rows.empty and (rows["clv_status"] == "invalid_same_as_taken").any():
        reasons.append("clv_invalid_closing_equals_odds_taken")
    bookmakers = sorted(odds["bookmaker"].dropna().astype(str).str.casefold().unique()) if not odds.empty else []
    if len(bookmakers) == 1:
        reasons.append("single_bookmaker_benchmark_weakness")
    if bookmakers and not any(book in {"pinnacle", "betfair", "matchbook", "smarkets"} for book in bookmakers):
        reasons.append("no_pinnacle_or_exchange_market_benchmark")
    for warning in scope_warnings or []:
        reasons.append(str(warning.get("warning") or warning))

    bets = rows[rows.get("bet_flag", False).fillna(False).astype(bool)].copy() if not rows.empty else pd.DataFrame()
    total_staked = float(pd.to_numeric(bets.get("stake"), errors="coerce").sum()) if not bets.empty else 0.0
    total_profit = float(pd.to_numeric(bets.get("profit"), errors="coerce").sum()) if not bets.empty else 0.0
    roi = total_profit / total_staked if total_staked > 0 else None
    results_available = bool(rows["has_result"].fillna(False).any()) if not rows.empty else False
    diagnostic_only = bool(
        not leakage_passed
        or odds.empty
        or rows.empty
        or not results_available
        or len(rows) < 400
        or bet_count < 100
        or _bool_series(rows.get("is_closing")).any()
    )
    model_metrics = _safe_model_metrics(predictions)
    summary = {
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "model_version": "v4_1_weighted_softmax_elo_form",
        "competition_scope": competition_scope,
        "market_source": market_source,
        "novig_method": novig_method,
        "diagnostic_only": diagnostic_only,
        "diagnostic_only_reasons": sorted(set(reasons)),
        "leakage_checks_passed": leakage_passed,
        "coverage": {
            "prediction_matches": _fixture_nunique(predictions),
            "odds_rows_selected": int(len(odds)),
            "joined_opportunities": int(len(rows)),
            "joined_matches": _fixture_nunique(rows),
            "ev_candidate_count": candidate_count,
            "number_of_bets": bet_count,
            "bookmakers": bookmakers,
            "markets": sorted(odds["market"].dropna().astype(str).unique()) if not odds.empty and "market" in odds.columns else [],
            "sources": sorted(odds["source"].dropna().astype(str).unique()) if not odds.empty and "source" in odds.columns else [],
            "price_modes": sorted(rows["price_mode"].dropna().astype(str).unique()) if not rows.empty and "price_mode" in rows.columns else [],
        },
        "source_coverage_by_competition": _count_dict(odds, "competition"),
        "coverage_by_bookmaker": _count_dict(odds, "bookmaker"),
        "coverage_by_market": _count_dict(odds, "market"),
        "results_available": results_available,
        "future_pre_match_only": bool(not results_available and not rows.empty),
        "model_metrics": model_metrics,
        "betting_metrics": {
            "number_of_opportunities": int(len(rows)),
            "ev_candidate_count": candidate_count,
            "number_of_bets": bet_count,
            "total_staked": round(total_staked, 6),
            "total_profit": round(total_profit, 6) if total_staked > 0 else None,
            "roi": round(roi, 6) if roi is not None else None,
            "average_edge_prob": _mean_or_none(rows.get("edge_prob")) if not rows.empty else None,
            "average_ev": _mean_or_none(rows.get("ev")) if not rows.empty else None,
            "average_clv_decimal": _mean_or_none(bets.get("clv_decimal")) if not bets.empty else None,
        },
        "conclusion": _conclusion(
            leakage_passed=leakage_passed,
            odds_rows=len(odds),
            opportunity_count=len(rows),
            results_available=results_available,
            bet_count=bet_count,
            roi=roi,
        ),
    }
    return summary


def filter_market_source(odds: pd.DataFrame, market_source: str) -> pd.DataFrame:
    """Filter odds rows by bookmaker/source selection."""

    if odds.empty:
        return odds.copy()
    source = str(market_source or "all").strip().casefold()
    if source == "all":
        return odds.copy()
    frame = odds.copy()
    bookmaker = frame["bookmaker"].astype(str).str.casefold()
    odds_type = (
        frame["odds_type"].astype(str).str.casefold()
        if "odds_type" in frame.columns
        else pd.Series([""] * len(frame), index=frame.index)
    )
    is_closing = _bool_series(frame.get("is_closing"))
    if source == "pinnacle_closing":
        return frame[(bookmaker == "pinnacle") & is_closing].copy()
    if source in {"pinnacle_pre_close", "pinnacle_opening"}:
        return frame[(bookmaker == "pinnacle") & odds_type.isin({"pre_close", "opening"})].copy()
    return frame[bookmaker == source].copy()


def _settle_worldcup_stakes(
    rows: pd.DataFrame,
    *,
    stake_mode: str,
    flat_stake_amount: float,
    initial_bankroll: float,
    kelly_fraction: float,
    max_stake_pct: float,
) -> pd.DataFrame:
    frame = rows.copy()
    frame["__fixture_sort_key"] = frame.apply(_fixture_sort_key, axis=1)
    frame = frame.sort_values(["match_date", "__fixture_sort_key", "outcome"]).reset_index(drop=True)
    bankroll = float(initial_bankroll)
    stakes = []
    profits = []
    for row in frame.to_dict("records"):
        if not bool(row["bet_flag"]):
            stakes.append(0.0)
            profits.append(pd.NA if not bool(row.get("has_result")) else 0.0)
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
        profit = _settle_profit(stake, float(row["odds_taken"]), bool(row["result_win"]))
        bankroll += profit
        stakes.append(stake)
        profits.append(profit)
    frame["stake"] = stakes
    frame["profit"] = profits
    return frame.drop(columns=["__fixture_sort_key"], errors="ignore")


def _settle_profit(stake: float, odds_taken: float, won: bool) -> float:
    if won:
        return float(stake) * (float(odds_taken) - 1.0)
    return -float(stake)


def _safe_worldcup_clv(
    odds_taken: float,
    closing_odds: float | None,
    *,
    is_closing: bool,
) -> tuple[float | None, float | None, str]:
    if is_closing:
        return None, None, "invalid_closing_used_as_taken"
    if closing_odds is None:
        return None, None, "missing_closing_odds"
    if abs(float(odds_taken) - float(closing_odds)) < 1e-12:
        return None, None, "invalid_same_as_taken"
    try:
        return (
            clv_decimal(float(odds_taken), float(closing_odds)),
            clv_log(float(odds_taken), float(closing_odds)),
            "valid",
        )
    except (TypeError, ValueError):
        return None, None, "invalid_closing_odds"


def _filter_predictions_split(predictions: pd.DataFrame, split: str) -> pd.DataFrame:
    if "split" not in predictions.columns or split == "all":
        return predictions.copy()
    return predictions[predictions["split"].astype(str) == split].copy()


def _result_for_row(row: dict[str, Any]) -> str:
    for key in ("y_true", "result_1x2"):
        value = str(row.get(key) or "").strip()
        if value in VALID_RESULTS:
            return value
    return ""


def _safe_model_metrics(predictions: pd.DataFrame) -> dict[str, Any]:
    if predictions.empty or "y_true" not in predictions.columns:
        return {"number_of_matches": 0}
    labeled = predictions[predictions["y_true"].astype(str).isin(VALID_RESULTS)].copy()
    if labeled.empty:
        return {"number_of_matches": 0}
    try:
        return probability_metrics_from_predictions(labeled)
    except Exception as error:
        return {"number_of_matches": int(len(labeled)), "error": str(error)}


def _conclusion(
    *,
    leakage_passed: bool,
    odds_rows: int,
    opportunity_count: int,
    results_available: bool,
    bet_count: int,
    roi: float | None,
) -> str:
    if not leakage_passed:
        return "leakage risk, do not interpret"
    if odds_rows == 0 or opportunity_count == 0:
        return "no data"
    if not results_available:
        return "future odds only, no realized backtest"
    if opportunity_count < 400 or bet_count < 100:
        return "historical sample insufficient"
    if roi is not None and roi > 0:
        return "preliminary signal"
    return "no signal"


def _count_dict(frame: pd.DataFrame, column: str) -> dict[str, int]:
    if frame.empty or column not in frame.columns:
        return {}
    counts = frame[column].fillna("unknown").astype(str).value_counts()
    return {str(index): int(value) for index, value in counts.items()}


def _fixture_nunique(frame: pd.DataFrame) -> int:
    if frame.empty:
        return 0
    for column in ("research_fixture_id", "source_fixture_id", "match_id", "internal_match_id"):
        if column in frame.columns:
            values = frame[column].map(_normalize_join_key)
            values = values[values != ""]
            if not values.empty:
                return int(values.nunique())
    return 0


def _fixture_sort_key(row: pd.Series) -> str:
    for column in ("research_fixture_id", "source_fixture_id", "match_id", "internal_match_id"):
        value = _normalize_join_key(row.get(column))
        if value:
            return value
    return ""


def _mean_or_none(values: Any) -> float | None:
    series = pd.to_numeric(pd.Series(values), errors="coerce").dropna()
    if series.empty:
        return None
    return round(float(series.mean()), 6)


def _bool_series(values: Any) -> pd.Series:
    if values is None:
        return pd.Series(dtype=bool)
    return pd.Series(values).astype(str).str.casefold().isin({"1", "true", "yes", "y"})


def _float_or_none(value: Any) -> float | None:
    try:
        if pd.isna(value):
            return None
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed


def _bool_value(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().casefold() in {"1", "true", "yes", "y"}


def _novig_suffix(method: str) -> str:
    normalized = method.strip().casefold()
    if normalized in {"mult", "multiplicative"}:
        return "mult"
    if normalized == "shin":
        return "shin"
    if normalized == "power":
        return "power"
    raise ValueError(f"Unsupported no-vig method: {method}")


def _detect_predictions_path(requested: Path) -> Path:
    if requested.exists():
        return requested
    if requested == DEFAULT_PREDICTIONS and FALLBACK_PREDICTIONS.exists():
        return FALLBACK_PREDICTIONS
    return requested


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


def _expected_columns() -> list[str]:
    return [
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
        "model_prob",
        "market_prob_novig",
        "odds_taken",
        "closing_odds",
        "edge_prob",
        "ev",
        "candidate_flag",
        "bet_flag",
        "stake",
        "profit",
        "result_win",
        "has_result",
        "clv_decimal",
        "clv_log",
        "clv_status",
        "split",
        "bookmaker",
        "price_mode",
        "num_bookmakers",
        "best_odds_home",
        "best_odds_draw",
        "best_odds_away",
        "best_bookmaker_home",
        "best_bookmaker_draw",
        "best_bookmaker_away",
        "market_avg_odds_home",
        "market_avg_odds_draw",
        "market_avg_odds_away",
        "market_median_odds_home",
        "market_median_odds_draw",
        "market_median_odds_away",
        "market",
        "odds_type",
        "is_closing",
        "collected_at",
        "source_url",
        "source",
        "source_quality_score",
        "feature_quality_score",
        "missing_feature_flags",
        "candidate_filter_reason",
        "diagnostic_only",
        "y_true",
        "diagnostic_only_reason",
        "neutral",
    ]


if __name__ == "__main__":
    raise SystemExit(main())
