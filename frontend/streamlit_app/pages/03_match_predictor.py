"""Single-match legacy predictor page."""

from __future__ import annotations

from pathlib import Path
import sys

import pandas as pd
import streamlit as st

STREAMLIT_APP_DIR = Path(__file__).resolve().parents[1]
if str(STREAMLIT_APP_DIR) not in sys.path:
    sys.path.insert(0, str(STREAMLIT_APP_DIR))

from api_client import ApiClientError, predict_match
from access import can_access, normalize_plan
from downloads import dataframe_csv_bytes, dict_json_bytes
from ui.charts import probability_bar_chart
from ui.components import (
    disclaimer_box,
    info_callout,
    locked_feature_card,
    metric_card,
    model_explanation_card,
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
render_page_header("Predictor de Partido", "Pantalla legacy; el canonico combina v4.1/P2F con P3H.")
pro_badge("v4.1/P2F + P3H")
current_plan = normalize_plan(st.session_state.get("current_plan"))
plan_badge(current_plan)
info_callout(
    "Análisis responsable",
    "Las predicciones son estimaciones del modelo, no garantías. Analítica probabilística, no recomendación de apuestas.",
    kind="warning",
)

if not can_access("match_prediction", current_plan):
    locked_feature_card("Predictor de Partido", required_plan="Básico")
    st.stop()

col_a, col_b = st.columns(2)
team_a = col_a.text_input("Selección A", value=st.session_state.get("team_a", "Brazil"))
team_b = col_b.text_input("Selección B", value=st.session_state.get("team_b", "Germany"))
model_version = st.selectbox(
    "Versión de modelo",
    ["ensemble_v3", "fifa_weighted_v2", "baseline_v1"],
    index=0,
    format_func=lambda value: {
        "ensemble_v3": "ensemble_v3 - Rating legacy FIFA + Elo + historico",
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
    "Esta pantalla Streamlit es legacy y compara motores Poisson/rating. El predictor canonico React usa v4.1/P2F para 1X2 y P3H para marcadores, xG y Over/Under.",
    kind="info",
)

if st.button("Predecir partido", type="primary"):
    try:
        prediction = predict_match(
            team_a=team_a,
            team_b=team_b,
            model_version=model_version,
        )
    except ApiClientError as exc:
        st.error(str(exc))
        st.stop()

    section_header("Goles Esperados")
    c1, c2, c3 = st.columns(3)
    with c1:
        metric_card(team_a, str(prediction.get("expected_goals_team_a")))
    with c2:
        metric_card(team_b, str(prediction.get("expected_goals_team_b")))
    with c3:
        metric_card("Total", str(prediction.get("total_expected_goals")))
    c4, c5 = st.columns(2)
    with c4:
        metric_card("Versión modelo", prediction.get("model_version", "n/a"))
    with c5:
        metric_card("Columna rating", prediction.get("rating_column_used", "n/a"))

    section_header("Probabilidades 1X2")
    probability_cards(
        team_a,
        team_b,
        prediction.get("prob_team_a_win"),
        prediction.get("prob_draw"),
        prediction.get("prob_team_b_win"),
    )
    probability_table(prediction)
    st.plotly_chart(
        probability_bar_chart(
            team_a,
            team_b,
            prediction.get("prob_team_a_win"),
            prediction.get("prob_draw"),
            prediction.get("prob_team_b_win"),
        ),
        use_container_width=True,
    )

    metric_card("Marcador más probable", prediction.get("most_likely_score", "n/a"))
    section_header("Top Marcadores")
    st.dataframe(pd.DataFrame(prediction.get("top_scorelines", [])), use_container_width=True, hide_index=True)
    section_header("Descargas", "Los reportes de predicción están disponibles para Pro/Admin en este mock.")
    if can_access("download_reports", current_plan):
        prediction_report_df = pd.DataFrame(
            [
                {"metric": "matchup", "value": f"{team_a} vs {team_b}"},
                {"metric": "expected_goals_team_a", "value": prediction.get("expected_goals_team_a")},
                {"metric": "expected_goals_team_b", "value": prediction.get("expected_goals_team_b")},
                {"metric": "total_expected_goals", "value": prediction.get("total_expected_goals")},
                {"metric": "prob_team_a_win", "value": prediction.get("prob_team_a_win")},
                {"metric": "prob_draw", "value": prediction.get("prob_draw")},
                {"metric": "prob_team_b_win", "value": prediction.get("prob_team_b_win")},
                {"metric": "most_likely_score", "value": prediction.get("most_likely_score")},
                {"metric": "model_name", "value": prediction.get("model_name")},
                {"metric": "model_version", "value": prediction.get("model_version")},
                {"metric": "rating_column_used", "value": prediction.get("rating_column_used")},
                {"metric": "disclaimer", "value": prediction.get("disclaimer")},
            ]
        )
        download_cols = st.columns(2)
        with download_cols[0]:
            st.download_button(
                "Descargar reporte CSV",
                data=dataframe_csv_bytes(prediction_report_df),
                file_name="wc2026_match_prediction_report.csv",
                mime="text/csv",
            )
        with download_cols[1]:
            st.download_button(
                "Descargar reporte JSON",
                data=dict_json_bytes(prediction),
                file_name="wc2026_match_prediction_report.json",
                mime="application/json",
            )
    else:
        upgrade_callout("download_reports")
    model_explanation_card()
    disclaimer_box(prediction.get("disclaimer", ""))
