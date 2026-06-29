"""Build Markdown and Plotly reports for the v4.1 market-edge backtest."""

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


DEFAULT_BACKTEST_DIR = PROJECT_ROOT / "data" / "processed" / "backtests" / "market_edge_v4_1"
DEFAULT_REPORT = PROJECT_ROOT / "reports" / "market_edge_v4_1_report.md"
DEFAULT_FIGURES = PROJECT_ROOT / "reports" / "figures" / "market_edge_v4_1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build market-edge Markdown report.")
    parser.add_argument("--backtest-dir", default=str(DEFAULT_BACKTEST_DIR))
    parser.add_argument("--output", default=str(DEFAULT_REPORT))
    parser.add_argument("--figures-dir", default=str(DEFAULT_FIGURES))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    backtest_dir = _resolve(args.backtest_dir)
    summary = _read_json(backtest_dir / "summary.json")
    rows = _read_csv(backtest_dir / "market_edge_backtest_rows.csv")
    segments = _read_csv(backtest_dir / "segment_metrics.csv")
    equity = _read_csv(backtest_dir / "equity_curve.csv")
    figures_dir = _resolve(args.figures_dir)
    figures_dir.mkdir(parents=True, exist_ok=True)
    figure_paths = build_figures(rows, equity, segments, figures_dir)
    report = render_report(summary, rows, segments, figure_paths)
    output = _resolve(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(report, encoding="utf-8")
    print(f"written: {output}")
    return 0


def render_report(
    summary: dict[str, Any],
    rows: pd.DataFrame,
    segments: pd.DataFrame,
    figure_paths: list[Path],
) -> str:
    """Render the Markdown report."""
    betting = summary.get("betting_metrics", {})
    model = summary.get("model_metrics", {})
    coverage = summary.get("coverage", {})
    conclusion = betting.get("signal_conclusion", "muestra insuficiente")
    lines = [
        "# Market Edge Backtest v4.1",
        "",
        "## Resumen ejecutivo",
        "",
        f"Conclusión: **{conclusion}**.",
        "",
        f"- Modelo: `{summary.get('model_version')}`",
        f"- Split: `{summary.get('split')}`",
        f"- Fuente de mercado: `{summary.get('market_source')}`",
        f"- Método no-vig: `{summary.get('novig_method')}`",
        f"- diagnostic_only: `{summary.get('diagnostic_only')}`",
        f"- leakage_checks_passed: `{summary.get('leakage_checks_passed')}`",
        "",
        "Este reporte es offline/research. No automatiza apuestas, no usa dinero real y no cambia `/predict/match`.",
        "",
        "## Cobertura",
        "",
        _kv_table(
            {
                "prediction_matches": coverage.get("prediction_matches"),
                "odds_rows_selected": coverage.get("odds_rows_selected"),
                "joined_matches": coverage.get("joined_matches"),
                "joined_opportunities": coverage.get("joined_opportunities"),
                "matches_without_selected_odds": coverage.get("matches_without_selected_odds"),
            }
        ),
        "",
        "## Métricas globales de value",
        "",
        _kv_table(
            {
                "number_of_opportunities": betting.get("number_of_opportunities"),
                "number_of_bets": betting.get("number_of_bets"),
                "hit_rate": betting.get("hit_rate"),
                "average_edge_prob": betting.get("average_edge_prob"),
                "average_ev": betting.get("average_ev"),
                "average_ev_bets": betting.get("average_ev_bets"),
                "total_staked": betting.get("total_staked"),
                "total_profit": betting.get("total_profit"),
                "roi": betting.get("roi"),
                "yield": betting.get("yield"),
                "max_drawdown": betting.get("max_drawdown"),
            }
        ),
        "",
        "## CLV",
        "",
        _kv_table(
            {
                "average_clv_decimal": betting.get("average_clv_decimal"),
                "average_clv_log": betting.get("average_clv_log"),
                "percent_positive_clv": betting.get("percent_positive_clv"),
                "closing_line_value_t_stat": betting.get("closing_line_value_t_stat"),
            }
        ),
        "",
        "Si `diagnostic_only=true`, CLV puede ser `NA` porque la misma línea de cierre fue usada como odds_taken.",
        "",
        "## Métricas predictivas",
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
        "Log Loss/Brier/ECE miden calidad probabilística; no prueban edge económico por sí solos.",
        "",
        "## Segmentos",
        "",
        _segments_table(segments),
        "",
        "## Advertencias de leakage",
        "",
    ]
    reasons = summary.get("reasons") or []
    if reasons:
        lines.extend(f"- {reason}" for reason in reasons)
    else:
        lines.append("- Sin advertencias adicionales registradas.")
    lines.extend(
        [
            "",
            "## Figuras",
            "",
        ]
    )
    if figure_paths:
        lines.extend(f"- `{path.relative_to(PROJECT_ROOT)}`" for path in figure_paths)
    else:
        lines.append("- No se generaron figuras porque no había datos suficientes o Plotly no estaba disponible.")
    lines.extend(
        [
            "",
            "## Próximos pasos",
            "",
            "- P2B: calibración por segmento.",
            "- P2C: challenger XGBoost/LightGBM.",
            "- P2D: modelo Dixon-Coles.",
            "- P2E: KAN goal model.",
            "- P2F: stacking final.",
            "- P2G: paper trading dashboard.",
        ]
    )
    return "\n".join(lines) + "\n"


def build_figures(
    rows: pd.DataFrame,
    equity: pd.DataFrame,
    segments: pd.DataFrame,
    figures_dir: Path,
) -> list[Path]:
    """Build Plotly HTML figures when possible."""
    try:
        import plotly.express as px
    except Exception:
        return []
    paths: list[Path] = []
    if not equity.empty:
        path = figures_dir / "equity_curve.html"
        px.line(equity, x="bet_number", y="cumulative_profit", title="Equity curve").write_html(path)
        paths.append(path)
        path = figures_dir / "drawdown_curve.html"
        px.line(equity, x="bet_number", y="drawdown", title="Drawdown curve").write_html(path)
        paths.append(path)
    bets = rows[rows.get("bet_flag", False).astype(bool)] if not rows.empty else pd.DataFrame()
    if not bets.empty and "clv_decimal" in bets.columns:
        clean = bets.dropna(subset=["clv_decimal"])
        if not clean.empty:
            path = figures_dir / "clv_distribution.html"
            px.histogram(clean, x="clv_decimal", title="CLV distribution").write_html(path)
            paths.append(path)
    if not segments.empty and "roi" in segments.columns:
        clean_segments = segments.dropna(subset=["roi"]).copy()
        if not clean_segments.empty:
            path = figures_dir / "roi_by_segment.html"
            px.bar(
                clean_segments.head(60),
                x="segment",
                y="roi",
                color="segment_type",
                title="ROI by segment",
            ).write_html(path)
            paths.append(path)
    if not rows.empty:
        path = figures_dir / "edge_vs_profit.html"
        px.scatter(
            rows,
            x="edge_prob",
            y="profit",
            color="outcome",
            title="Edge vs realized profit",
        ).write_html(path)
        paths.append(path)
    return paths


def _segments_table(segments: pd.DataFrame) -> str:
    if segments.empty:
        return "_No segment rows._"
    columns = [
        "segment_type",
        "segment",
        "number_of_opportunities",
        "number_of_bets",
        "roi",
        "average_clv_decimal",
        "sample_warning",
    ]
    frame = segments[[column for column in columns if column in segments.columns]].head(40)
    return _markdown_table(frame.to_dict("records"), list(frame.columns))


def _kv_table(values: dict[str, Any]) -> str:
    rows = [{"metric": key, "value": value} for key, value in values.items()]
    return _markdown_table(rows, ["metric", "value"])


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


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(path)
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
