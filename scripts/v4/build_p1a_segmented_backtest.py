"""Build the requested segmented P1A 1X2 backtest report."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common import normalize_team, probability_metrics  # noqa: E402

PREDICTIONS_PATH = PROJECT_ROOT / "data" / "processed" / "v4_2" / "v4_2_predictions.csv"
GROUPS_PATH = PROJECT_ROOT / "data" / "external" / "fifa" / "world_cup_2026_groups_official.csv"
OUTPUT_PATH = PROJECT_ROOT / "data" / "processed" / "v4_2" / "p1a_segmented_backtest.csv"
REPORT_PATH = PROJECT_ROOT / "reports" / "p1a" / "p1a_segmented_backtest.md"
BASELINE = "baseline_v4_1_features"
CANDIDATE = "plus_decay_form"


def main() -> None:
    predictions = pd.read_csv(PREDICTIONS_PATH, low_memory=False)
    groups = pd.read_csv(GROUPS_PATH, low_memory=False) if GROUPS_PATH.exists() else pd.DataFrame()
    result = build_segmented_metrics(predictions, groups)
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(OUTPUT_PATH, index=False, encoding="utf-8")
    REPORT_PATH.write_text(render_report(result), encoding="utf-8")
    print(f"written: {OUTPUT_PATH.relative_to(PROJECT_ROOT).as_posix()} rows={len(result)}")
    print(f"written: {REPORT_PATH.relative_to(PROJECT_ROOT).as_posix()}")


def build_segmented_metrics(predictions: pd.DataFrame, groups: pd.DataFrame) -> pd.DataFrame:
    frame = predictions[(predictions["split"] == "test") & (predictions["model"].isin([BASELINE, CANDIDATE]))].copy()
    frame["match_date_parsed"] = pd.to_datetime(frame["match_date"], errors="coerce")
    frame["friendly_competitive"] = frame["match_importance"].map(lambda value: "friendly" if str(value) == "friendly" else "competitive")
    frame["venue_type"] = frame["neutral"].map(lambda value: "neutral" if _as_bool(value) else "non_neutral")
    frame["favorite_strength"] = pd.cut(
        pd.to_numeric(frame["elo_abs_gap"], errors="coerce").fillna(0.0),
        bins=[-1, 100, 200, float("inf")],
        labels=["even_under_100", "moderate_100_199", "strong_200_plus"],
    ).astype(str)
    frame["xg_segment"] = frame["has_xg"].map(lambda value: "both_have_xg" if _as_bool(value) else "without_bilateral_xg")
    frame["market_segment"] = frame["has_market"].map(lambda value: "both_have_market_context" if _as_bool(value) else "without_bilateral_market")
    frame["era"] = frame["match_date_parsed"].dt.year.map(lambda year: "2018-2022" if year <= 2022 else "2023-2026")
    confed = {}
    if not groups.empty:
        confed = {normalize_team(row["team_name"]): row["confederation"] for row in groups.to_dict("records")}
        aliases = {"south korea": "AFC", "korea republic": "AFC", "united states": "CONCACAF", "usa": "CONCACAF"}
        confed.update(aliases)
    frame["home_confederation"] = frame["home_team"].map(lambda value: confed.get(normalize_team(value), "not_in_wc2026_48"))
    frame["away_confederation"] = frame["away_team"].map(lambda value: confed.get(normalize_team(value), "not_in_wc2026_48"))
    frame["confederation_pair"] = frame.apply(
        lambda row: " vs ".join(sorted([str(row["home_confederation"]), str(row["away_confederation"])])), axis=1
    )

    dimensions = [
        ("match_type", "match_importance"),
        ("friendly_vs_competitive", "friendly_competitive"),
        ("neutrality", "venue_type"),
        ("favorite_strength", "favorite_strength"),
        ("xg_coverage", "xg_segment"),
        ("market_coverage", "market_segment"),
        ("coverage_tier", "coverage_tier"),
        ("era", "era"),
        ("home_confederation", "home_confederation"),
        ("away_confederation", "away_confederation"),
        ("confederation_pair", "confederation_pair"),
    ]
    rows: list[dict[str, Any]] = []
    for dimension, column in dimensions:
        for segment, segment_frame in frame.groupby(column, dropna=False):
            by_model = {model: group for model, group in segment_frame.groupby("model")}
            if BASELINE not in by_model or CANDIDATE not in by_model:
                continue
            baseline_metrics = probability_metrics(by_model[BASELINE].to_dict("records"))
            candidate_metrics = probability_metrics(by_model[CANDIDATE].to_dict("records"))
            rows.append(
                {
                    "dimension": dimension,
                    "segment": str(segment),
                    "matches": candidate_metrics["evaluated_matches"],
                    "baseline_log_loss": baseline_metrics["log_loss"],
                    "candidate_log_loss": candidate_metrics["log_loss"],
                    "delta_log_loss": round(candidate_metrics["log_loss"] - baseline_metrics["log_loss"], 6),
                    "baseline_brier": baseline_metrics["brier_score"],
                    "candidate_brier": candidate_metrics["brier_score"],
                    "delta_brier": round(candidate_metrics["brier_score"] - baseline_metrics["brier_score"], 6),
                    "baseline_ece": baseline_metrics["ece"],
                    "candidate_ece": candidate_metrics["ece"],
                    "delta_ece": round(candidate_metrics["ece"] - baseline_metrics["ece"], 6),
                    "baseline_accuracy": baseline_metrics["accuracy"],
                    "candidate_accuracy": candidate_metrics["accuracy"],
                    "delta_accuracy": round(candidate_metrics["accuracy"] - baseline_metrics["accuracy"], 6),
                    "baseline_draw_f1": baseline_metrics["draw_f1"],
                    "candidate_draw_f1": candidate_metrics["draw_f1"],
                    "delta_draw_f1": round(candidate_metrics["draw_f1"] - baseline_metrics["draw_f1"], 6),
                    "probabilistic_verdict": verdict(candidate_metrics, baseline_metrics),
                }
            )
    return pd.DataFrame(rows).sort_values(["dimension", "segment"]).reset_index(drop=True)


def verdict(candidate: dict[str, Any], baseline: dict[str, Any]) -> str:
    improvements = sum(candidate[key] < baseline[key] for key in ("log_loss", "brier_score", "ece"))
    if improvements == 3:
        return "improves_all"
    if improvements == 0:
        return "worsens_all"
    return "mixed"


def render_report(result: pd.DataFrame) -> str:
    reliable = result[result["matches"] >= 100]
    best = reliable.sort_values(["delta_log_loss", "delta_brier"]).head(8)
    worst = reliable.sort_values(["delta_log_loss", "delta_brier"], ascending=False).head(8)
    strong = result[(result["dimension"] == "coverage_tier") & (result["segment"] == "strong")]
    limited = result[(result["dimension"] == "coverage_tier") & (result["segment"] == "limited")]
    eras = result[result["dimension"] == "era"]
    lines = [
        "# P1A — backtest segmentado",
        "",
        f"Comparación en test común (`>=2018`) entre `{CANDIDATE}` y `{BASELINE}`. Deltas negativos de Log Loss/Brier/ECE favorecen al candidato. Segmentos con menos de 100 partidos se muestran en el CSV, pero no se usan para conclusiones fuertes.",
        "",
        "## Dónde mejora más",
        "",
        "| Dimensión | Segmento | N | Δ Log Loss | Δ Brier | Δ ECE | Δ Accuracy | Δ Draw F1 | Veredicto |",
        "|---|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    lines.extend(_table_rows(best))
    lines.extend(
        [
            "",
            "## Dónde empeora más",
            "",
            "| Dimensión | Segmento | N | Δ Log Loss | Δ Brier | Δ ECE | Δ Accuracy | Δ Draw F1 | Veredicto |",
            "|---|---|---:|---:|---:|---:|---:|---:|---|",
        ]
    )
    lines.extend(_table_rows(worst))
    lines.extend(["", "## Lectura de estabilidad y sesgo", ""])
    if not eras.empty:
        for row in eras.to_dict("records"):
            lines.append(f"- Era {row['segment']}: Δ Log Loss {row['delta_log_loss']:+.4f}, Δ Brier {row['delta_brier']:+.4f}, Δ ECE {row['delta_ece']:+.4f} (N={int(row['matches'])}).")
    if not strong.empty and not limited.empty:
        s = strong.iloc[0]
        l = limited.iloc[0]
        lines.append(f"- Coverage strong: Δ Log Loss {s.delta_log_loss:+.4f}; coverage limited: {l.delta_log_loss:+.4f}. La diferencia entre tiers se trata como señal de riesgo de sesgo, no como causalidad.")
    lines.extend(
        [
            "- Los segmentos xG/market describen cobertura; market no fue feature del modelo histórico y por tanto no puede causar directamente la mejora.",
            "- El candidato decay no mejora ECE global en test. La ganancia no es estable en las tres métricas probabilísticas, por lo que v4.1 debe mantenerse como default.",
            "- Confederación solo se asigna con el mapping de las 48 selecciones WC2026; partidos de otras selecciones quedan como `not_in_wc2026_48`.",
            "",
            "## Conclusión",
            "",
            "La forma con decay produce una mejora pequeña y repetible en Log Loss/Brier global, pero no una mejora calibrada universal. Es útil como candidato de investigación y para diseño de una siguiente ronda; no cumple el estándar de promoción P1A.",
        ]
    )
    return "\n".join(lines) + "\n"


def _table_rows(frame: pd.DataFrame) -> list[str]:
    return [
        f"| {row.dimension} | {row.segment} | {int(row.matches)} | {row.delta_log_loss:+.4f} | {row.delta_brier:+.4f} | {row.delta_ece:+.4f} | {row.delta_accuracy:+.4f} | {row.delta_draw_f1:+.4f} | {row.probabilistic_verdict} |"
        for row in frame.itertuples(index=False)
    ]


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().casefold() in {"true", "1", "yes"}


if __name__ == "__main__":
    main()
