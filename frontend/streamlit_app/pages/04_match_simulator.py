"""Monte Carlo match simulator page."""

from __future__ import annotations

from pathlib import Path
import sys

import pandas as pd
import streamlit as st

STREAMLIT_APP_DIR = Path(__file__).resolve().parents[1]
if str(STREAMLIT_APP_DIR) not in sys.path:
    sys.path.insert(0, str(STREAMLIT_APP_DIR))

from api_client import ApiClientError, simulate_match
from access import can_access, normalize_plan
from downloads import dataframe_csv_bytes, dict_json_bytes, metrics_dataframe
from ui.charts import probability_bar_chart
from ui.components import (
    disclaimer_box,
    info_callout,
    locked_feature_card,
    metric_card,
    plan_badge,
    probability_cards,
    probability_table,
    pro_badge,
    section_header,
    upgrade_callout,
)
from ui.layout import configure_page, render_page_header, render_sidebar


configure_page()
render_sidebar()
render_page_header("Simulador de Partido", "Simulación Monte Carlo para un partido individual.")
pro_badge("Simulación Monte Carlo")
current_plan = normalize_plan(st.session_state.get("current_plan"))
plan_badge(current_plan)
info_callout(
    "Análisis responsable",
    "Las simulaciones son estimaciones probabilísticas, no garantías ni recomendación de apuestas.",
    kind="warning",
)

if not can_access("match_simulation", current_plan):
    locked_feature_card("Simulador de Partido", required_plan="Pro")
    st.stop()

col_a, col_b = st.columns(2)
team_a = col_a.text_input("Selección A", value="Brazil")
team_b = col_b.text_input("Selección B", value="Germany")
n_simulations = st.slider("Simulaciones", min_value=100, max_value=10000, value=1000, step=100)
random_seed = st.number_input("Semilla aleatoria", min_value=0, value=42, step=1)
model_version = st.selectbox(
    "Versión de modelo",
    ["ensemble_v3", "fifa_weighted_v2", "baseline_v1"],
    index=0,
    format_func=lambda value: {
        "ensemble_v3": "ensemble_v3 - Ensemble profesional FIFA + Elo + historico",
        "fifa_weighted_v2": "fifa_weighted_v2 - Forecast de forma actual",
        "baseline_v1": "baseline_v1 - Benchmark histórico",
    }[value],
    help=(
        "ensemble_v3 combina FIFA, Elo interno y ratings historicos. "
        "fifa_weighted_v2 usa puntos FIFA mas ratings historicos. baseline_v1 usa ratings internos historicos."
    ),
)
info_callout(
    "Versión de modelo",
    "ensemble_v3 es el modelo premium recomendado; fifa_weighted_v2 queda como modelo estable y baseline_v1 como benchmark historico.",
    kind="info",
)

if st.button("Simular partido", type="primary"):
    try:
        response = simulate_match(
            team_a=team_a,
            team_b=team_b,
            n_simulations=n_simulations,
            random_seed=int(random_seed),
            model_version=model_version,
        )
    except ApiClientError as exc:
        st.error(str(exc))
        st.stop()

    summary = response.get("summary", response)
    section_header("Probabilidades de Simulación")
    probability_cards(
        team_a,
        team_b,
        summary.get("prob_team_a_win"),
        summary.get("prob_draw"),
        summary.get("prob_team_b_win"),
    )
    probability_table({"team_a": team_a, "team_b": team_b, **summary})
    st.plotly_chart(
        probability_bar_chart(
            team_a,
            team_b,
            summary.get("prob_team_a_win"),
            summary.get("prob_draw"),
            summary.get("prob_team_b_win"),
        ),
        use_container_width=True,
    )

    section_header("Resumen de Totales", "Derivado de la distribución de marcadores simulados.")
    c1, c2, c3 = st.columns(3)
    with c1:
        metric_card("Over 2.5", f"{summary.get('prob_over_2_5', 0):.1%}")
    with c2:
        metric_card("Under 2.5", f"{summary.get('prob_under_2_5', 0):.1%}")
    with c3:
        metric_card("Ambos anotan", f"{summary.get('prob_both_teams_score', 0):.1%}")

    c4, c5, c6 = st.columns(3)
    with c4:
        metric_card(f"Goles prom. {team_a}", str(summary.get("avg_goals_team_a_simulated")))
    with c5:
        metric_card(f"Goles prom. {team_b}", str(summary.get("avg_goals_team_b_simulated")))
    with c6:
        metric_card("Marcador más común", summary.get("most_common_scoreline", "n/a"))
    c7, c8 = st.columns(2)
    with c7:
        metric_card("Versión modelo", summary.get("model_version", "n/a"))
    with c8:
        metric_card("Columna rating", summary.get("rating_column_used", "n/a"))

    section_header("Top Marcadores")
    st.dataframe(pd.DataFrame(summary.get("top_scorelines", [])), use_container_width=True, hide_index=True)
    section_header("Descargas", "Las descargas del reporte están disponibles para Pro/Admin.")
    if can_access("download_reports", current_plan):
        download_cols = st.columns(2)
        with download_cols[0]:
            st.download_button(
                "Descargar resumen CSV",
                data=dataframe_csv_bytes(metrics_dataframe(summary)),
                file_name="wc2026_match_simulation_summary.csv",
                mime="text/csv",
            )
        with download_cols[1]:
            st.download_button(
                "Descargar resumen JSON",
                data=dict_json_bytes(summary),
                file_name="wc2026_match_simulation_summary.json",
                mime="application/json",
            )
    else:
        upgrade_callout("download_reports")
    disclaimer_box(summary.get("disclaimer", ""))
