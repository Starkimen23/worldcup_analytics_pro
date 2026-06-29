"""Import local World Cup 2026 odds files and build a candidate report.

The report uses candidate/disagreement language only. It does not call rows
bets and does not calculate realized edge without results.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.backtests.backtest_worldcup_market_edge_v4_1 import (  # noqa: E402
    build_worldcup_backtest_rows,
)
from src.odds.international.competition_mapping import filter_by_competition_scope  # noqa: E402
from src.odds.international.fixture_matching import match_odds_to_draft_matches  # noqa: E402
from src.odds.international.local_csv_adapter import load_local_csv_exports  # noqa: E402
from src.odds.international.local_xlsx_adapter import load_local_xlsx_exports  # noqa: E402
from src.odds.international.sportmonks_adapter import load_sportmonks_exports  # noqa: E402
from src.odds.international.thestatsapi_adapter import load_thestatsapi_exports  # noqa: E402
from src.odds.international.theoddsapi_adapter import load_theoddsapi_exports  # noqa: E402
from src.odds.international.worldcup_schema import canonicalize_worldcup_odds, empty_worldcup_odds_frame  # noqa: E402
from src.odds.team_mapping import load_team_aliases  # noqa: E402


DEFAULT_INPUT = PROJECT_ROOT / "data" / "raw" / "odds" / "international" / "worldcup_2026"
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "processed" / "odds" / "worldcup_2026_current_odds.csv"
DEFAULT_ALIASES = PROJECT_ROOT / "data" / "mappings" / "national_team_aliases.yml"
DEFAULT_DRAFT_MATCHES = PROJECT_ROOT / "data" / "processed" / "v4" / "match_feature_store_asof.csv"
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
DEFAULT_REPORT = PROJECT_ROOT / "reports" / "worldcup_2026_ev_candidates.md"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Import local World Cup 2026 odds files.")
    parser.add_argument("--input", default=str(DEFAULT_INPUT))
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--aliases", default=str(DEFAULT_ALIASES))
    parser.add_argument("--draft-matches", default=str(DEFAULT_DRAFT_MATCHES))
    parser.add_argument("--predictions", default=str(DEFAULT_PREDICTIONS))
    parser.add_argument("--report", default=str(DEFAULT_REPORT))
    parser.add_argument("--ev-threshold", type=float, default=0.03)
    parser.add_argument("--edge-threshold", type=float, default=0.02)
    parser.add_argument("--min-odds", type=float, default=1.60)
    parser.add_argument("--max-odds", type=float, default=5.00)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    input_path = _resolve(args.input)
    output_path = _resolve(args.output)
    aliases = load_team_aliases(_resolve(args.aliases))
    raw, warnings = load_worldcup_2026_local_outputs(input_path)
    if raw.empty:
        odds = empty_worldcup_odds_frame()
        warnings = _append_warning(
            warnings,
            {
                "warning": "no_worldcup_2026_local_odds_rows_detected",
                "detail": "Place local World Cup 2026 JSON/CSV/XLSX exports under the input directory.",
            },
        )
    else:
        raw = _force_worldcup_2026_defaults(raw)
        scoped, scope_warnings = filter_by_competition_scope(raw, scope="worldcup")
        warnings = _append_warnings(warnings, scope_warnings)
        draft_path = _resolve(args.draft_matches)
        if draft_path.exists() and not scoped.empty:
            draft = pd.read_csv(draft_path, low_memory=False)
            matched, _join_audit, _ambiguous, _unmatched = match_odds_to_draft_matches(
                scoped,
                draft,
                aliases=aliases,
                date_tolerance_hours=96,
            )
        else:
            matched = scoped
            warnings = _append_warning(
                warnings,
                {
                    "warning": "draft_matches_missing_current_odds_not_matched",
                    "path": str(draft_path),
                },
            )
        odds = canonicalize_worldcup_odds(matched, aliases=aliases)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    odds.to_csv(output_path, index=False, encoding="utf-8")
    warnings_path = output_path.with_name("worldcup_2026_current_odds_warnings.csv")
    warnings.to_csv(warnings_path, index=False, encoding="utf-8")

    predictions_path = _detect_predictions_path(_resolve(args.predictions))
    candidates = _candidate_rows(
        odds,
        predictions_path=predictions_path,
        ev_threshold=args.ev_threshold,
        edge_threshold=args.edge_threshold,
        min_odds=args.min_odds,
        max_odds=args.max_odds,
    )
    report = render_worldcup_2026_candidate_report(
        odds,
        candidates,
        warnings=warnings,
        predictions_path=predictions_path,
    )
    report_path = _resolve(args.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report, encoding="utf-8")
    print(f"written: {output_path} rows={len(odds)}")
    print(f"written: {warnings_path} rows={len(warnings)}")
    print(f"written: {report_path}")
    return 0


def load_worldcup_2026_local_outputs(path: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load local JSON/CSV/XLSX files from one World Cup 2026 directory."""

    adapter_calls = [
        load_local_csv_exports,
        load_local_xlsx_exports,
        load_theoddsapi_exports,
        load_sportmonks_exports,
        load_thestatsapi_exports,
    ]
    frames = []
    warnings = []
    for loader in adapter_calls:
        frame, warning_frame = loader(path, project_root=PROJECT_ROOT)
        if not frame.empty:
            frames.append(frame)
        if not warning_frame.empty:
            warnings.append(warning_frame)
    output = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    if not output.empty:
        output = output.drop_duplicates(
            subset=[
                column
                for column in (
                    "source",
                    "source_fixture_id",
                    "home_team_raw",
                    "away_team_raw",
                    "bookmaker",
                    "market",
                    "odds_home",
                    "odds_draw",
                    "odds_away",
                )
                if column in output.columns
            ],
            keep="first",
        )
    warning_output = pd.concat(warnings, ignore_index=True) if warnings else pd.DataFrame()
    return output, warning_output


def render_worldcup_2026_candidate_report(
    odds: pd.DataFrame,
    candidates: pd.DataFrame,
    *,
    warnings: pd.DataFrame,
    predictions_path: Path,
) -> str:
    """Render a conservative current-odds candidate report."""

    lines = [
        "# World Cup 2026 EV Candidates",
        "",
        "This is a paper-trading and disagreement report. Rows are candidates, not bets. No realized edge exists until there are final results, valid closing-line tracking, and sufficient historical validation.",
        "",
        "## Coverage",
        "",
        _kv_table(
            {
                "current_odds_rows": len(odds),
                "matched_candidate_rows": len(candidates),
                "predictions_file_exists": predictions_path.exists(),
                "warnings": len(warnings),
            }
        ),
        "",
        "## Missing For Real Edge Backtest",
        "",
    ]
    missing = []
    if odds.empty:
        missing.append("local World Cup 2026 odds files")
    if not predictions_path.exists():
        missing.append("v4.1 international prediction file")
    if candidates.empty:
        missing.append("joined model-vs-market candidate rows")
    missing.extend(
        [
            "future final results for settlement",
            "opening/current and closing odds tracked at distinct timestamps",
            "historical international odds sample for validation",
            "paper-trading log before any real-money interpretation",
        ]
    )
    lines.extend(f"- {item}" for item in missing)
    lines.extend(["", "## Candidate Rows", ""])
    if candidates.empty:
        lines.append("_No candidates available._")
    else:
        columns = [
            "match_date",
            "home_team",
            "away_team",
            "outcome",
            "bookmaker",
            "odds_taken",
            "model_prob",
            "market_prob_novig",
            "edge_prob",
            "ev",
        ]
        frame = candidates[candidates["candidate_flag"].astype(bool)].copy()
        if frame.empty:
            lines.append("_No rows cleared the configured EV and edge thresholds._")
        else:
            lines.append(_markdown_table(frame[columns].head(50).to_dict("records"), columns))
    lines.extend(
        [
            "",
            "## Language Guardrails",
            "",
            "- Use candidate, disagreement, model value estimate, and paper-trading candidate.",
            "- Do not call these bets.",
            "- Do not claim realized ROI or edge without results.",
            "- Requires CLV tracking and historical validation.",
        ]
    )
    return "\n".join(lines) + "\n"


def _candidate_rows(
    odds: pd.DataFrame,
    *,
    predictions_path: Path,
    ev_threshold: float,
    edge_threshold: float,
    min_odds: float,
    max_odds: float,
) -> pd.DataFrame:
    if odds.empty or not predictions_path.exists():
        return pd.DataFrame()
    predictions = pd.read_csv(predictions_path, low_memory=False)
    return build_worldcup_backtest_rows(
        predictions,
        odds,
        novig_method="shin",
        ev_threshold=ev_threshold,
        edge_threshold=edge_threshold,
        min_odds=min_odds,
        max_odds=max_odds,
        stake_mode="flat",
        flat_stake_amount=1.0,
        initial_bankroll=100.0,
        kelly_fraction=0.25,
        max_stake_pct=0.01,
    )


def _force_worldcup_2026_defaults(frame: pd.DataFrame) -> pd.DataFrame:
    output = frame.copy()
    if "competition" not in output.columns:
        output["competition"] = "FIFA World Cup 2026"
    else:
        output["competition"] = output["competition"].fillna("FIFA World Cup 2026")
        output.loc[output["competition"].astype(str).str.strip() == "", "competition"] = "FIFA World Cup 2026"
    output["competition_type"] = "fifa_world_cup"
    if "season" not in output.columns:
        output["season"] = "2026"
    else:
        output["season"] = output["season"].fillna("2026")
    return output


def _append_warning(frame: pd.DataFrame, warning: dict[str, Any]) -> pd.DataFrame:
    return _append_warnings(frame, [warning])


def _append_warnings(frame: pd.DataFrame, warnings: list[dict[str, Any]]) -> pd.DataFrame:
    if not warnings:
        return frame
    warning_frame = pd.DataFrame(warnings)
    if frame.empty:
        return warning_frame
    return pd.concat([frame, warning_frame], ignore_index=True)


def _detect_predictions_path(requested: Path) -> Path:
    if requested.exists():
        return requested
    if requested == DEFAULT_PREDICTIONS and FALLBACK_PREDICTIONS.exists():
        return FALLBACK_PREDICTIONS
    return requested


def _kv_table(values: dict[str, Any]) -> str:
    return _markdown_table(
        [{"metric": key, "value": value} for key, value in values.items()],
        ["metric", "value"],
    )


def _markdown_table(rows: list[dict[str, Any]], columns: list[str]) -> str:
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


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


if __name__ == "__main__":
    raise SystemExit(main())
