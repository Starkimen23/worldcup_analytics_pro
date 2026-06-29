"""Build the World Cup / international market-edge report."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd
from pandas.errors import EmptyDataError

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


DEFAULT_BACKTEST_DIR = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_market_edge_v4_1"
)
DEFAULT_ODDS_DIR = PROJECT_ROOT / "data" / "processed" / "odds"
DEFAULT_REPORT = PROJECT_ROOT / "reports" / "worldcup_market_edge_v4_1_report.md"
DEFAULT_FIGURES = PROJECT_ROOT / "reports" / "figures" / "worldcup_market_edge_v4_1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build World Cup / international market-edge Markdown report."
    )
    parser.add_argument("--backtest-dir", default=str(DEFAULT_BACKTEST_DIR))
    parser.add_argument("--odds-dir", default=str(DEFAULT_ODDS_DIR))
    parser.add_argument("--output", default=str(DEFAULT_REPORT))
    parser.add_argument("--figures-dir", default=str(DEFAULT_FIGURES))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    backtest_dir = _resolve(args.backtest_dir)
    odds_dir = _resolve(args.odds_dir)
    summary = _read_json(backtest_dir / "summary.json")
    rows = _read_csv(backtest_dir / "worldcup_market_edge_backtest_rows.csv")
    audit = {
        "join": _read_csv(odds_dir / "worldcup_match_join_audit.csv"),
        "unmatched": _read_csv(odds_dir / "worldcup_unmatched_teams.csv"),
        "ambiguous": _read_csv(odds_dir / "worldcup_ambiguous_team_matches.csv"),
    }
    figures_dir = _resolve(args.figures_dir)
    figures_dir.mkdir(parents=True, exist_ok=True)
    figure_paths = build_figures(rows, figures_dir)
    report = render_worldcup_report(summary, rows, audit, figure_paths)
    output = _resolve(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(report, encoding="utf-8")
    print(f"written: {output}")
    return 0


def render_worldcup_report(
    summary: dict[str, Any],
    rows: pd.DataFrame,
    audit: dict[str, pd.DataFrame] | None = None,
    figure_paths: list[Path] | None = None,
) -> str:
    """Render the Markdown report."""

    audit = audit or {}
    figure_paths = figure_paths or []
    coverage = summary.get("coverage", {})
    betting = summary.get("betting_metrics", {})
    model = summary.get("model_metrics", {})
    conclusion = summary.get("conclusion") or "no data"
    lines = [
        "# World Cup / International Market Edge v4.1",
        "",
        "## Executive Summary",
        "",
        f"Conclusion: **{conclusion}**.",
        "",
        f"- Competition scope: `{summary.get('competition_scope')}`",
        f"- Market source: `{summary.get('market_source')}`",
        f"- No-vig method: `{summary.get('novig_method')}`",
        f"- diagnostic_only: `{summary.get('diagnostic_only')}`",
        f"- leakage_checks_passed: `{summary.get('leakage_checks_passed')}`",
        "",
        "This report is offline research. It does not call candidates bets, does not automate betting, and does not change `/predict/match`.",
        "",
        "## Data Sources Detected",
        "",
        _list_or_none(coverage.get("sources")),
        "",
        "## Coverage",
        "",
        _kv_table(
            {
                "odds_rows_selected": coverage.get("odds_rows_selected"),
                "prediction_matches": coverage.get("prediction_matches"),
                "joined_matches": coverage.get("joined_matches"),
                "joined_opportunities": coverage.get("joined_opportunities"),
                "ev_candidate_count": coverage.get("ev_candidate_count"),
                "unmatched_rows": _len(audit.get("unmatched")),
                "manual_review_rows": _manual_review_count(audit.get("join")),
                "ambiguous_rows": _len(audit.get("ambiguous")),
            }
        ),
        "",
        "## Coverage By Competition",
        "",
        _dict_table(summary.get("source_coverage_by_competition", {}), "competition"),
        "",
        "## Coverage By Bookmaker",
        "",
        _dict_table(summary.get("coverage_by_bookmaker", {}), "bookmaker"),
        "",
        "## Coverage By Market",
        "",
        _dict_table(summary.get("coverage_by_market", {}), "market"),
        "",
        "## Historical vs Future",
        "",
        _kv_table(
            {
                "results_available": summary.get("results_available"),
                "future_pre_match_only": summary.get("future_pre_match_only"),
                "diagnostic_only": summary.get("diagnostic_only"),
            }
        ),
        "",
        "## Leakage Checks",
        "",
    ]
    reasons = summary.get("diagnostic_only_reasons") or []
    if reasons:
        lines.extend(f"- {reason}" for reason in reasons)
    else:
        lines.append("- No additional warnings registered.")

    lines.extend(
        [
            "",
            "## Model Metrics",
            "",
            _kv_table(
                {
                    "number_of_matches": model.get("number_of_matches"),
                    "log_loss": model.get("log_loss"),
                    "brier_score": model.get("brier_score"),
                    "ranked_probability_score": model.get("ranked_probability_score"),
                    "ece": model.get("ece"),
                }
            ),
            "",
            "## Candidate Disagreement",
            "",
            _kv_table(
                {
                    "number_of_opportunities": betting.get("number_of_opportunities"),
                    "ev_candidate_count": betting.get("ev_candidate_count"),
                    "average_edge_prob": betting.get("average_edge_prob"),
                    "average_ev": betting.get("average_ev"),
                }
            ),
        ]
    )

    if summary.get("results_available"):
        lines.extend(
            [
                "",
                "## Realized Backtest",
                "",
                _kv_table(
                    {
                        "number_of_bets": betting.get("number_of_bets"),
                        "total_staked": betting.get("total_staked"),
                        "total_profit": betting.get("total_profit"),
                        "roi": betting.get("roi"),
                    }
                ),
            ]
        )
    else:
        lines.extend(
            [
                "",
                "## Realized Backtest",
                "",
                "No realized ROI is calculated because the joined odds do not include final results.",
            ]
        )

    if _has_valid_clv(rows):
        lines.extend(
            [
                "",
                "## CLV",
                "",
                _kv_table(
                    {
                        "average_clv_decimal": betting.get("average_clv_decimal"),
                        "valid_clv_rows": int((rows["clv_status"] == "valid").sum()),
                    }
                ),
            ]
        )
    else:
        lines.extend(
            [
                "",
                "## CLV",
                "",
                "CLV is not interpreted because valid opening/current vs closing separation was not available.",
            ]
        )

    lines.extend(
        [
            "",
            "## Figures",
            "",
        ]
    )
    if figure_paths:
        lines.extend(f"- `{path.relative_to(PROJECT_ROOT)}`" for path in figure_paths)
    else:
        lines.append("- No figures generated.")
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            "- `edge_prob` is model probability minus no-vig market probability.",
            "- `EV` is model-estimated expected value at the displayed decimal odds.",
            "- `CLV` is a process metric only when odds taken and closing odds are distinct timestamps.",
            "- `ROI` is shown only for historical rows with final results.",
            "- Current 2026 prices can produce candidates and disagreement, not realized edge.",
        ]
    )
    return "\n".join(lines) + "\n"


def build_figures(rows: pd.DataFrame, figures_dir: Path) -> list[Path]:
    """Build lightweight Plotly HTML figures when available."""

    if rows.empty:
        return []
    try:
        import plotly.express as px
    except Exception:
        return []
    paths: list[Path] = []
    candidate_mask = (
        rows["candidate_flag"].astype(bool)
        if "candidate_flag" in rows.columns
        else pd.Series([False] * len(rows), index=rows.index)
    )
    candidates = rows[candidate_mask]
    if not candidates.empty:
        path = figures_dir / "ev_candidates.html"
        px.scatter(
            candidates,
            x="edge_prob",
            y="ev",
            color="outcome",
            hover_data=["home_team", "away_team", "bookmaker"],
            title="World Cup / international EV candidates",
        ).write_html(path)
        paths.append(path)
    valid_clv = rows[rows["clv_status"] == "valid"] if "clv_status" in rows.columns else pd.DataFrame()
    if not valid_clv.empty:
        path = figures_dir / "clv_distribution.html"
        px.histogram(valid_clv, x="clv_decimal", title="Valid CLV distribution").write_html(path)
        paths.append(path)
    return paths


def _kv_table(values: dict[str, Any]) -> str:
    return _markdown_table(
        [{"metric": key, "value": value} for key, value in values.items()],
        ["metric", "value"],
    )


def _dict_table(values: dict[str, Any], key_name: str) -> str:
    if not values:
        return "_No rows._"
    return _markdown_table(
        [{key_name: key, "rows": value} for key, value in values.items()],
        [key_name, "rows"],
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
            + " | ".join(_escape_markdown(row.get(column)) for column in columns)
            + " |"
        )
    return "\n".join([header, separator, *body])


def _escape_markdown(value: Any) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return str(value).replace("|", "\\|").replace("\n", " ")


def _list_or_none(values: Any) -> str:
    if not values:
        return "- No source rows detected."
    return "\n".join(f"- `{value}`" for value in values)


def _has_valid_clv(rows: pd.DataFrame) -> bool:
    return not rows.empty and "clv_status" in rows.columns and bool((rows["clv_status"] == "valid").any())


def _manual_review_count(frame: pd.DataFrame | None) -> int:
    if frame is None or frame.empty or "needs_manual_review" not in frame.columns:
        return 0
    return int(frame["needs_manual_review"].astype(str).str.casefold().isin({"1", "true"}).sum())


def _len(frame: pd.DataFrame | None) -> int:
    return 0 if frame is None else int(len(frame))


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"conclusion": "no data", "diagnostic_only": True}
    return json.loads(path.read_text(encoding="utf-8"))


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
