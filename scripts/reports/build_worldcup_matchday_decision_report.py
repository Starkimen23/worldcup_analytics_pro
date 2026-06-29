"""Build the matchday paper-tracking decision report.

Diagnostic-only research. No production endpoint changes, no betting
automation, no realized ROI claims.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from pandas.errors import EmptyDataError

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.v4.common import md_table, normalize_team  # noqa: E402

DEFAULT_COMPARISON = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_2026_v4_1_vs_xgboost_candidates.csv"
)
DEFAULT_ODDS = PROJECT_ROOT / "data" / "processed" / "odds" / "worldcup_odds_feature_store_asof.csv"
DEFAULT_OUTPUT = PROJECT_ROOT / "reports" / "worldcup_2026_matchday_decision_report.md"

REQUESTED_FIXTURES = [
    ("Brazil", "Japan"),
    ("Germany", "Paraguay"),
    ("Netherlands", "Morocco"),
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build World Cup matchday decision report.")
    parser.add_argument("--comparison", default=str(DEFAULT_COMPARISON))
    parser.add_argument("--odds", default=str(DEFAULT_ODDS))
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    comparison = _read_csv(_resolve(args.comparison))
    odds = _read_csv(_resolve(args.odds))
    report = build_matchday_decision_report(comparison, odds)
    output = _resolve(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(report, encoding="utf-8")
    print(f"written: {output}")
    print("diagnostic_only=true")
    print("betting_automation=false")
    print("promote_to_production=false")
    return 0


def build_matchday_decision_report(comparison: pd.DataFrame, odds: pd.DataFrame) -> str:
    generated_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    fixtures = fixture_rows(odds)
    requested_coverage = requested_fixture_coverage(fixtures)
    current_candidates = (
        comparison[comparison["source"].astype(str).eq("baseline_candidate")].copy()
        if not comparison.empty and "source" in comparison.columns
        else pd.DataFrame(columns=comparison.columns)
    )
    final_columns = [
        "fixture",
        "outcome",
        "p_v4_1_adjusted",
        "p_xgb",
        "p_market_median",
        "odds_taken",
        "EV_v4_1_adjusted",
        "EV_xgb",
        "final_today_status",
        "reason",
    ]
    lines = [
        "# World Cup 2026 Matchday Decision Report",
        "",
        f"generated_at: `{generated_at}`",
        "",
        "## Fixtures With Odds",
        "",
        md_table(
            ["kickoff_utc", "fixture", "source_fixture_id", "bookmakers"],
            [[row.get("kickoff_utc"), row.get("fixture"), row.get("source_fixture_id"), row.get("bookmakers")] for row in fixtures],
        ),
        "",
        "## Requested Fixture Coverage",
        "",
        md_table(["fixture", "in_odds"], requested_coverage),
        "",
        "## Current v4.1 Draw-adjusted Candidates",
        "",
        md_table(
            [
                "fixture",
                "outcome",
                "p_v4_1_adjusted",
                "EV_v4_1_adjusted",
                "baseline_status",
                "final_today_status",
            ],
            frame_rows(
                current_candidates,
                [
                    "fixture",
                    "outcome",
                    "p_v4_1_adjusted",
                    "EV_v4_1_adjusted",
                    "baseline_status",
                    "final_today_status",
                ],
            ),
        ),
        "",
        "## XGBoost Confirmation",
        "",
        md_table(
            [
                "fixture",
                "outcome",
                "p_xgb",
                "p_market_median",
                "EV_xgb",
                "agreement_status",
                "final_today_status",
            ],
            frame_rows(
                comparison,
                [
                    "fixture",
                    "outcome",
                    "p_xgb",
                    "p_market_median",
                    "EV_xgb",
                    "agreement_status",
                    "final_today_status",
                ],
            ),
        ),
        "",
        "## Final Paper-tracking Table",
        "",
        md_table(
            [
                "fixture",
                "outcome",
                "v4.1 adjusted prob",
                "XGBoost prob",
                "market median prob",
                "odds_taken",
                "EV v4.1",
                "EV XGB",
                "status",
                "reason",
            ],
            final_rows(comparison, final_columns),
        ),
        "",
        "## Warnings",
        "",
        "- diagnostic_only: `true`",
        "- no real bets",
        "- no betting automation",
        "- no realized ROI",
        "- no final CLV",
        "- model risk: XGBoost is a shadow sanity check, not a production replacement",
        "- promote_to_production: `false`",
    ]
    return "\n".join(lines) + "\n"


def fixture_rows(odds: pd.DataFrame) -> list[dict[str, Any]]:
    if odds.empty:
        return []
    frame = odds.copy()
    if "source_fixture_id" in frame.columns:
        frame = frame[frame["source_fixture_id"].map(lambda value: bool(text(value).strip()))].copy()
    if "kickoff_utc" in frame.columns:
        frame = frame[frame["kickoff_utc"].map(lambda value: bool(text(value).strip()))].copy()
    if frame.empty:
        return []
    if "home_team_raw" not in frame.columns:
        frame["home_team_raw"] = frame.get("home_team", "")
    if "away_team_raw" not in frame.columns:
        frame["away_team_raw"] = frame.get("away_team", "")
    rows = []
    for source_fixture_id, group in frame.groupby("source_fixture_id", dropna=False):
        first = group.iloc[0].to_dict()
        home = text(first.get("home_team_raw") or first.get("home_team"))
        away = text(first.get("away_team_raw") or first.get("away_team"))
        rows.append(
            {
                "source_fixture_id": text(source_fixture_id),
                "kickoff_utc": text(first.get("kickoff_utc")),
                "fixture": f"{home} vs {away}",
                "home_team": home,
                "away_team": away,
                "bookmakers": int(group["bookmaker"].nunique()) if "bookmaker" in group.columns else len(group),
            }
        )
    rows.sort(key=lambda row: (row.get("kickoff_utc") or "", row.get("fixture") or ""))
    return rows


def requested_fixture_coverage(fixtures: list[dict[str, Any]]) -> list[list[Any]]:
    available = {
        (normalize_team(row.get("home_team")), normalize_team(row.get("away_team")))
        for row in fixtures
    }
    rows = []
    for home, away in REQUESTED_FIXTURES:
        rows.append([f"{home} vs {away}", (normalize_team(home), normalize_team(away)) in available])
    return rows


def frame_rows(frame: pd.DataFrame, columns: list[str]) -> list[list[Any]]:
    if frame.empty:
        return []
    for column in columns:
        if column not in frame.columns:
            frame[column] = pd.NA
    return [[row.get(column) for column in columns] for row in frame[columns].to_dict("records")]


def final_rows(frame: pd.DataFrame, columns: list[str]) -> list[list[Any]]:
    rows = []
    for row in frame_rows(frame, columns):
        rows.append(row)
    return rows


def text(value: Any) -> str:
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value)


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
