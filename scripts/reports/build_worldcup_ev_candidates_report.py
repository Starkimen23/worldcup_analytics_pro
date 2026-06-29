"""Build a World Cup EV/disagreement candidates report.

Candidates are not bets. This report is for paper tracking and research only.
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

from scripts.backtests.backtest_worldcup_market_edge_v4_1 import (  # noqa: E402
    build_worldcup_backtest_rows,
)


DEFAULT_ODDS = PROJECT_ROOT / "data" / "processed" / "odds" / "worldcup_odds_feature_store_asof.csv"
DEFAULT_PREDICTIONS = (
    PROJECT_ROOT / "data" / "processed" / "predictions" / "v4_1_predictions_worldcup_odds_fixtures_asof.csv"
)
FALLBACK_PREDICTIONS = (
    PROJECT_ROOT / "data" / "processed" / "predictions" / "v4_1_predictions_international_asof.csv"
)
DEFAULT_OUTPUT = PROJECT_ROOT / "reports" / "worldcup_ev_candidates_report.md"
DEFAULT_WORLD_CUP_OUTPUT = PROJECT_ROOT / "reports" / "worldcup_2026_ev_candidates.md"
DEFAULT_PAPER_OUTPUT = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_2026_paper_tracking_candidates.csv"
)
DEFAULT_MANIFEST = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "odds"
    / "international"
    / "theoddsapi"
    / "theoddsapi_fetch_manifest.jsonl"
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build World Cup EV candidate report.")
    parser.add_argument("--odds", default=str(DEFAULT_ODDS))
    parser.add_argument("--predictions", default=str(DEFAULT_PREDICTIONS))
    parser.add_argument("--output", default=str(DEFAULT_WORLD_CUP_OUTPUT))
    parser.add_argument("--paper-output", default=str(DEFAULT_PAPER_OUTPUT))
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    parser.add_argument("--novig-method", default="shin", choices=["mult", "multiplicative", "shin", "power"])
    parser.add_argument(
        "--price-mode",
        default="best",
        choices=["bookmaker", "best", "median", "average"],
    )
    parser.add_argument("--ev-threshold", type=float, default=0.03)
    parser.add_argument("--edge-threshold", type=float, default=0.02)
    parser.add_argument("--min-odds", type=float, default=1.40)
    parser.add_argument("--max-odds", type=float, default=8.00)
    parser.add_argument("--min-bookmakers", type=int, default=3)
    parser.add_argument("--min-feature-quality", type=float, default=0.70)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    odds_path = _resolve(args.odds)
    predictions_path = _detect_predictions_path(_resolve(args.predictions))
    odds = pd.read_csv(odds_path, low_memory=False) if odds_path.exists() else pd.DataFrame()
    predictions = (
        pd.read_csv(predictions_path, low_memory=False)
        if predictions_path.exists()
        else pd.DataFrame()
    )
    rows = (
        build_worldcup_backtest_rows(
            predictions,
            odds,
            novig_method=args.novig_method,
            ev_threshold=args.ev_threshold,
            edge_threshold=args.edge_threshold,
            min_odds=args.min_odds,
            max_odds=args.max_odds,
            price_mode=args.price_mode,
            min_bookmakers=args.min_bookmakers,
            min_feature_quality=args.min_feature_quality,
            stake_mode="flat",
            flat_stake_amount=1.0,
            initial_bankroll=100.0,
            kelly_fraction=0.25,
            max_stake_pct=0.01,
        )
        if not odds.empty and not predictions.empty
        else pd.DataFrame()
    )
    paper = build_paper_tracking_seed(rows)
    manifest = read_latest_manifest(_resolve(args.manifest))
    report = render_candidate_report(
        rows,
        odds=odds,
        predictions=predictions,
        paper_rows=len(paper),
        manifest=manifest,
        price_mode=args.price_mode,
        thresholds={
            "ev_threshold": args.ev_threshold,
            "edge_threshold": args.edge_threshold,
            "min_odds": args.min_odds,
            "max_odds": args.max_odds,
            "min_bookmakers": args.min_bookmakers,
            "min_feature_quality": args.min_feature_quality,
        },
    )
    output = _resolve(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(report, encoding="utf-8")
    paper_output = _resolve(args.paper_output)
    paper_output.parent.mkdir(parents=True, exist_ok=True)
    paper.to_csv(paper_output, index=False, encoding="utf-8")
    print(f"written: {output}")
    print(f"written: {paper_output} rows={len(paper)}")
    return 0


def render_candidate_report(
    rows: pd.DataFrame,
    *,
    odds: pd.DataFrame | None = None,
    predictions: pd.DataFrame | None = None,
    paper_rows: int = 0,
    manifest: dict[str, Any] | None = None,
    price_mode: str = "best",
    thresholds: dict[str, Any] | None = None,
    odds_rows: int | None = None,
    prediction_rows: int | None = None,
) -> str:
    """Render conservative candidate-only markdown."""

    odds_frame = odds if odds is not None else pd.DataFrame()
    prediction_frame = predictions if predictions is not None else pd.DataFrame()
    scoped_odds = _filter_odds_to_predictions(odds_frame, prediction_frame)
    if scoped_odds.empty:
        scoped_odds = odds_frame
    candidate_count = (
        int(rows["candidate_flag"].fillna(False).sum())
        if not rows.empty and "candidate_flag" in rows.columns
        else 0
    )
    has_results = bool(rows["has_result"].fillna(False).any()) if not rows.empty and "has_result" in rows.columns else False
    summary = {
        "odds_rows": odds_rows if odds_rows is not None else _complete_1x2_rows(scoped_odds),
        "odds_rows_scoped_total": len(scoped_odds),
        "odds_fixtures": _fixture_nunique(scoped_odds),
        "prediction_rows": prediction_rows if prediction_rows is not None else len(prediction_frame),
        "predictable_fixtures": _fixture_nunique(prediction_frame),
        "bookmakers": _bookmaker_count(scoped_odds),
        "joined_opportunities": len(rows),
        "candidate_count": candidate_count,
        "paper_tracking_candidates": paper_rows,
        "price_mode": price_mode,
        "source": _source_label(rows if not rows.empty else scoped_odds),
        "requests_remaining": _manifest_value(manifest, "requests_remaining"),
        "has_results": has_results,
        "diagnostic_only": True,
    }
    lines = [
        "# World Cup 2026 EV / Disagreement Candidates",
        "",
        "This is a research and paper-tracking report. Rows are candidates and model-vs-market disagreements, not realized edge.",
        "",
        "## Summary",
        "",
        _kv_table(summary),
        "",
        "## Filters",
        "",
        _kv_table(thresholds or {}),
        "",
        "## Fixtures",
        "",
        _fixture_table(rows, prediction_frame, scoped_odds),
        "",
        "## Candidates",
        "",
    ]
    if candidate_count == 0:
        lines.append(_no_candidate_explanation(rows))
    else:
        columns = [
            "match_date",
            "home_team",
            "away_team",
            "outcome",
            "bookmaker",
            "price_mode",
            "odds_type",
            "num_bookmakers",
            "odds_taken",
            "model_prob",
            "market_prob_novig",
            "edge_prob",
            "ev",
            "source_quality_score",
            "feature_quality_score",
            "candidate_filter_reason",
        ]
        candidates = rows[rows["candidate_flag"].astype(bool)].copy()
        for column in columns:
            if column not in candidates.columns:
                candidates[column] = ""
        candidates = _round_report_columns(candidates)
        lines.append(_markdown_table(candidates[columns].head(100).to_dict("records"), columns))
    lines.extend(
        [
            "",
            "## Warnings",
            "",
            "- No realized ROI yet for future/current fixtures.",
            "- No final CLV yet; current snapshots need later closing-line comparison.",
            "- Odds snapshots are current only and can move before kickoff.",
            "- Candidates require paper tracking before any performance interpretation.",
            "- diagnostic_only=true for future/current fixtures without settled results.",
        ]
    )
    return "\n".join(lines) + "\n"


def build_paper_tracking_seed(rows: pd.DataFrame) -> pd.DataFrame:
    """Return offline paper-tracking candidates from current report rows."""

    columns = [
        "candidate_id",
        "research_fixture_id",
        "source_fixture_id",
        "internal_match_id",
        "match_date",
        "kickoff_utc",
        "home_team",
        "away_team",
        "outcome",
        "model_prob",
        "market_prob_novig",
        "odds_taken",
        "bookmaker",
        "price_mode",
        "ev",
        "edge_prob",
        "collected_at",
        "source",
        "feature_quality_score",
        "clv_status",
        "result_status",
        "diagnostic_only",
    ]
    if rows.empty or "candidate_flag" not in rows.columns:
        return pd.DataFrame(columns=columns)
    candidates = rows[rows["candidate_flag"].fillna(False).astype(bool)].copy()
    records = []
    for row in candidates.to_dict("records"):
        fixture_id = (
            row.get("research_fixture_id")
            or row.get("source_fixture_id")
            or row.get("internal_match_id")
            or row.get("match_id")
            or "unknown"
        )
        outcome = row.get("outcome") or "unknown"
        source = row.get("source") or "unknown"
        bookmaker = row.get("bookmaker") or "unknown"
        collected = row.get("collected_at") or ""
        records.append(
            {
                "candidate_id": f"wc2026_{fixture_id}_{outcome}_{source}_{bookmaker}_{_date_token(collected)}",
                "research_fixture_id": row.get("research_fixture_id"),
                "source_fixture_id": row.get("source_fixture_id"),
                "internal_match_id": row.get("internal_match_id"),
                "match_date": row.get("match_date"),
                "kickoff_utc": row.get("kickoff_utc"),
                "home_team": row.get("home_team"),
                "away_team": row.get("away_team"),
                "outcome": outcome,
                "model_prob": row.get("model_prob"),
                "market_prob_novig": row.get("market_prob_novig"),
                "odds_taken": row.get("odds_taken"),
                "bookmaker": bookmaker,
                "price_mode": row.get("price_mode"),
                "ev": row.get("ev"),
                "edge_prob": row.get("edge_prob"),
                "collected_at": collected,
                "source": source,
                "feature_quality_score": row.get("feature_quality_score"),
                "clv_status": "current_snapshot"
                if str(row.get("clv_status") or "").casefold() == "current_snapshot"
                else "not_started",
                "result_status": "pending",
                "diagnostic_only": True,
            }
        )
    return pd.DataFrame(records, columns=columns)


def read_latest_manifest(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    latest: dict[str, Any] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            latest = json.loads(line)
        except json.JSONDecodeError:
            continue
    return latest


def _kv_table(values: dict[str, object]) -> str:
    return _markdown_table(
        [{"metric": key, "value": value} for key, value in values.items()],
        ["metric", "value"],
    )


def _markdown_table(rows: list[dict[str, object]], columns: list[str]) -> str:
    if not rows:
        return "_No rows._"
    header = "| " + " | ".join(columns) + " |"
    separator = "| " + " | ".join("---" for _ in columns) + " |"
    body = []
    for row in rows:
        body.append(
            "| "
            + " | ".join(str(row.get(column, "")).replace("|", "\\|") for column in columns)
            + " |"
        )
    return "\n".join([header, separator, *body])


def _fixture_table(rows: pd.DataFrame, predictions: pd.DataFrame, odds: pd.DataFrame) -> str:
    columns = [
        "match_date",
        "kickoff_utc",
        "home_team",
        "away_team",
        "research_fixture_id",
        "source_fixture_id",
        "num_bookmakers",
        "feature_quality_score",
        "diagnostic_only",
    ]
    source = rows if not rows.empty else predictions
    if source.empty:
        source = odds
    if source.empty:
        return "_No fixtures available._"
    frame = source.copy()
    for column in columns:
        if column not in frame.columns:
            frame[column] = ""
    if "home_team_raw" in frame.columns and frame["home_team"].eq("").all():
        frame["home_team"] = frame["home_team_raw"]
    if "away_team_raw" in frame.columns and frame["away_team"].eq("").all():
        frame["away_team"] = frame["away_team_raw"]
    frame["diagnostic_only"] = True
    key_cols = [column for column in ("research_fixture_id", "source_fixture_id", "match_date", "home_team", "away_team") if column in frame.columns]
    if key_cols:
        frame = frame.drop_duplicates(subset=key_cols)
    frame = _round_report_columns(frame)
    return _markdown_table(frame[columns].head(50).to_dict("records"), columns)


def _no_candidate_explanation(rows: pd.DataFrame) -> str:
    if rows.empty:
        return "_No candidate rows joined. Check prediction/odds fixture keys and input paths._"
    if "candidate_filter_reason" in rows.columns:
        reasons = rows["candidate_filter_reason"].fillna("unknown").astype(str).value_counts().head(10)
        return _markdown_table(
            [{"reason": reason, "rows": int(count)} for reason, count in reasons.items()],
            ["reason", "rows"],
        )
    return "_No candidate rows cleared the configured thresholds._"


def _round_report_columns(frame: pd.DataFrame) -> pd.DataFrame:
    output = frame.copy()
    for column in (
        "model_prob",
        "market_prob_novig",
        "edge_prob",
        "ev",
        "source_quality_score",
        "feature_quality_score",
        "odds_taken",
    ):
        if column in output.columns:
            output[column] = pd.to_numeric(output[column], errors="coerce").round(6)
    return output


def _fixture_nunique(frame: pd.DataFrame) -> int:
    if frame.empty:
        return 0
    for column in ("research_fixture_id", "source_fixture_id", "match_id", "internal_match_id"):
        if column in frame.columns:
            values = frame[column].dropna().astype(str)
            values = values[~values.str.casefold().isin({"", "nan", "none", "<na>"})]
            if not values.empty:
                return int(values.nunique())
    return 0


def _filter_odds_to_predictions(odds: pd.DataFrame, predictions: pd.DataFrame) -> pd.DataFrame:
    if odds.empty or predictions.empty:
        return pd.DataFrame()
    for column in ("research_fixture_id", "source_fixture_id", "match_id", "internal_match_id"):
        if column not in odds.columns or column not in predictions.columns:
            continue
        keys = predictions[column].dropna().astype(str)
        keys = keys[~keys.str.casefold().isin({"", "nan", "none", "<na>"})]
        if keys.empty:
            continue
        scoped = odds[odds[column].astype(str).isin(set(keys))].copy()
        if not scoped.empty:
            return scoped
    return pd.DataFrame()


def _bookmaker_count(frame: pd.DataFrame) -> int:
    if frame.empty or "bookmaker" not in frame.columns:
        return 0
    return int(frame["bookmaker"].dropna().astype(str).nunique())


def _complete_1x2_rows(frame: pd.DataFrame) -> int:
    if frame.empty or "market" not in frame.columns:
        return 0
    mask = (
        frame["market"].astype(str).str.casefold().eq("1x2")
        & frame[["odds_home", "odds_draw", "odds_away"]].notna().all(axis=1)
    )
    return int(mask.sum())


def _source_label(frame: pd.DataFrame) -> str:
    if frame.empty or "source" not in frame.columns:
        return "unknown"
    sources = sorted(frame["source"].dropna().astype(str).unique())
    if len(sources) == 1 and sources[0] == "theoddsapi":
        return "The Odds API"
    return ", ".join(sources) if sources else "unknown"


def _manifest_value(manifest: dict[str, Any] | None, key: str) -> Any:
    if not manifest:
        return ""
    if key in manifest:
        return manifest[key]
    headers = manifest.get("response_headers")
    if isinstance(headers, dict):
        return headers.get(key) or headers.get(key.replace("_", "-")) or ""
    return ""


def _date_token(value: object) -> str:
    parsed = pd.to_datetime(value, errors="coerce", utc=True)
    if pd.isna(parsed):
        return "undated"
    return parsed.strftime("%Y%m%dT%H%M%SZ")


def _detect_predictions_path(requested: Path) -> Path:
    if requested.exists():
        return requested
    if requested == DEFAULT_PREDICTIONS and FALLBACK_PREDICTIONS.exists():
        return FALLBACK_PREDICTIONS
    return requested


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


if __name__ == "__main__":
    raise SystemExit(main())
