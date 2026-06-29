"""Store World Cup odds/candidate snapshots and compute CLV-so-far movement.

Offline research only. This does not place bets and does not interpret future
fixtures as realized edge.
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

from scripts.backtests.backtest_worldcup_market_edge_v4_1 import prepare_worldcup_market_rows  # noqa: E402


DEFAULT_ODDS = PROJECT_ROOT / "data" / "processed" / "odds" / "worldcup_odds_feature_store_asof.csv"
DEFAULT_CANDIDATES = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_2026_paper_tracking_candidates.csv"
)
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "data" / "processed" / "odds" / "snapshots"
DEFAULT_REPORT = PROJECT_ROOT / "reports" / "worldcup_2026_clv_snapshot_report.md"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Update World Cup CLV snapshot tracking.")
    parser.add_argument("--current-odds", default=str(DEFAULT_ODDS))
    parser.add_argument("--current-candidates", default=str(DEFAULT_CANDIDATES))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--report-output", default=str(DEFAULT_REPORT))
    parser.add_argument("--novig-method", default="shin", choices=["mult", "multiplicative", "shin", "power"])
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    odds = _read_csv(_resolve(args.current_odds))
    candidates = _read_csv(_resolve(args.current_candidates))
    tracking, manifest = update_clv_snapshots(
        odds,
        candidates,
        output_dir=_resolve(args.output_dir),
        report_output=_resolve(args.report_output),
        novig_method=args.novig_method,
    )
    print(f"written: {manifest['odds_snapshot_path']} rows={manifest['odds_rows']}")
    print(f"written: {manifest['candidates_snapshot_path']} rows={manifest['candidate_rows']}")
    print(f"written: {manifest['tracking_path']} rows={len(tracking)}")
    print(f"written: {manifest['report_path']}")
    print(f"clv_snapshot_status: {manifest['status_counts']}")
    return 0


def update_clv_snapshots(
    odds: pd.DataFrame,
    candidates: pd.DataFrame,
    *,
    output_dir: Path,
    report_output: Path,
    novig_method: str = "shin",
    timestamp: datetime | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Write snapshots and return latest CLV-so-far tracking."""

    output_dir.mkdir(parents=True, exist_ok=True)
    report_output.parent.mkdir(parents=True, exist_ok=True)
    now = timestamp or datetime.now(timezone.utc).replace(microsecond=0)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    token = now.strftime("%Y%m%dT%H%M%SZ")
    previous_odds_path = _latest_snapshot(output_dir, "odds_snapshot_")
    previous_odds = _read_csv(previous_odds_path) if previous_odds_path else pd.DataFrame()

    odds_snapshot = output_dir / f"odds_snapshot_{token}.csv"
    candidates_snapshot = output_dir / f"candidates_snapshot_{token}.csv"
    odds.to_csv(odds_snapshot, index=False, encoding="utf-8")
    candidates.to_csv(candidates_snapshot, index=False, encoding="utf-8")

    tracking = build_clv_tracking(
        candidates,
        current_odds=odds,
        previous_odds=previous_odds,
        novig_method=novig_method,
        snapshot_timestamp=now.isoformat(),
    )
    tracking_path = output_dir / "latest_clv_tracking.csv"
    tracking.to_csv(tracking_path, index=False, encoding="utf-8")
    report_output.write_text(render_clv_snapshot_report(tracking, previous_odds_path=previous_odds_path), encoding="utf-8")
    manifest = {
        "snapshot_timestamp": now.isoformat(),
        "odds_snapshot_path": str(odds_snapshot),
        "candidates_snapshot_path": str(candidates_snapshot),
        "tracking_path": str(tracking_path),
        "report_path": str(report_output),
        "previous_odds_snapshot_path": str(previous_odds_path) if previous_odds_path else None,
        "odds_rows": int(len(odds)),
        "candidate_rows": int(len(candidates)),
        "tracking_rows": int(len(tracking)),
        "status_counts": _count_dict(tracking, "clv_status"),
        "diagnostic_only": True,
    }
    _append_jsonl(output_dir / "snapshot_manifest.jsonl", manifest)
    return tracking, manifest


def build_clv_tracking(
    candidates: pd.DataFrame,
    *,
    current_odds: pd.DataFrame,
    previous_odds: pd.DataFrame,
    novig_method: str,
    snapshot_timestamp: str,
) -> pd.DataFrame:
    columns = [
        "candidate_id",
        "research_fixture_id",
        "source_fixture_id",
        "match_date",
        "kickoff_utc",
        "home_team",
        "away_team",
        "outcome",
        "price_mode",
        "bookmaker",
        "odds_taken",
        "odds_previous",
        "odds_current",
        "odds_change_pct",
        "implied_prob_previous",
        "implied_prob_current",
        "clv_so_far_decimal",
        "clv_so_far_log",
        "clv_status",
        "snapshot_timestamp",
        "diagnostic_only",
    ]
    if candidates.empty:
        return pd.DataFrame(columns=columns)
    current_indexes = _market_indexes(current_odds, candidates, novig_method=novig_method)
    previous_indexes = _market_indexes(previous_odds, candidates, novig_method=novig_method) if not previous_odds.empty else {}
    rows: list[dict[str, Any]] = []
    for candidate in candidates.to_dict("records"):
        outcome = str(candidate.get("outcome") or "").strip().casefold()
        mode = str(candidate.get("price_mode") or "best").strip().casefold()
        current_market = _lookup(current_indexes.get(mode, {}), candidate)
        previous_market = _lookup(previous_indexes.get(mode, {}), candidate) if previous_indexes else {}
        odds_taken = _float_or_none(candidate.get("odds_taken"))
        odds_current = _float_or_none(current_market.get(f"odds_{outcome}"))
        odds_previous = _float_or_none(previous_market.get(f"odds_{outcome}"))
        clv_decimal = _safe_ratio_minus_one(odds_taken, odds_current)
        clv_log_value = _safe_log_ratio(odds_taken, odds_current)
        rows.append(
            {
                "candidate_id": candidate.get("candidate_id"),
                "research_fixture_id": candidate.get("research_fixture_id"),
                "source_fixture_id": candidate.get("source_fixture_id"),
                "match_date": candidate.get("match_date"),
                "kickoff_utc": candidate.get("kickoff_utc"),
                "home_team": candidate.get("home_team"),
                "away_team": candidate.get("away_team"),
                "outcome": outcome,
                "price_mode": mode,
                "bookmaker": candidate.get("bookmaker"),
                "odds_taken": odds_taken,
                "odds_previous": odds_previous,
                "odds_current": odds_current,
                "odds_change_pct": _safe_pct_change(odds_previous, odds_current),
                "implied_prob_previous": _implied_prob(odds_previous),
                "implied_prob_current": _implied_prob(odds_current),
                "clv_so_far_decimal": clv_decimal,
                "clv_so_far_log": clv_log_value,
                "clv_status": _clv_status(odds_taken, odds_previous, odds_current),
                "snapshot_timestamp": snapshot_timestamp,
                "diagnostic_only": True,
            }
        )
    return pd.DataFrame(rows, columns=columns)


def render_clv_snapshot_report(tracking: pd.DataFrame, *, previous_odds_path: Path | None) -> str:
    lines = [
        "# World Cup 2026 CLV Snapshot Tracking",
        "",
        "This is CLV-so-far tracking for paper candidates. It is not final CLV and does not imply realized edge.",
        "",
        "## Summary",
        "",
        _kv_table(
            {
                "tracking_rows": len(tracking),
                "status_counts": _count_dict(tracking, "clv_status"),
                "previous_snapshot": str(previous_odds_path) if previous_odds_path else "none",
                "positive_so_far": int((tracking.get("clv_so_far_decimal", pd.Series(dtype=float)) > 0).sum()) if not tracking.empty else 0,
                "negative_so_far": int((tracking.get("clv_so_far_decimal", pd.Series(dtype=float)) < 0).sum()) if not tracking.empty else 0,
                "diagnostic_only": True,
            }
        ),
        "",
        "## Candidate Movement",
        "",
        _movement_table(tracking),
        "",
        "## Interpretation",
        "",
        "- `clv_so_far_decimal = odds_taken / odds_current - 1`.",
        "- Positive CLV so far means the available price moved down after the tracked price.",
        "- Negative CLV so far means the available price moved up after the tracked price.",
        "- Final CLV requires a closing snapshot near kickoff.",
        "- ROI/profit requires settled results and is not calculated here.",
    ]
    return "\n".join(lines) + "\n"


def _market_indexes(
    odds: pd.DataFrame,
    candidates: pd.DataFrame,
    *,
    novig_method: str,
) -> dict[str, dict[tuple[str, str], dict[str, Any]]]:
    if odds.empty or candidates.empty:
        return {}
    modes = sorted(set(candidates.get("price_mode", pd.Series(["best"])).fillna("best").astype(str).str.casefold()))
    indexes = {}
    for mode in modes:
        if mode not in {"best", "median", "average", "bookmaker"}:
            mode = "best"
        market = prepare_worldcup_market_rows(odds, price_mode=mode, novig_method=novig_method)
        indexes[mode] = _multi_key_index(market)
    return indexes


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


def _clv_status(odds_taken: float | None, odds_previous: float | None, odds_current: float | None) -> str:
    if odds_taken is None or odds_taken <= 1.0 or odds_current is None or odds_current <= 1.0:
        return "invalid"
    if odds_previous is None or odds_previous <= 1.0:
        return "first_snapshot"
    delta = odds_current - odds_previous
    if abs(delta) <= 1e-9:
        return "unchanged"
    if delta < 0:
        return "moved_positive"
    return "moved_negative"


def _safe_ratio_minus_one(numerator: float | None, denominator: float | None) -> float | None:
    if numerator is None or denominator is None or denominator <= 0:
        return None
    return numerator / denominator - 1.0


def _safe_log_ratio(numerator: float | None, denominator: float | None) -> float | None:
    if numerator is None or denominator is None or numerator <= 0 or denominator <= 0:
        return None
    return math.log(numerator / denominator)


def _safe_pct_change(previous: float | None, current: float | None) -> float | None:
    if previous is None or current is None or previous <= 0:
        return None
    return (current - previous) / previous


def _implied_prob(odds: float | None) -> float | None:
    if odds is None or odds <= 1.0:
        return None
    return 1.0 / odds


def _latest_snapshot(output_dir: Path, prefix: str) -> Path | None:
    if not output_dir.exists():
        return None
    matches = sorted(output_dir.glob(f"{prefix}*.csv"))
    return matches[-1] if matches else None


def _append_jsonl(path: Path, row: dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def _kv_table(values: dict[str, Any]) -> str:
    return _markdown_table([{"metric": key, "value": value} for key, value in values.items()], ["metric", "value"])


def _movement_table(tracking: pd.DataFrame) -> str:
    columns = [
        "match_date",
        "home_team",
        "away_team",
        "outcome",
        "odds_taken",
        "odds_previous",
        "odds_current",
        "clv_so_far_decimal",
        "clv_status",
    ]
    if tracking.empty:
        return "_No tracking rows._"
    frame = tracking.copy()
    for column in ("odds_taken", "odds_previous", "odds_current", "clv_so_far_decimal"):
        frame[column] = pd.to_numeric(frame[column], errors="coerce").round(6)
    return _markdown_table(frame[columns].head(100).to_dict("records"), columns)


def _markdown_table(rows: list[dict[str, Any]], columns: list[str]) -> str:
    if not rows:
        return "_No rows._"
    header = "| " + " | ".join(columns) + " |"
    separator = "| " + " | ".join("---" for _ in columns) + " |"
    body = []
    for row in rows:
        body.append("| " + " | ".join(_escape(row.get(column)) for column in columns) + " |")
    return "\n".join([header, separator, *body])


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


def _escape(value: Any) -> str:
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value).replace("|", "\\|").replace("\n", " ")


def _read_csv(path: Path | None) -> pd.DataFrame:
    if path is None or not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, low_memory=False)


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


if __name__ == "__main__":
    raise SystemExit(main())
