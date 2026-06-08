"""Dedicated Custom Scenario Builder page."""

from __future__ import annotations

from pathlib import Path
import sys

import pandas as pd
import streamlit as st

STREAMLIT_APP_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = Path(__file__).resolve().parents[3]
for path in (STREAMLIT_APP_DIR, PROJECT_ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from access import can_access, normalize_plan  # noqa: E402
from api_client import ApiClientError, get_model_rankings, simulate_world_cup_2026_custom  # noqa: E402
from downloads import dataframe_csv_bytes, dict_json_bytes  # noqa: E402
from src.group_analytics import compute_group_strength, compute_team_group_context  # noqa: E402
from src.scenario_builder import (  # noqa: E402
    build_empty_world_cup_2026_template,
    normalize_scenario_df,
    scenario_to_csv_bytes,
    validate_scenario_against_ratings,
    validate_scenario_format,
)
from ui.charts import champion_probability_chart  # noqa: E402
from ui.components import (  # noqa: E402
    info_callout,
    locked_feature_card,
    metric_card,
    plan_badge,
    section_header,
    upgrade_callout,
)
from ui.layout import configure_page, render_page_header, render_sidebar  # noqa: E402


MODEL_LABELS = {
    "ensemble_v3": "ensemble_v3 - Ensemble profesional FIFA + Elo + historico",
    "fifa_weighted_v2": "fifa_weighted_v2 - Forecast de forma actual",
    "baseline_v1": "baseline_v1 - Benchmark histórico",
}


configure_page()
render_sidebar()
render_page_header("Constructor de Escenarios", "Sube, valida y simula escenarios custom de 48 selecciones.")
current_plan = normalize_plan(st.session_state.get("current_plan"))
plan_badge(current_plan)

if not can_access("custom_scenario_builder", current_plan):
    locked_feature_card("Constructor de Escenarios", required_plan="Pro")
    st.stop()

section_header("Subir CSV de Escenario")
uploaded = st.file_uploader("CSV de escenario", type=["csv"])

if uploaded is None:
    info_callout(
        "Template disponible",
        "Descarga el template vacío, llena team_name y vuelve a subirlo aquí.",
        kind="info",
    )
    template = build_empty_world_cup_2026_template()
    st.download_button(
        "Descargar template 48 selecciones",
        data=scenario_to_csv_bytes(template),
        file_name="wc2026_custom_scenario_template.csv",
        mime="text/csv",
    )
    st.stop()

try:
    scenario_df = normalize_scenario_df(pd.read_csv(uploaded))
except Exception as exc:  # noqa: BLE001
    st.error(f"No se pudo leer el CSV de escenario: {exc}")
    st.stop()

st.dataframe(scenario_df, use_container_width=True, hide_index=True)
validation = validate_scenario_format(scenario_df)
st.session_state["last_custom_scenario_validation"] = validation

metric_cols = st.columns(4)
with metric_cols[0]:
    metric_card("Válido", str(validation["is_valid"]))
with metric_cols[1]:
    metric_card("Selecciones", str(validation["team_count"]))
with metric_cols[2]:
    metric_card("Grupos", str(validation["group_count"]))
with metric_cols[3]:
    metric_card("Errores", str(len(validation["errors"])))

if validation["errors"]:
    st.error("\n".join(f"- {error}" for error in validation["errors"]))
if validation["warnings"]:
    st.warning("\n".join(f"- {warning}" for warning in validation["warnings"]))

section_header("Conteo por Grupo")
st.dataframe(
    pd.DataFrame(
        [{"group_name": group, "team_count": count} for group, count in validation["teams_per_group"].items()]
    ),
    use_container_width=True,
    hide_index=True,
)

try:
    rankings = get_model_rankings(limit=200, eligible_only=False)
    ratings_df = pd.DataFrame(rankings.get("rankings", []))
    quality = validate_scenario_against_ratings(scenario_df, ratings_df)
    section_header("Cobertura de Ratings")
    q_cols = st.columns(4)
    with q_cols[0]:
        metric_card("Equipos encontrados", str(len(quality["teams_found"])))
    with q_cols[1]:
        metric_card("Elegibles modelo", str(quality["model_eligible_count"]))
    with q_cols[2]:
        metric_card("FIFA-enhanced", str(quality["fifa_enhanced_count"]))
    with q_cols[3]:
        metric_card("No encontrados", str(len(quality["teams_missing"])))
    if quality["teams_missing"]:
        st.warning("Equipos no encontrados: " + ", ".join(quality["teams_missing"]))
    if quality["non_model_eligible_teams"]:
        st.warning("Equipos no elegibles por modelo: " + ", ".join(quality["non_model_eligible_teams"]))
    group_strength = compute_group_strength(scenario_df, ratings_df)
    team_context = compute_team_group_context(scenario_df, ratings_df)
    st.session_state["last_group_analytics"] = {
        "group_strength": group_strength,
        "team_group_context": team_context,
    }
    section_header("Análisis de Grupos")
    st.dataframe(group_strength, use_container_width=True, hide_index=True)
    st.dataframe(team_context.head(60), use_container_width=True, hide_index=True)
except ApiClientError as exc:
    st.warning(f"No se pudieron cargar rankings para revisar calidad: {exc}")

download_cols = st.columns(2)
with download_cols[0]:
    st.download_button(
    "Descargar escenario normalizado CSV",
        data=scenario_to_csv_bytes(scenario_df),
        file_name="wc2026_custom_scenario.csv",
        mime="text/csv",
    )
with download_cols[1]:
    if can_access("download_reports", current_plan):
        st.download_button(
            "Descargar validación JSON",
            data=dict_json_bytes(validation),
            file_name="wc2026_custom_scenario_validation.json",
            mime="application/json",
        )
    else:
        upgrade_callout("download_reports")

section_header("Simular Escenario Custom")
model_version = st.selectbox(
    "Versión de modelo",
    ["ensemble_v3", "fifa_weighted_v2", "baseline_v1"],
    index=0,
    format_func=lambda value: MODEL_LABELS[value],
)
n_tournaments = st.slider("Torneos", min_value=10, max_value=500, value=50, step=10)
n_match_simulations = st.slider("Simulaciones por partido", min_value=50, max_value=1000, value=200, step=50)
random_seed = st.number_input("Semilla aleatoria", min_value=0, value=42, step=1)

if validation["is_valid"] and st.button("Simular escenario custom", type="primary"):
    try:
        summary = simulate_world_cup_2026_custom(
            teams=scenario_df.to_dict("records"),
            n_tournaments=n_tournaments,
            n_match_simulations=n_match_simulations,
            random_seed=int(random_seed),
            model_version=model_version,
        )
    except ApiClientError as exc:
        st.error(str(exc))
        st.stop()

    st.session_state["last_world_cup_simulation"] = summary
    st.session_state["last_custom_scenario_summary"] = summary
    st.session_state["last_custom_scenario_df"] = scenario_df
    metric_card("Campeón más frecuente", summary.get("most_common_champion", "n/a"))
    probabilities = summary.get("champion_probabilities", {})
    if probabilities:
        st.plotly_chart(champion_probability_chart(probabilities, limit=20), use_container_width=True)
        champion_df = pd.DataFrame(
            [{"Team": team, "champion_probability": probability} for team, probability in probabilities.items()]
        )
        st.dataframe(champion_df, use_container_width=True, hide_index=True)
        if can_access("download_reports", current_plan):
            st.download_button(
                "Descargar probabilidades de campeón CSV",
                data=dataframe_csv_bytes(champion_df),
                file_name="wc2026_custom_champion_probabilities.csv",
                mime="text/csv",
            )
            st.download_button(
                "Descargar resumen custom JSON",
                data=dict_json_bytes(summary),
                file_name="wc2026_custom_simulation_summary.json",
                mime="application/json",
            )
elif not validation["is_valid"]:
    st.info("Corrige los errores de validación antes de simular.")
