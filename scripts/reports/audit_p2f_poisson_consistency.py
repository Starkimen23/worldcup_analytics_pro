"""Audit consistency between served P2F decisions and Poisson v3.1 scorelines."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

P2F_DECISIONS_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "predictions"
    / "v4_1_elo_conditional_threshold_decisions_worldcup_odds_fixtures_asof.csv"
)
POISSON_FIXTURES_PATH = (
    PROJECT_ROOT / "data" / "processed" / "predictions" / "poisson_v31_auxiliary_worldcup_odds_fixtures_asof.csv"
)
V4_PREDICTIONS_PATH = (
    PROJECT_ROOT / "data" / "processed" / "v4" / "diagnostics" / "v4_1_weighted_softmax_predictions.csv"
)
FEATURE_STORE_PATH = PROJECT_ROOT / "data" / "processed" / "v4" / "match_feature_store_asof.csv"
POISSON_HISTORICAL_PATH = PROJECT_ROOT / "data" / "processed" / "diagnostics" / "poisson_v31_goal_distribution_predictions.csv"
CURRENT_OUTPUT = (
    PROJECT_ROOT / "data" / "processed" / "predictions" / "p2f_poisson_consistency_worldcup_odds_fixtures_asof.csv"
)
HISTORICAL_OUTPUT = PROJECT_ROOT / "data" / "processed" / "diagnostics" / "p2f_poisson_consistency_historical.csv"
SUMMARY_OUTPUT = PROJECT_ROOT / "data" / "processed" / "diagnostics" / "p2f_poisson_consistency_summary.json"
REPORT_OUTPUT = PROJECT_ROOT / "reports" / "p2f_poisson_consistency_report.md"

LABELS = ["home_win", "draw", "away_win"]
P2F_CLOSE_DRAW_THRESHOLD = 0.325
P2F_MEDIUM_DRAW_THRESHOLD = 0.375


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit P2F vs Poisson v3.1 consistency.")
    parser.add_argument("--p2f-decisions", default=str(P2F_DECISIONS_PATH))
    parser.add_argument("--poisson-fixtures", default=str(POISSON_FIXTURES_PATH))
    parser.add_argument("--v4-predictions", default=str(V4_PREDICTIONS_PATH))
    parser.add_argument("--feature-store", default=str(FEATURE_STORE_PATH))
    parser.add_argument("--poisson-historical", default=str(POISSON_HISTORICAL_PATH))
    parser.add_argument("--current-output", default=str(CURRENT_OUTPUT))
    parser.add_argument("--historical-output", default=str(HISTORICAL_OUTPUT))
    parser.add_argument("--summary-output", default=str(SUMMARY_OUTPUT))
    parser.add_argument("--report-output", default=str(REPORT_OUTPUT))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    current = build_current_consistency(
        _read_csv(_resolve(args.p2f_decisions)),
        _read_csv(_resolve(args.poisson_fixtures)),
    )
    historical = build_historical_consistency(
        _read_csv(_resolve(args.v4_predictions)),
        _read_csv(_resolve(args.feature_store)),
        _read_csv(_resolve(args.poisson_historical)),
    )
    summary = build_summary(current, historical)
    report = render_report(summary, current, historical)
    write_outputs(
        current=current,
        historical=historical,
        summary=summary,
        report=report,
        current_output=_resolve(args.current_output),
        historical_output=_resolve(args.historical_output),
        summary_output=_resolve(args.summary_output),
        report_output=_resolve(args.report_output),
    )

    print(f"current_fixtures={summary['current']['rows']}")
    print(f"current_p2f_draw_top_non_draw={summary['current']['p2f_draw_top_score_non_draw']}")
    print(f"historical_rows={summary['historical']['rows']}")
    print(f"historical_p2f_draw_top_non_draw={summary['historical']['p2f_draw_top_score_non_draw']}")
    print("production_change_recommended=false")
    return 0


def build_current_consistency(p2f: pd.DataFrame, poisson: pd.DataFrame) -> pd.DataFrame:
    if p2f.empty or poisson.empty:
        return current_columns()
    p2f_cols = [
        "research_fixture_id",
        "match_date",
        "home_team",
        "away_team",
        "elo_segment",
        "p_home_model",
        "p_draw_model",
        "p_away_model",
        "argmax_decision",
        "elo_conditional_decision",
        "decision_policy_version",
    ]
    poisson_cols = [
        "research_fixture_id",
        "expected_goals_home",
        "expected_goals_away",
        "total_expected_goals",
        "prob_home_win_poisson",
        "prob_draw_poisson",
        "prob_away_win_poisson",
        "most_likely_score",
        "top_scoreline_probability",
        "top_scorelines_json",
        "model_version",
    ]
    frame = p2f[p2f_cols].merge(
        poisson[poisson_cols],
        on="research_fixture_id",
        how="left",
        suffixes=("", "_poisson"),
    )
    frame["p2f_decision"] = frame["elo_conditional_decision"]
    frame["top_scoreline_result"] = frame["most_likely_score"].map(scoreline_result)
    frame["poisson_bucket_decision"] = [
        label_from_probs(home, draw, away)
        for home, draw, away in zip(
            frame["prob_home_win_poisson"],
            frame["prob_draw_poisson"],
            frame["prob_away_win_poisson"],
        )
    ]
    frame["consistency_issue"] = [consistency_issue(row) for row in frame.to_dict("records")]
    frame["ui_note"] = [ui_note(row) for row in frame.to_dict("records")]
    return frame.reindex(columns=current_columns().columns)


def build_historical_consistency(v4: pd.DataFrame, features: pd.DataFrame, poisson: pd.DataFrame) -> pd.DataFrame:
    if v4.empty or features.empty or poisson.empty:
        return historical_columns()
    feature_cols = ["match_date", "home_team", "away_team", "result", "elo_diff_pre"]
    joined = v4.merge(
        features[feature_cols],
        left_on=["match_date", "home_team", "away_team", "actual_result"],
        right_on=["match_date", "home_team", "away_team", "result"],
        how="left",
    )
    joined = joined.dropna(subset=["elo_diff_pre"]).copy()
    joined["elo_diff_abs"] = pd.to_numeric(joined["elo_diff_pre"], errors="coerce").abs()
    joined["p2f_decision"] = [
        p2f_decision(home, draw, away, elo_abs)
        for home, draw, away, elo_abs in zip(
            joined["prob_home_win"],
            joined["prob_draw"],
            joined["prob_away_win"],
            joined["elo_diff_abs"],
        )
    ]
    joined["argmax_decision"] = [
        label_from_probs(home, draw, away)
        for home, draw, away in zip(joined["prob_home_win"], joined["prob_draw"], joined["prob_away_win"])
    ]
    poisson_eval = poisson[poisson["status"].eq("evaluated")].copy()
    poisson_eval = poisson_eval.rename(
        columns={
            "prob_home_win": "prob_home_win_poisson",
            "prob_draw": "prob_draw_poisson",
            "prob_away_win": "prob_away_win_poisson",
        }
    )
    frame = joined.merge(
        poisson_eval[
            [
                "match_date",
                "home_team",
                "away_team",
                "actual_result",
                "lambda_home",
                "lambda_away",
                "lambda_total",
                "prob_home_win_poisson",
                "prob_draw_poisson",
                "prob_away_win_poisson",
                "most_likely_score",
                "top_scoreline_probability",
            ]
        ],
        on=["match_date", "home_team", "away_team", "actual_result"],
        how="inner",
    )
    frame["top_scoreline_result"] = frame["most_likely_score"].map(scoreline_result)
    frame["poisson_bucket_decision"] = [
        label_from_probs(home, draw, away)
        for home, draw, away in zip(
            frame["prob_home_win_poisson"],
            frame["prob_draw_poisson"],
            frame["prob_away_win_poisson"],
        )
    ]
    frame["consistency_issue"] = [consistency_issue(row) for row in frame.to_dict("records")]
    frame["ui_note"] = [ui_note(row) for row in frame.to_dict("records")]
    output = frame.rename(
        columns={
            "prob_home_win": "p_home_model",
            "prob_draw": "p_draw_model",
            "prob_away_win": "p_away_model",
        }
    )
    return output.reindex(columns=historical_columns().columns)


def p2f_decision(p_home: Any, p_draw: Any, p_away: Any, elo_abs: Any) -> str | None:
    probs = [to_float(p_home), to_float(p_draw), to_float(p_away)]
    if any(value is None for value in probs):
        return None
    elo_value = to_float(elo_abs)
    if elo_value is None:
        return LABELS[int(np.argmax(probs))]
    if elo_value < 50.0:
        draw_threshold = P2F_CLOSE_DRAW_THRESHOLD
    elif elo_value < 150.0:
        draw_threshold = P2F_MEDIUM_DRAW_THRESHOLD
    else:
        return LABELS[int(np.argmax(probs))]
    if float(probs[1]) >= draw_threshold:
        return "draw"
    return "home_win" if float(probs[0]) >= float(probs[2]) else "away_win"


def scoreline_result(scoreline: Any) -> str | None:
    if scoreline is None or pd.isna(scoreline):
        return None
    parts = str(scoreline).split("-")
    if len(parts) != 2:
        return None
    try:
        home = int(parts[0])
        away = int(parts[1])
    except ValueError:
        return None
    if home > away:
        return "home_win"
    if away > home:
        return "away_win"
    return "draw"


def label_from_probs(p_home: Any, p_draw: Any, p_away: Any) -> str | None:
    probs = [to_float(p_home), to_float(p_draw), to_float(p_away)]
    if any(value is None for value in probs):
        return None
    return LABELS[int(np.argmax(probs))]


def consistency_issue(row: dict[str, Any]) -> str:
    p2f = row.get("p2f_decision")
    top = row.get("top_scoreline_result")
    poisson = row.get("poisson_bucket_decision")
    if p2f == "draw" and top in {"home_win", "away_win"}:
        return "p2f_draw_top_score_non_draw"
    if p2f in {"home_win", "away_win"} and poisson == "draw":
        return "p2f_non_draw_poisson_bucket_draw"
    if p2f == "draw" and poisson in {"home_win", "away_win"}:
        return "p2f_draw_poisson_bucket_non_draw"
    if p2f in {"home_win", "away_win"} and top == "draw":
        return "p2f_non_draw_top_score_draw"
    return "aligned_or_explainable"


def ui_note(row: dict[str, Any]) -> str:
    issue = row.get("consistency_issue")
    if issue == "p2f_draw_top_score_non_draw":
        return (
            "Partido cerrado: la decision ajustada 1X2 favorece empate, "
            "aunque el marcador individual mas probable del auxiliar Poisson no es empate."
        )
    if issue == "p2f_non_draw_poisson_bucket_draw":
        return (
            "Revision: la decision 1X2 favorece un ganador, pero la masa agregada Poisson favorece empate."
        )
    if issue == "p2f_draw_poisson_bucket_non_draw":
        return (
            "Separacion esperada: P2F recomienda empate; la distribucion agregada de goles inclina home/away."
        )
    if issue == "p2f_non_draw_top_score_draw":
        return (
            "Separacion esperada: la decision 1X2 favorece ganador; el marcador individual mas probable es empate."
        )
    return "Sin inconsistencia material entre decision servida y auxiliar de goles."


def build_summary(current: pd.DataFrame, historical: pd.DataFrame) -> dict[str, Any]:
    return {
        "decision": {
            "p2f_production_for_served_1x2_decision": True,
            "poisson_v31_current_production_auxiliary": True,
            "lambda_scale_candidate": "research_only",
            "dixon_coles_candidate": "rejected_for_now",
            "production_change_recommended": False,
            "simulation_uses_p2f": False,
            "odds_benchmark_uses_p2f": False,
        },
        "current": summarize_scope(current),
        "historical": summarize_scope(historical),
    }


def summarize_scope(frame: pd.DataFrame) -> dict[str, Any]:
    if frame.empty:
        return {
            "rows": 0,
            "p2f_draw_top_score_non_draw": 0,
            "p2f_non_draw_poisson_bucket_draw": 0,
            "p2f_draw_poisson_bucket_non_draw": 0,
            "p2f_non_draw_top_score_draw": 0,
            "issue_rate": 0.0,
        }
    counts = frame["consistency_issue"].value_counts().to_dict()
    material = int(
        counts.get("p2f_draw_top_score_non_draw", 0)
        + counts.get("p2f_non_draw_poisson_bucket_draw", 0)
    )
    return {
        "rows": int(len(frame)),
        "p2f_draw_decisions": int(frame["p2f_decision"].eq("draw").sum()),
        "poisson_top_draw_scorelines": int(frame["top_scoreline_result"].eq("draw").sum()),
        "poisson_bucket_draw_decisions": int(frame["poisson_bucket_decision"].eq("draw").sum()),
        "p2f_draw_top_score_non_draw": int(counts.get("p2f_draw_top_score_non_draw", 0)),
        "p2f_non_draw_poisson_bucket_draw": int(counts.get("p2f_non_draw_poisson_bucket_draw", 0)),
        "p2f_draw_poisson_bucket_non_draw": int(counts.get("p2f_draw_poisson_bucket_non_draw", 0)),
        "p2f_non_draw_top_score_draw": int(counts.get("p2f_non_draw_top_score_draw", 0)),
        "aligned_or_explainable": int(counts.get("aligned_or_explainable", 0)),
        "material_issue_rate": round(material / len(frame), 6),
    }


def render_report(summary: dict[str, Any], current: pd.DataFrame, historical: pd.DataFrame) -> str:
    current_issues = current[current["consistency_issue"].ne("aligned_or_explainable")].copy()
    historical_issues = historical[historical["consistency_issue"].ne("aligned_or_explainable")].copy().head(30)
    lines = [
        "# P2F vs Poisson v3.1 Consistency Audit",
        "",
        "## Decision",
        "",
        md_table(
            ["item", "status"],
            [
                ["P2F served 1X2 decision", "production"],
                ["v4.1 probabilities", "probabilistic benchmark source"],
                ["Poisson v3.1", "scoreline auxiliary production"],
                ["P2F in tournament simulation", "disabled"],
                ["lambda_scale/Dixon-Coles candidate", "research_only"],
                ["production_change_recommended", False],
            ],
        ),
        "",
        "## Summary",
        "",
        md_table(
            ["scope", "rows", "p2f_draws", "top_score_draws", "poisson_bucket_draws", "draw_decision_top_non_draw", "non_draw_decision_poisson_draw", "material_issue_rate"],
            [
                summary_row("current", summary["current"]),
                summary_row("historical_overlap", summary["historical"]),
            ],
        ),
        "",
        "## Current Fixture Issues",
        "",
        md_table(
            [
                "match_date",
                "home_team",
                "away_team",
                "p2f_decision",
                "most_likely_score",
                "top_scoreline_result",
                "poisson_bucket_decision",
                "consistency_issue",
                "ui_note",
            ],
            frame_rows(
                current_issues,
                [
                    "match_date",
                    "home_team",
                    "away_team",
                    "p2f_decision",
                    "most_likely_score",
                    "top_scoreline_result",
                    "poisson_bucket_decision",
                    "consistency_issue",
                    "ui_note",
                ],
            ),
        ),
        "",
        "## Historical Overlap Examples",
        "",
        md_table(
            [
                "match_date",
                "home_team",
                "away_team",
                "actual_result",
                "p2f_decision",
                "most_likely_score",
                "top_scoreline_result",
                "poisson_bucket_decision",
                "consistency_issue",
            ],
            frame_rows(
                historical_issues,
                [
                    "match_date",
                    "home_team",
                    "away_team",
                    "actual_result",
                    "p2f_decision",
                    "most_likely_score",
                    "top_scoreline_result",
                    "poisson_bucket_decision",
                    "consistency_issue",
                ],
            ),
        ),
        "",
        "## Interpretation",
        "",
        "- This report is explanatory only; it does not alter probabilities, scorelines, simulations or odds benchmarks.",
        "- A non-draw top scoreline with a P2F draw decision is not automatically wrong because 1X2 classes aggregate many scorelines.",
        "- UI should name the layers separately: served 1X2 decision, v4.1 probabilities, and Poisson auxiliary scorelines.",
    ]
    return "\n".join(lines) + "\n"


def summary_row(scope: str, data: dict[str, Any]) -> list[Any]:
    return [
        scope,
        data.get("rows", 0),
        data.get("p2f_draw_decisions", 0),
        data.get("poisson_top_draw_scorelines", 0),
        data.get("poisson_bucket_draw_decisions", 0),
        data.get("p2f_draw_top_score_non_draw", 0),
        data.get("p2f_non_draw_poisson_bucket_draw", 0),
        data.get("material_issue_rate", 0.0),
    ]


def write_outputs(
    *,
    current: pd.DataFrame,
    historical: pd.DataFrame,
    summary: dict[str, Any],
    report: str,
    current_output: Path,
    historical_output: Path,
    summary_output: Path,
    report_output: Path,
) -> None:
    for path in (current_output, historical_output, summary_output, report_output):
        path.parent.mkdir(parents=True, exist_ok=True)
    current.to_csv(current_output, index=False, encoding="utf-8")
    historical.to_csv(historical_output, index=False, encoding="utf-8")
    summary_output.write_text(json.dumps(summary, indent=2, ensure_ascii=True), encoding="utf-8")
    report_output.write_text(report, encoding="utf-8")


def current_columns() -> pd.DataFrame:
    return pd.DataFrame(
        columns=[
            "research_fixture_id",
            "match_date",
            "home_team",
            "away_team",
            "elo_segment",
            "p_home_model",
            "p_draw_model",
            "p_away_model",
            "argmax_decision",
            "p2f_decision",
            "decision_policy_version",
            "expected_goals_home",
            "expected_goals_away",
            "total_expected_goals",
            "prob_home_win_poisson",
            "prob_draw_poisson",
            "prob_away_win_poisson",
            "poisson_bucket_decision",
            "most_likely_score",
            "top_scoreline_result",
            "top_scoreline_probability",
            "consistency_issue",
            "ui_note",
        ]
    )


def historical_columns() -> pd.DataFrame:
    return pd.DataFrame(
        columns=[
            "match_date",
            "home_team",
            "away_team",
            "actual_result",
            "elo_diff_abs",
            "p_home_model",
            "p_draw_model",
            "p_away_model",
            "argmax_decision",
            "p2f_decision",
            "lambda_home",
            "lambda_away",
            "lambda_total",
            "prob_home_win_poisson",
            "prob_draw_poisson",
            "prob_away_win_poisson",
            "poisson_bucket_decision",
            "most_likely_score",
            "top_scoreline_result",
            "top_scoreline_probability",
            "consistency_issue",
            "ui_note",
        ]
    )


def md_table(columns: list[str], rows: list[list[Any]] | list[dict[str, Any]]) -> str:
    lines = [
        "| " + " | ".join(columns) + " |",
        "| " + " | ".join(["---"] * len(columns)) + " |",
    ]
    for row in rows:
        values = [row.get(column) for column in columns] if isinstance(row, dict) else row
        lines.append("| " + " | ".join(format_cell(value) for value in values) + " |")
    return "\n".join(lines)


def frame_rows(frame: pd.DataFrame, columns: list[str]) -> list[dict[str, Any]]:
    if frame.empty:
        return []
    return [{column: row.get(column) for column in columns} for row in frame[columns].to_dict("records")]


def format_cell(value: Any) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    if isinstance(value, float):
        return f"{value:.6g}"
    return str(value).replace("|", "\\|")


def to_float(value: Any) -> float | None:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(parsed):
        return None
    return parsed


def _read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, encoding="utf-8", low_memory=False)


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


if __name__ == "__main__":
    raise SystemExit(main())
