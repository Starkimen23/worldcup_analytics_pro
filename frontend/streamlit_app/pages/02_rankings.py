"""Internal model rankings page."""

from __future__ import annotations

from pathlib import Path
import sys

import pandas as pd
import plotly.express as px
import streamlit as st

STREAMLIT_APP_DIR = Path(__file__).resolve().parents[1]
if str(STREAMLIT_APP_DIR) not in sys.path:
    sys.path.insert(0, str(STREAMLIT_APP_DIR))

from api_client import ApiClientError, get_model_rankings
from access import can_access, normalize_plan
from downloads import dataframe_csv_bytes, dict_json_bytes
from ui.charts import ranking_bar_chart
from ui.components import disclaimer_box, info_callout, plan_badge, section_header, upgrade_callout
from ui.layout import configure_page, render_page_header, render_sidebar


configure_page()
render_sidebar()
render_page_header("Rankings de Selecciones", "Ratings internos del modelo, con campos FIFA oficiales cuando existen.")
current_plan = normalize_plan(st.session_state.get("current_plan"))
plan_badge(current_plan)
info_callout(
    "ranking_score interno",
    "model_score_v3 es el ensemble profesional interno. ranking_score es historico. FIFA rank/points y Elo se muestran como campos separados.",
)
info_callout(
    "Campos FIFA",
    "Si están disponibles, fifa_rank y fifa_points son campos externos oficiales FIFA/Coca-Cola. Permanecen separados de ranking_score, power_rating y adjusted_power_rating.",
)

control_cols = st.columns([2, 1])
with control_cols[0]:
    limit = st.slider("Límite", min_value=5, max_value=100, value=25, step=5)
with control_cols[1]:
    eligible_only = st.checkbox("Solo selecciones elegibles", value=True)

try:
    response = get_model_rankings(limit=limit, eligible_only=eligible_only)
except ApiClientError as exc:
    st.error(str(exc))
    st.stop()

rankings_df = pd.DataFrame(response.get("rankings", []))

if rankings_df.empty:
    st.warning("La API no devolvió rankings.")
else:
    available_metrics = [metric for metric in ["model_score_v3", "model_score_v2", "ranking_score"] if metric in rankings_df.columns]
    default_metric = "model_score_v3" if "model_score_v3" in available_metrics else "model_score_v2" if "model_score_v2" in available_metrics else "ranking_score"
    ranking_metric = st.selectbox(
        "Métrica de ranking",
        available_metrics or ["ranking_score"],
        index=(available_metrics or ["ranking_score"]).index(default_metric),
    )
    filter_cols = st.columns(3)
    with filter_cols[0]:
        if "fifa_match_status" in rankings_df.columns:
            status_values = ["Todos"] + sorted(rankings_df["fifa_match_status"].dropna().astype(str).unique().tolist())
            status_filter = st.selectbox("Estado FIFA", status_values)
            if status_filter != "Todos":
                rankings_df = rankings_df[rankings_df["fifa_match_status"].astype(str) == status_filter]
    with filter_cols[1]:
        status_column = "model_score_v3_status" if "model_score_v3_status" in rankings_df.columns else "model_score_v2_status"
        if status_column in rankings_df.columns:
            status_values = ["Todos"] + sorted(rankings_df[status_column].dropna().astype(str).unique().tolist())
            status_filter = st.selectbox("Estado modelo", status_values)
            if status_filter != "Todos":
                rankings_df = rankings_df[rankings_df[status_column].astype(str) == status_filter]
    with filter_cols[2]:
        if "is_model_eligible" in rankings_df.columns:
            model_eligible = st.selectbox("Elegibilidad", ["Todas", "Elegibles", "No elegibles"])
            if model_eligible == "Elegibles":
                rankings_df = rankings_df[rankings_df["is_model_eligible"] == True]  # noqa: E712
            elif model_eligible == "No elegibles":
                rankings_df = rankings_df[rankings_df["is_model_eligible"] == False]  # noqa: E712
    info_callout(
        "Métrica seleccionada",
        (
            "model_score_v3 combina FIFA, Elo interno, model_score_v2 y calidad de datos. "
            "model_score_v2 es FIFA-heavy estable y ranking_score es historico interno. Ninguna metrica interna es ranking FIFA oficial."
        ),
        kind="info",
    )
    if ranking_metric in rankings_df.columns:
        rankings_df = rankings_df.sort_values(ranking_metric, ascending=False, na_position="last")
    section_header("Tabla de Rankings", f"Ordenada por {ranking_metric} cuando está disponible.")
    fifa_columns = {"fifa_rank", "fifa_points", "fifa_match_status"}
    if fifa_columns.issubset(rankings_df.columns):
        matched_count = int((rankings_df["fifa_match_status"] == "matched").sum())
        if matched_count:
            info_callout(
                "Datos FIFA disponibles",
                f"{matched_count} filas de esta vista incluyen campos oficiales FIFA.",
                kind="success",
            )
        else:
            info_callout(
                "Campos FIFA presentes",
                "Ninguna selección de esta vista está actualmente vinculada a FIFA ranking.",
                kind="warning",
            )
    st.dataframe(rankings_df, use_container_width=True, hide_index=True)
    section_header("Top 20 por Rating")
    st.plotly_chart(
        ranking_bar_chart(rankings_df.to_dict("records"), limit=20, metric=ranking_metric),
        use_container_width=True,
    )
    chart_cols = st.columns(2)
    with chart_cols[0]:
        st.plotly_chart(px.histogram(rankings_df, x=ranking_metric, nbins=20, title=f"Distribución de {ranking_metric}"), use_container_width=True)
    with chart_cols[1]:
        scatter_metric = "model_score_v3" if "model_score_v3" in rankings_df.columns else "model_score_v2"
        if {"fifa_points", scatter_metric}.issubset(rankings_df.columns):
            st.plotly_chart(
                px.scatter(
                    rankings_df,
                    x="fifa_points",
                    y=scatter_metric,
                    hover_name="model_team_name",
                    title=f"FIFA points vs {scatter_metric}",
                ),
                use_container_width=True,
            )

    section_header("Descargas", "Las descargas forman parte del acceso Pro/Admin simulado.")
    if can_access("download_reports", current_plan):
        download_cols = st.columns(2)
        with download_cols[0]:
            st.download_button(
                "Descargar rankings CSV",
                data=dataframe_csv_bytes(rankings_df),
                file_name="wc2026_rankings_report.csv",
                mime="text/csv",
            )
        with download_cols[1]:
            st.download_button(
                "Descargar rankings JSON",
                data=dict_json_bytes(response),
                file_name="wc2026_rankings_report.json",
                mime="application/json",
            )
    else:
        upgrade_callout("download_reports")

disclaimer_box(response.get("disclaimer", ""))
