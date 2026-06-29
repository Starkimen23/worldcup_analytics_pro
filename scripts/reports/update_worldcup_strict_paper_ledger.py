"""P2K-WC strict paper tracking ledger and CLV-so-far monitor.

Offline research only. This script does not touch production endpoints, does
not place bets, does not automate betting, and does not emit betting orders or
recommendations.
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


DEFAULT_STABILITY = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_2026_candidate_stability_matrix.csv"
)
DEFAULT_EV_CANDIDATES = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_2026_draw_recalibrated_ev_candidates.csv"
)
DEFAULT_LEDGER = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_2026_strict_paper_ledger.csv"
)
DEFAULT_WATCHLIST = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_2026_strict_watchlist.csv"
)
DEFAULT_REPORT = PROJECT_ROOT / "reports" / "worldcup_2026_strict_paper_tracking_report.md"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Update strict World Cup paper tracking ledger.")
    parser.add_argument("--stability-matrix", default=str(DEFAULT_STABILITY))
    parser.add_argument("--ev-candidates", default=str(DEFAULT_EV_CANDIDATES))
    parser.add_argument("--existing-ledger", default=str(DEFAULT_LEDGER))
    parser.add_argument("--ledger-output", default=str(DEFAULT_LEDGER))
    parser.add_argument("--watchlist-output", default=str(DEFAULT_WATCHLIST))
    parser.add_argument("--report-output", default=str(DEFAULT_REPORT))
    parser.add_argument(
        "--stress-method",
        default="segment_draw_shrink",
        choices=["global_draw_shrink", "segment_draw_shrink", "conservative_draw_cap"],
    )
    parser.add_argument("--timestamp", default="")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    timestamp = _parse_timestamp(args.timestamp)
    stability = _read_csv(_resolve(args.stability_matrix))
    ev_candidates = _read_csv(_resolve(args.ev_candidates))
    existing_ledger = _read_csv(_resolve(args.existing_ledger))
    ledger, watchlist, summary = build_strict_paper_tracking_outputs(
        stability,
        ev_candidates,
        existing_ledger=existing_ledger,
        stress_method=args.stress_method,
        timestamp=timestamp,
    )
    write_outputs(
        ledger,
        watchlist,
        summary,
        ledger_output=_resolve(args.ledger_output),
        watchlist_output=_resolve(args.watchlist_output),
        report_output=_resolve(args.report_output),
    )
    print(f"written: {_resolve(args.ledger_output)} rows={len(ledger)}")
    print(f"written: {_resolve(args.watchlist_output)} rows={len(watchlist)}")
    print(f"written: {_resolve(args.report_output)}")
    print(f"primary_strict: {summary['primary_strict']}")
    print(f"watchlist: {summary['watchlist']}")
    print(f"lost_signal: {summary['lost_signal']}")
    print(f"clv_status_counts: {summary['clv_status_counts']}")
    print("diagnostic_only=true")
    return 0


def build_strict_paper_tracking_outputs(
    stability: pd.DataFrame,
    ev_candidates: pd.DataFrame,
    *,
    existing_ledger: pd.DataFrame | None = None,
    stress_method: str = "segment_draw_shrink",
    timestamp: datetime | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Return persistent strict ledger, strict watchlist, and report summary."""

    now = timestamp or datetime.now(timezone.utc).replace(microsecond=0)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    snapshot_ts = now.isoformat()
    existing = existing_ledger if existing_ledger is not None else pd.DataFrame()
    method = _normalize_method(stress_method)
    ev_index = _ev_candidate_index(ev_candidates, preferred_method=method)
    stability_index = _stability_index(stability)
    primary = _current_status_rows(stability, "primary_strict")
    watchlist = build_strict_watchlist(stability, ev_index, preferred_method=method, snapshot_timestamp=snapshot_ts)
    ledger = build_persistent_ledger(
        primary,
        ev_index,
        stability_index,
        existing,
        preferred_method=method,
        snapshot_timestamp=snapshot_ts,
    )
    summary = summarize_strict_tracking(ledger, watchlist, primary, stability, snapshot_timestamp=snapshot_ts)
    return ledger, watchlist, summary


def build_persistent_ledger(
    primary: pd.DataFrame,
    ev_index: dict[tuple[str, str], dict[str, Any]],
    stability_index: dict[str, dict[str, Any]],
    existing_ledger: pd.DataFrame,
    *,
    preferred_method: str,
    snapshot_timestamp: str,
) -> pd.DataFrame:
    """Merge current primary_strict rows into persistent ledger."""

    existing_index = _ledger_index(existing_ledger)
    primary_index = {_candidate_id(row): row for row in primary.to_dict("records")}
    all_candidate_ids = list(dict.fromkeys([*existing_index.keys(), *primary_index.keys()]))
    rows: list[dict[str, Any]] = []
    for candidate_id in all_candidate_ids:
        existing = existing_index.get(candidate_id, {})
        stability = primary_index.get(candidate_id) or stability_index.get(candidate_id, {})
        ev = _ev_for_candidate(ev_index, candidate_id, preferred_method)
        active = candidate_id in primary_index
        rows.append(
            _ledger_row(
                candidate_id,
                stability=stability,
                ev=ev,
                existing=existing,
                active=active,
                snapshot_timestamp=snapshot_timestamp,
                preferred_method=preferred_method,
            )
        )
    if not rows:
        return pd.DataFrame(columns=_ledger_columns())
    output = pd.DataFrame(rows, columns=_ledger_columns())
    return output.sort_values(["match_date", "fixture", "outcome", "candidate_id"]).reset_index(drop=True)


def build_strict_watchlist(
    stability: pd.DataFrame,
    ev_index: dict[tuple[str, str], dict[str, Any]],
    *,
    preferred_method: str,
    snapshot_timestamp: str,
) -> pd.DataFrame:
    """Return current non-ledger watchlist rows."""

    rows: list[dict[str, Any]] = []
    for stability_row in _current_status_rows(stability, "watchlist").to_dict("records"):
        candidate_id = _candidate_id(stability_row)
        ev = _ev_for_candidate(ev_index, candidate_id, preferred_method)
        rows.append(
            {
                "candidate_id": candidate_id,
                "research_fixture_id": _first(stability_row, ev, "research_fixture_id"),
                "source_fixture_id": _first(stability_row, ev, "source_fixture_id"),
                "match_date": _first(stability_row, ev, "match_date"),
                "kickoff_utc": _first(stability_row, ev, "kickoff_utc"),
                "fixture": _first(stability_row, "fixture")
                or f"{_first(stability_row, ev, 'home_team')} vs {_first(stability_row, ev, 'away_team')}",
                "home_team": _first(stability_row, ev, "home_team"),
                "away_team": _first(stability_row, ev, "away_team"),
                "outcome": _text(_first(stability_row, ev, "outcome")).casefold(),
                "stability_class": _first(stability_row, "stability_class"),
                "downgrade_reason": _first(stability_row, "downgrade_reason"),
                "method": preferred_method,
                "model_prob_adjusted": _number(_first(ev, "model_prob_adjusted"), _first(stability_row, "adjusted_model_prob_segment")),
                "market_prob": _number(_first(ev, "market_prob_novig")),
                "odds_current": _number(_first(ev, "odds_taken")),
                "EV_adjusted": _number(_first(ev, "EV_adjusted"), _first(stability_row, "EV_segment")),
                "edge_prob_adjusted": _number(_first(ev, "edge_prob_adjusted"), _first(stability_row, "edge_segment")),
                "bookmaker": _first(ev, "bookmaker"),
                "source": _first(ev, "source"),
                "collected_at": _first(ev, "collected_at"),
                "feature_quality_score": _number(_first(ev, "feature_quality_score")),
                "snapshot_timestamp": snapshot_timestamp,
                "diagnostic_only": True,
            }
        )
    if not rows:
        return pd.DataFrame(columns=_watchlist_columns())
    return pd.DataFrame(rows, columns=_watchlist_columns()).sort_values(
        ["match_date", "fixture", "outcome", "candidate_id"]
    )


def summarize_strict_tracking(
    ledger: pd.DataFrame,
    watchlist: pd.DataFrame,
    primary: pd.DataFrame,
    stability: pd.DataFrame,
    *,
    snapshot_timestamp: str,
) -> dict[str, Any]:
    return {
        "generated_at": snapshot_timestamp,
        "diagnostic_only": True,
        "primary_strict": int(len(primary)),
        "ledger_rows": int(len(ledger)),
        "watchlist": int(len(watchlist)),
        "lost_signal": _count_value(ledger, "status", "lost_signal"),
        "still_active": _count_value(ledger, "status", "still_active"),
        "clv_status_counts": _count_dict(ledger, "clv_status"),
        "result_status_counts": _count_dict(ledger, "result_status"),
        "final_status_counts": _count_dict(stability, "final_status"),
        "no_real_bets": True,
        "no_betting_automation": True,
        "no_production_endpoint_touched": True,
    }


def write_outputs(
    ledger: pd.DataFrame,
    watchlist: pd.DataFrame,
    summary: dict[str, Any],
    *,
    ledger_output: Path,
    watchlist_output: Path,
    report_output: Path,
) -> None:
    ledger_output.parent.mkdir(parents=True, exist_ok=True)
    watchlist_output.parent.mkdir(parents=True, exist_ok=True)
    report_output.parent.mkdir(parents=True, exist_ok=True)
    ledger.to_csv(ledger_output, index=False, encoding="utf-8")
    watchlist.to_csv(watchlist_output, index=False, encoding="utf-8")
    report_output.write_text(render_strict_tracking_report(ledger, watchlist, summary), encoding="utf-8")


def render_strict_tracking_report(
    ledger: pd.DataFrame,
    watchlist: pd.DataFrame,
    summary: dict[str, Any],
) -> str:
    lines = [
        "# World Cup 2026 Strict Paper Tracking Ledger",
        "",
        "Offline paper-tracking monitor only. This report does not contain betting orders, betting automation, or real-money recommendations.",
        "",
        "## Summary",
        "",
        _kv_table(
            {
                "generated_at": summary.get("generated_at"),
                "primary_strict": summary.get("primary_strict"),
                "ledger_rows": summary.get("ledger_rows"),
                "watchlist": summary.get("watchlist"),
                "still_active": summary.get("still_active"),
                "lost_signal": summary.get("lost_signal"),
                "clv_status_counts": summary.get("clv_status_counts"),
                "result_status_counts": summary.get("result_status_counts"),
                "diagnostic_only": True,
            }
        ),
        "",
        "## Primary Strict Ledger",
        "",
        _ledger_table(ledger),
        "",
        "## Watchlist",
        "",
        _watchlist_table(watchlist),
        "",
        "## Lost Signal",
        "",
        _lost_signal_table(ledger),
        "",
        "## CLV So Far",
        "",
        _kv_table(
            {
                "positive_clv": _count_value(ledger, "clv_status", "positive_clv"),
                "negative_clv": _count_value(ledger, "clv_status", "negative_clv"),
                "unchanged_clv": _count_value(ledger, "clv_status", "unchanged"),
                "invalid_clv": _count_value(ledger, "clv_status", "invalid"),
            }
        ),
        "",
        "## Safety",
        "",
        "- No real bets are placed.",
        "- No betting automation is created.",
        "- Initial tracked odds are preserved once a candidate enters the ledger.",
        "- Current odds and CLV are diagnostic snapshots only.",
        "- Settlement fields, when populated, are diagnostic per-unit outcomes only.",
        "- diagnostic_only=true.",
    ]
    return "\n".join(lines) + "\n"


def _ledger_row(
    candidate_id: str,
    *,
    stability: dict[str, Any],
    ev: dict[str, Any],
    existing: dict[str, Any],
    active: bool,
    snapshot_timestamp: str,
    preferred_method: str,
) -> dict[str, Any]:
    current = _current_tracking_fields(stability, ev, preferred_method=preferred_method)
    first_seen = _preserve(existing, "first_seen_at", snapshot_timestamp)
    last_active = snapshot_timestamp if active else _preserve(existing, "last_active_at", "")
    lost_signal_at = "" if active else _preserve(existing, "lost_signal_at", snapshot_timestamp)
    status = "still_active" if active else "lost_signal"
    row = {
        "candidate_id": candidate_id,
        "research_fixture_id": _preserve(existing, "research_fixture_id", current["research_fixture_id"]),
        "source_fixture_id": _preserve(existing, "source_fixture_id", current["source_fixture_id"]),
        "match_date": _preserve(existing, "match_date", current["match_date"]),
        "kickoff_utc": _preserve(existing, "kickoff_utc", current["kickoff_utc"]),
        "fixture": _preserve(existing, "fixture", current["fixture"]),
        "home_team": _preserve(existing, "home_team", current["home_team"]),
        "away_team": _preserve(existing, "away_team", current["away_team"]),
        "outcome": _preserve(existing, "outcome", current["outcome"]),
        "status": status,
        "final_status_current": current["final_status_current"],
        "stability_class_current": current["stability_class_current"],
        "signal_movement": _signal_movement(
            _initial_number(existing, "EV_adjusted_initial", current["EV_adjusted_current"]),
            current["EV_adjusted_current"],
        ),
        "first_seen_at": first_seen,
        "last_checked_at": snapshot_timestamp,
        "last_active_at": last_active,
        "lost_signal_at": lost_signal_at,
        "method_initial": _preserve(existing, "method_initial", preferred_method),
        "method_current": preferred_method,
        "odds_taken_initial": _initial_number(existing, "odds_taken_initial", current["odds_current"]),
        "odds_current": current["odds_current"],
        "bookmaker_initial": _preserve(existing, "bookmaker_initial", current["bookmaker_current"]),
        "bookmaker_current": current["bookmaker_current"],
        "source_initial": _preserve(existing, "source_initial", current["source_current"]),
        "source_current": current["source_current"],
        "collected_at_initial": _preserve(existing, "collected_at_initial", current["collected_at_current"]),
        "collected_at_current": current["collected_at_current"],
        "price_mode_initial": _preserve(existing, "price_mode_initial", current["price_mode_current"]),
        "price_mode_current": current["price_mode_current"],
        "model_prob_adjusted_initial": _initial_number(
            existing,
            "model_prob_adjusted_initial",
            current["model_prob_adjusted_current"],
        ),
        "model_prob_adjusted_current": current["model_prob_adjusted_current"],
        "market_prob_initial": _initial_number(existing, "market_prob_initial", current["market_prob_current"]),
        "market_prob_current": current["market_prob_current"],
        "EV_adjusted_initial": _initial_number(existing, "EV_adjusted_initial", current["EV_adjusted_current"]),
        "EV_adjusted_current": current["EV_adjusted_current"],
        "edge_prob_adjusted_initial": _initial_number(
            existing,
            "edge_prob_adjusted_initial",
            current["edge_prob_adjusted_current"],
        ),
        "edge_prob_adjusted_current": current["edge_prob_adjusted_current"],
        "feature_quality_score_initial": _initial_number(
            existing,
            "feature_quality_score_initial",
            current["feature_quality_score_current"],
        ),
        "feature_quality_score_current": current["feature_quality_score_current"],
        "odds_change_from_initial": _odds_change(
            _initial_number(existing, "odds_taken_initial", current["odds_current"]),
            current["odds_current"],
        ),
        "clv_so_far_decimal": _clv_decimal(
            _initial_number(existing, "odds_taken_initial", current["odds_current"]),
            current["odds_current"],
        ),
        "clv_so_far_log": _clv_log(
            _initial_number(existing, "odds_taken_initial", current["odds_current"]),
            current["odds_current"],
        ),
        "clv_status": _clv_status(
            _initial_number(existing, "odds_taken_initial", current["odds_current"]),
            current["odds_current"],
        ),
        "has_result": current["has_result"],
        "y_true": current["y_true"],
        "diagnostic_result_win": current["diagnostic_result_win"],
        "diagnostic_return_per_unit": _diagnostic_return_per_unit(
            current["diagnostic_result_win"],
            _initial_number(existing, "odds_taken_initial", current["odds_current"]),
        ),
        "result_status": "settled_diagnostic" if _bool_value(current["has_result"]) else "pending",
        "real_stake": 0.0,
        "real_profit": pd.NA,
        "diagnostic_only": True,
    }
    return row


def _current_tracking_fields(
    stability: dict[str, Any],
    ev: dict[str, Any],
    *,
    preferred_method: str,
) -> dict[str, Any]:
    outcome = _text(_first(stability, ev, "outcome")).casefold()
    result_win = _result_win(ev, outcome)
    return {
        "research_fixture_id": _first(stability, ev, "research_fixture_id"),
        "source_fixture_id": _first(stability, ev, "source_fixture_id"),
        "match_date": _first(stability, ev, "match_date"),
        "kickoff_utc": _first(stability, ev, "kickoff_utc"),
        "fixture": _first(stability, "fixture")
        or f"{_first(stability, ev, 'home_team')} vs {_first(stability, ev, 'away_team')}",
        "home_team": _first(stability, ev, "home_team"),
        "away_team": _first(stability, ev, "away_team"),
        "outcome": outcome,
        "final_status_current": _first(stability, "final_status"),
        "stability_class_current": _first(stability, "stability_class"),
        "odds_current": _number(_first(ev, "odds_taken")),
        "bookmaker_current": _first(ev, "bookmaker"),
        "source_current": _first(ev, "source"),
        "collected_at_current": _first(ev, "collected_at"),
        "price_mode_current": _first(ev, "price_mode"),
        "model_prob_adjusted_current": _number(
            _first(ev, "model_prob_adjusted"),
            _first(stability, "adjusted_model_prob_segment"),
        ),
        "market_prob_current": _number(_first(ev, "market_prob_novig")),
        "EV_adjusted_current": _number(_first(ev, "EV_adjusted"), _first(stability, "EV_segment")),
        "edge_prob_adjusted_current": _number(_first(ev, "edge_prob_adjusted"), _first(stability, "edge_segment")),
        "feature_quality_score_current": _number(_first(ev, "feature_quality_score")),
        "has_result": _first(ev, "has_result"),
        "y_true": _first(ev, "y_true"),
        "diagnostic_result_win": result_win,
        "preferred_method": preferred_method,
    }


def _ev_candidate_index(
    ev_candidates: pd.DataFrame,
    *,
    preferred_method: str,
) -> dict[tuple[str, str], dict[str, Any]]:
    output: dict[tuple[str, str], dict[str, Any]] = {}
    if ev_candidates.empty:
        return output
    frame = ev_candidates.copy()
    if "candidate_id" not in frame.columns:
        return output
    for row in frame.to_dict("records"):
        candidate_id = _candidate_id(row)
        method = _text(row.get("method"))
        output[(candidate_id, method)] = row
        source_id = _text(row.get("source_candidate_id"))
        if source_id:
            output[(source_id, method)] = row
    for row in frame.to_dict("records"):
        candidate_id = _candidate_id(row)
        output.setdefault((candidate_id, preferred_method), row)
    return output


def _stability_index(stability: pd.DataFrame) -> dict[str, dict[str, Any]]:
    if stability.empty or "candidate_id" not in stability.columns:
        return {}
    return {_candidate_id(row): row for row in stability.to_dict("records")}


def _ledger_index(ledger: pd.DataFrame) -> dict[str, dict[str, Any]]:
    if ledger.empty or "candidate_id" not in ledger.columns:
        return {}
    return {_candidate_id(row): row for row in ledger.to_dict("records")}


def _current_status_rows(stability: pd.DataFrame, status: str) -> pd.DataFrame:
    if stability.empty or "final_status" not in stability.columns:
        return pd.DataFrame(columns=stability.columns)
    return stability[stability["final_status"].astype(str).eq(status)].copy()


def _ev_for_candidate(
    ev_index: dict[tuple[str, str], dict[str, Any]],
    candidate_id: str,
    preferred_method: str,
) -> dict[str, Any]:
    return ev_index.get((candidate_id, preferred_method), {}) or ev_index.get((candidate_id, ""), {})


def _candidate_id(row: dict[str, Any]) -> str:
    existing = _text(row.get("candidate_id")).strip()
    if existing:
        return existing
    fixture_id = _text(_first(row, "research_fixture_id", "source_fixture_id")).strip() or "unknown_fixture"
    outcome = _text(row.get("outcome")).strip().casefold() or "unknown"
    return f"wc2026_{fixture_id}_{outcome}"


def _normalize_method(method: str) -> str:
    text = str(method or "").strip()
    return text or "segment_draw_shrink"


def _result_win(ev: dict[str, Any], outcome: str) -> Any:
    direct = _first(ev, "result_win", "diagnostic_result_win")
    if not _is_missing(direct):
        return _bool_value(direct)
    y_true = _text(_first(ev, "y_true")).strip()
    if not y_true:
        return pd.NA
    return _outcome_to_y_true(outcome) == y_true


def _outcome_to_y_true(outcome: str) -> str:
    return {"home": "home_win", "draw": "draw", "away": "away_win"}.get(outcome, "")


def _diagnostic_return_per_unit(result_win: Any, odds_taken: float | None) -> float | None:
    if _is_missing(result_win) or odds_taken is None:
        return None
    return float(odds_taken) - 1.0 if _bool_value(result_win) else -1.0


def _signal_movement(initial_ev: float | None, current_ev: float | None) -> str:
    if initial_ev is None or current_ev is None:
        return "unknown"
    delta = current_ev - initial_ev
    if abs(delta) <= 1e-9:
        return "unchanged"
    return "improved" if delta > 0 else "declined"


def _clv_decimal(initial_odds: float | None, current_odds: float | None) -> float | None:
    if initial_odds is None or current_odds is None or current_odds <= 0:
        return None
    return float(initial_odds) / float(current_odds) - 1.0


def _clv_log(initial_odds: float | None, current_odds: float | None) -> float | None:
    if initial_odds is None or current_odds is None or initial_odds <= 0 or current_odds <= 0:
        return None
    return math.log(float(initial_odds) / float(current_odds))


def _clv_status(initial_odds: float | None, current_odds: float | None) -> str:
    value = _clv_decimal(initial_odds, current_odds)
    if value is None:
        return "invalid"
    if abs(value) <= 1e-9:
        return "unchanged"
    return "positive_clv" if value > 0 else "negative_clv"


def _odds_change(initial_odds: float | None, current_odds: float | None) -> float | None:
    if initial_odds is None or current_odds is None:
        return None
    return float(current_odds) - float(initial_odds)


def _initial_number(existing: dict[str, Any], column: str, fallback: Any) -> float | None:
    value = _number(existing.get(column))
    return value if value is not None else _number(fallback)


def _preserve(existing: dict[str, Any], column: str, fallback: Any) -> Any:
    value = existing.get(column)
    if _is_missing(value) or _text(value).strip() == "":
        return fallback
    return value


def _number(*values: Any) -> float | None:
    for value in values:
        parsed = _float_or_none(value)
        if parsed is not None:
            return parsed
    return None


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
            if not _is_missing(value) and _text(value).strip():
                return value
    return pd.NA


def _bool_value(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return _text(value).strip().casefold() in {"1", "true", "yes", "y"}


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


def _is_missing(value: Any) -> bool:
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def _text(value: Any, default: str = "") -> str:
    if _is_missing(value):
        return default
    return str(value)


def _count_dict(frame: pd.DataFrame, column: str) -> dict[str, int]:
    if frame.empty or column not in frame.columns:
        return {}
    counts = frame[column].fillna("unknown").astype(str).value_counts()
    return {str(index): int(value) for index, value in counts.items()}


def _count_value(frame: pd.DataFrame, column: str, value: str) -> int:
    if frame.empty or column not in frame.columns:
        return 0
    return int(frame[column].astype(str).eq(value).sum())


def _round_frame(frame: pd.DataFrame) -> pd.DataFrame:
    output = frame.copy()
    for column in output.columns:
        if column.endswith("status") or column in {"status", "result_status"}:
            continue
        if any(token in column for token in ("odds", "prob", "EV", "edge", "clv", "return")):
            output[column] = pd.to_numeric(output[column], errors="coerce").round(6)
    return output


def _ledger_table(ledger: pd.DataFrame) -> str:
    columns = [
        "match_date",
        "fixture",
        "outcome",
        "status",
        "odds_taken_initial",
        "odds_current",
        "clv_so_far_decimal",
        "clv_status",
        "EV_adjusted_current",
    ]
    if ledger.empty:
        return "_No strict paper ledger rows._"
    return _markdown_table(_round_frame(ledger)[columns].head(100).to_dict("records"), columns)


def _watchlist_table(watchlist: pd.DataFrame) -> str:
    columns = ["match_date", "fixture", "outcome", "odds_current", "EV_adjusted", "downgrade_reason"]
    if watchlist.empty:
        return "_No watchlist rows._"
    return _markdown_table(_round_frame(watchlist)[columns].head(100).to_dict("records"), columns)


def _lost_signal_table(ledger: pd.DataFrame) -> str:
    if ledger.empty:
        return "_No lost-signal rows._"
    lost = ledger[ledger["status"].astype(str).eq("lost_signal")].copy()
    if lost.empty:
        return "_No lost-signal rows._"
    columns = ["match_date", "fixture", "outcome", "lost_signal_at", "EV_adjusted_current", "clv_status"]
    return _markdown_table(_round_frame(lost)[columns].head(100).to_dict("records"), columns)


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
    if _is_missing(value):
        return ""
    return str(value).replace("|", "\\|").replace("\n", " ")


def _parse_timestamp(value: str) -> datetime | None:
    if not value:
        return None
    parsed = pd.to_datetime(value, errors="coerce", utc=True)
    if pd.isna(parsed):
        raise ValueError(f"Invalid timestamp: {value}")
    return parsed.to_pydatetime().replace(microsecond=0)


def _read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, low_memory=False)


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


def _ledger_columns() -> list[str]:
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
        "status",
        "final_status_current",
        "stability_class_current",
        "signal_movement",
        "first_seen_at",
        "last_checked_at",
        "last_active_at",
        "lost_signal_at",
        "method_initial",
        "method_current",
        "odds_taken_initial",
        "odds_current",
        "bookmaker_initial",
        "bookmaker_current",
        "source_initial",
        "source_current",
        "collected_at_initial",
        "collected_at_current",
        "price_mode_initial",
        "price_mode_current",
        "model_prob_adjusted_initial",
        "model_prob_adjusted_current",
        "market_prob_initial",
        "market_prob_current",
        "EV_adjusted_initial",
        "EV_adjusted_current",
        "edge_prob_adjusted_initial",
        "edge_prob_adjusted_current",
        "feature_quality_score_initial",
        "feature_quality_score_current",
        "odds_change_from_initial",
        "clv_so_far_decimal",
        "clv_so_far_log",
        "clv_status",
        "has_result",
        "y_true",
        "diagnostic_result_win",
        "diagnostic_return_per_unit",
        "result_status",
        "real_stake",
        "real_profit",
        "diagnostic_only",
    ]


def _watchlist_columns() -> list[str]:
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
        "stability_class",
        "downgrade_reason",
        "method",
        "model_prob_adjusted",
        "market_prob",
        "odds_current",
        "EV_adjusted",
        "edge_prob_adjusted",
        "bookmaker",
        "source",
        "collected_at",
        "feature_quality_score",
        "snapshot_timestamp",
        "diagnostic_only",
    ]


if __name__ == "__main__":
    raise SystemExit(main())
