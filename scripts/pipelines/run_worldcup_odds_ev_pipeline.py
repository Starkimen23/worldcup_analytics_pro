"""Run the offline World Cup odds to EV-candidate research pipeline."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_ODDS = PROJECT_ROOT / "data" / "processed" / "odds" / "worldcup_odds_feature_store_asof.csv"
DEFAULT_FIXTURES = PROJECT_ROOT / "data" / "processed" / "odds" / "worldcup_future_fixtures_from_odds.csv"
DEFAULT_FEATURES = PROJECT_ROOT / "data" / "processed" / "features" / "v4_1_future_features_from_odds.csv"
DEFAULT_PREDICTIONS = (
    PROJECT_ROOT / "data" / "processed" / "predictions" / "v4_1_predictions_worldcup_odds_fixtures_asof.csv"
)
DEFAULT_REPORT = PROJECT_ROOT / "reports" / "worldcup_2026_ev_candidates.md"
DEFAULT_PAPER = PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_2026_paper_tracking_candidates.csv"
DEFAULT_AUDIT_REPORT = PROJECT_ROOT / "reports" / "worldcup_2026_ev_candidates_audit.md"
DEFAULT_AUDIT = PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_2026_ev_candidates_audit.csv"
DEFAULT_AUDIT_FLAGS = PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_2026_ev_candidates_flags.csv"
DEFAULT_CONSERVATIVE = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_2026_conservative_candidates.csv"
)
DEFAULT_DRAW_STRESS_REPORT = PROJECT_ROOT / "reports" / "worldcup_2026_draw_recalibration_stress_test.md"
DEFAULT_BACKTEST_OUTPUT_DIR = PROJECT_ROOT / "data" / "processed" / "backtests"
DEFAULT_STABILITY_MATRIX = DEFAULT_BACKTEST_OUTPUT_DIR / "worldcup_2026_candidate_stability_matrix.csv"
DEFAULT_DRAW_RECALIBRATED_EV = DEFAULT_BACKTEST_OUTPUT_DIR / "worldcup_2026_draw_recalibrated_ev_candidates.csv"
DEFAULT_STRICT_LEDGER = DEFAULT_BACKTEST_OUTPUT_DIR / "worldcup_2026_strict_paper_ledger.csv"
DEFAULT_STRICT_WATCHLIST = DEFAULT_BACKTEST_OUTPUT_DIR / "worldcup_2026_strict_watchlist.csv"
DEFAULT_STRICT_LEDGER_REPORT = PROJECT_ROOT / "reports" / "worldcup_2026_strict_paper_tracking_report.md"
DEFAULT_SNAPSHOT_DIR = PROJECT_ROOT / "data" / "processed" / "odds" / "snapshots"
DEFAULT_CLV_REPORT = PROJECT_ROOT / "reports" / "worldcup_2026_clv_snapshot_report.md"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run World Cup odds EV research pipeline.")
    parser.add_argument("--fetch-odds", default="false")
    parser.add_argument("--source", default="theoddsapi")
    parser.add_argument("--sport-key", default="soccer_fifa_world_cup")
    parser.add_argument("--regions", default="us,uk,eu,au")
    parser.add_argument("--markets", default="h2h")
    parser.add_argument("--api-key-env", default="THE_ODDS_API_KEY")
    parser.add_argument(
        "--price-mode",
        default="best",
        choices=["bookmaker", "best", "median", "average"],
    )
    parser.add_argument("--novig-method", default="shin", choices=["mult", "multiplicative", "shin", "power"])
    parser.add_argument("--ev-threshold", type=float, default=0.03)
    parser.add_argument("--edge-threshold", type=float, default=0.02)
    parser.add_argument("--min-odds", type=float, default=1.40)
    parser.add_argument("--max-odds", type=float, default=8.00)
    parser.add_argument("--min-bookmakers", type=int, default=3)
    parser.add_argument("--min-feature-quality", type=float, default=0.70)
    parser.add_argument("--dry-run", default="false")
    parser.add_argument("--build-market-edge-report", default="false")
    parser.add_argument("--audit-candidates", default="false")
    parser.add_argument("--draw-recalibration-stress", default="false")
    parser.add_argument(
        "--draw-stress-method",
        default="segment_draw_shrink",
        choices=["global_draw_shrink", "segment_draw_shrink", "conservative_draw_cap"],
    )
    parser.add_argument("--strict-paper-ledger", default="false")
    parser.add_argument("--update-clv-snapshot", default="false")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    commands = build_commands(args, python_executable=sys.executable)
    if _bool(args.dry_run):
        for command in commands:
            print(_format_command(command))
        return 0
    for command in commands:
        print(f"running: {_format_command(command)}")
        subprocess.run(command, cwd=PROJECT_ROOT, check=True)
    print_pipeline_counts()
    return 0


def build_commands(
    args: argparse.Namespace,
    *,
    python_executable: str | None = None,
) -> list[list[str]]:
    """Build subprocess commands for the pipeline."""

    py = python_executable or sys.executable
    commands: list[list[str]] = []
    if _bool(args.fetch_odds):
        if str(args.source).strip().casefold() != "theoddsapi":
            raise ValueError("Only source=theoddsapi is wired for live fetches.")
        commands.append(
            [
                py,
                str(PROJECT_ROOT / "scripts" / "odds" / "fetch_theoddsapi_worldcup_2026_odds.py"),
                "--sport-key",
                str(args.sport_key),
                "--regions",
                str(args.regions),
                "--markets",
                str(args.markets),
                "--api-key-env",
                str(args.api_key_env),
                "--dry-run",
                "false",
            ]
        )
    commands.extend(
        [
            [
                py,
                str(PROJECT_ROOT / "scripts" / "odds" / "build_international_odds_feature_store.py"),
                "--competition-scope",
                "international",
            ],
            [
                py,
                str(PROJECT_ROOT / "scripts" / "odds" / "build_worldcup_future_fixtures_from_odds.py"),
                "--odds",
                str(DEFAULT_ODDS),
                "--output",
                str(DEFAULT_FIXTURES),
            ],
            [
                py,
                str(PROJECT_ROOT / "scripts" / "backtests" / "build_v4_1_future_features_from_odds.py"),
                "--fixtures",
                str(DEFAULT_FIXTURES),
                "--output",
                str(DEFAULT_FEATURES),
            ],
            [
                py,
                str(PROJECT_ROOT / "scripts" / "backtests" / "generate_v4_1_predictions_for_odds_fixtures.py"),
                "--features",
                str(DEFAULT_FEATURES),
                "--output",
                str(DEFAULT_PREDICTIONS),
            ],
            [
                py,
                str(PROJECT_ROOT / "scripts" / "reports" / "build_worldcup_ev_candidates_report.py"),
                "--odds",
                str(DEFAULT_ODDS),
                "--predictions",
                str(DEFAULT_PREDICTIONS),
                "--output",
                str(DEFAULT_REPORT),
                "--paper-output",
                str(DEFAULT_PAPER),
                "--novig-method",
                str(args.novig_method),
                "--price-mode",
                str(args.price_mode),
                "--ev-threshold",
                str(args.ev_threshold),
                "--edge-threshold",
                str(args.edge_threshold),
                "--min-odds",
                str(args.min_odds),
                "--max-odds",
                str(args.max_odds),
                "--min-bookmakers",
                str(args.min_bookmakers),
                "--min-feature-quality",
                str(args.min_feature_quality),
            ],
        ]
    )
    if _bool(getattr(args, "build_market_edge_report", False)):
        commands.extend(
            [
                [
                    py,
                    str(PROJECT_ROOT / "scripts" / "backtests" / "backtest_worldcup_market_edge_v4_1.py"),
                    "--predictions",
                    str(DEFAULT_PREDICTIONS),
                    "--odds",
                    str(DEFAULT_ODDS),
                    "--competition-scope",
                    "international",
                    "--split",
                    "all",
                    "--market-source",
                    "all",
                    "--novig-method",
                    str(args.novig_method),
                    "--price-mode",
                    str(args.price_mode),
                    "--ev-threshold",
                    str(args.ev_threshold),
                    "--edge-threshold",
                    str(args.edge_threshold),
                    "--min-odds",
                    str(args.min_odds),
                    "--max-odds",
                    str(args.max_odds),
                    "--min-bookmakers",
                    str(args.min_bookmakers),
                    "--min-feature-quality",
                    str(args.min_feature_quality),
                ],
                [
                    py,
                    str(PROJECT_ROOT / "scripts" / "reports" / "build_worldcup_market_edge_report.py"),
                ],
            ]
        )
    if _bool(getattr(args, "audit_candidates", False)):
        commands.append(
            [
                py,
                str(PROJECT_ROOT / "scripts" / "reports" / "audit_worldcup_ev_candidates.py"),
                "--candidates",
                str(DEFAULT_PAPER),
                "--features",
                str(DEFAULT_FEATURES),
                "--predictions",
                str(DEFAULT_PREDICTIONS),
                "--odds",
                str(DEFAULT_ODDS),
                "--output",
                str(DEFAULT_AUDIT_REPORT),
                "--audit-output",
                str(DEFAULT_AUDIT),
                "--flags-output",
                str(DEFAULT_AUDIT_FLAGS),
                "--novig-method",
                str(args.novig_method),
                "--ev-threshold",
                str(args.ev_threshold),
                "--edge-threshold",
                str(args.edge_threshold),
                "--min-odds",
                str(args.min_odds),
                "--max-odds",
                str(args.max_odds),
                "--min-bookmakers",
                str(args.min_bookmakers),
                "--min-feature-quality",
                str(args.min_feature_quality),
            ]
        )
    if _bool(getattr(args, "draw_recalibration_stress", False)):
        commands.append(
            [
                py,
                str(PROJECT_ROOT / "scripts" / "reports" / "stress_test_worldcup_draw_recalibration.py"),
                "--predictions",
                str(DEFAULT_PREDICTIONS),
                "--features",
                str(DEFAULT_FEATURES),
                "--odds",
                str(DEFAULT_ODDS),
                "--conservative-candidates",
                str(DEFAULT_CONSERVATIVE),
                "--output-dir",
                str(DEFAULT_BACKTEST_OUTPUT_DIR),
                "--report-output",
                str(DEFAULT_DRAW_STRESS_REPORT),
                "--novig-method",
                str(args.novig_method),
                "--price-mode",
                str(args.price_mode),
                "--ev-threshold",
                str(args.ev_threshold),
                "--edge-threshold",
                str(args.edge_threshold),
                "--min-odds",
                str(args.min_odds),
                "--max-odds",
                str(args.max_odds),
                "--min-bookmakers",
                str(args.min_bookmakers),
                "--min-feature-quality",
                str(args.min_feature_quality),
                "--draw-stress-method",
                str(args.draw_stress_method),
            ]
        )
    if _bool(getattr(args, "strict_paper_ledger", False)):
        commands.append(
            [
                py,
                str(PROJECT_ROOT / "scripts" / "reports" / "update_worldcup_strict_paper_ledger.py"),
                "--stability-matrix",
                str(DEFAULT_STABILITY_MATRIX),
                "--ev-candidates",
                str(DEFAULT_DRAW_RECALIBRATED_EV),
                "--existing-ledger",
                str(DEFAULT_STRICT_LEDGER),
                "--ledger-output",
                str(DEFAULT_STRICT_LEDGER),
                "--watchlist-output",
                str(DEFAULT_STRICT_WATCHLIST),
                "--report-output",
                str(DEFAULT_STRICT_LEDGER_REPORT),
                "--stress-method",
                str(args.draw_stress_method),
            ]
        )
    if _bool(getattr(args, "update_clv_snapshot", False)):
        commands.append(
            [
                py,
                str(PROJECT_ROOT / "scripts" / "backtests" / "update_worldcup_clv_snapshots.py"),
                "--current-odds",
                str(DEFAULT_ODDS),
                "--current-candidates",
                str(DEFAULT_PAPER),
                "--output-dir",
                str(DEFAULT_SNAPSHOT_DIR),
                "--report-output",
                str(DEFAULT_CLV_REPORT),
                "--novig-method",
                str(args.novig_method),
            ]
        )
    return commands


def print_pipeline_counts() -> None:
    odds = _read_csv(DEFAULT_ODDS)
    fixtures = _read_csv(DEFAULT_FIXTURES)
    predictions = _read_csv(DEFAULT_PREDICTIONS)
    paper = _read_csv(DEFAULT_PAPER)
    audit = _read_csv(DEFAULT_AUDIT)
    conservative = _read_csv(DEFAULT_CONSERVATIVE)
    stability = _read_csv(DEFAULT_BACKTEST_OUTPUT_DIR / "worldcup_2026_candidate_stability_matrix.csv")
    strict_ledger = _read_csv(DEFAULT_STRICT_LEDGER)
    strict_watchlist = _read_csv(DEFAULT_STRICT_WATCHLIST)
    clv = _read_csv(DEFAULT_SNAPSHOT_DIR / "latest_clv_tracking.csv")
    odds_1x2 = _complete_1x2_rows(odds)
    print(f"odds_rows_1x2_complete: {odds_1x2}")
    print(f"fixtures: {len(fixtures)}")
    print(f"predictable_fixtures: {len(predictions)}")
    print(f"candidates: {len(paper)}")
    if not conservative.empty:
        print(f"conservative_candidates: {_count_dict(conservative, 'conservative_status')}")
    if not audit.empty:
        print(f"candidate_grade_counts: {_count_dict(audit, 'candidate_grade')}")
        print(f"robust_candidates: {int((audit['robustness_class'] == 'robust_candidate').sum())}")
        print(f"audit_report: {DEFAULT_AUDIT_REPORT}")
    if not stability.empty:
        print(f"strict_candidates_after_draw_recalibration: {int((stability['final_status'] == 'primary_strict').sum())}")
        print(f"draw_recalibration_watchlist: {int((stability['final_status'] == 'watchlist').sum())}")
        print(f"draw_recalibration_excluded: {int((stability['final_status'] == 'excluded').sum())}")
        print(f"draw_recalibration_report: {DEFAULT_DRAW_STRESS_REPORT}")
    if not strict_ledger.empty:
        print(f"strict_paper_ledger_status: {_count_dict(strict_ledger, 'status')}")
        print(f"strict_paper_ledger_clv: {_count_dict(strict_ledger, 'clv_status')}")
        print(f"strict_paper_watchlist: {len(strict_watchlist)}")
        print(f"strict_paper_tracking_report: {DEFAULT_STRICT_LEDGER_REPORT}")
    if not clv.empty:
        print(f"clv_snapshot_status: {_count_dict(clv, 'clv_status')}")
        print(f"clv_report: {DEFAULT_CLV_REPORT}")
    print(f"report: {DEFAULT_REPORT}")


def _complete_1x2_rows(frame: pd.DataFrame) -> int:
    if frame.empty or "market" not in frame.columns:
        return 0
    mask = (
        frame["market"].astype(str).str.casefold().eq("1x2")
        & frame[["odds_home", "odds_draw", "odds_away"]].notna().all(axis=1)
    )
    return int(mask.sum())


def _read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, low_memory=False)


def _count_dict(frame: pd.DataFrame, column: str) -> dict[str, int]:
    if frame.empty or column not in frame.columns:
        return {}
    counts = frame[column].fillna("unknown").astype(str).value_counts()
    return {str(index): int(value) for index, value in counts.items()}


def _format_command(command: list[str]) -> str:
    return " ".join(f'"{part}"' if " " in part else part for part in command)


def _bool(value: Any) -> bool:
    return str(value or "").strip().casefold() in {"1", "true", "yes", "y"}


if __name__ == "__main__":
    raise SystemExit(main())
