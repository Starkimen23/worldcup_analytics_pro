"""Shared Streamlit layout helpers."""

from __future__ import annotations

import streamlit as st

from access import PLANS, get_available_features, get_default_plan, normalize_plan
from config import get_api_base_url
from ui.theme import apply_global_styles

FEATURE_LABELS = {
    "view_dashboard": "Dashboard básico",
    "view_rankings": "Rankings",
    "team_intelligence": "Inteligencia de selección",
    "match_center": "Centro de partido",
    "match_prediction": "Predictor de partido",
    "match_simulation": "Simulador de partido",
    "world_cup_simulation": "Simulador Mundial 2026",
    "custom_scenario_builder": "Constructor de escenarios",
    "download_reports": "Descargas",
    "advanced_reports": "Reportes avanzados",
    "admin_tools": "Herramientas admin",
}


def configure_page() -> None:
    st.set_page_config(
        page_title="WC2026 Analytics Pro",
        page_icon="⚽",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    apply_global_styles()


def render_sidebar() -> None:
    with st.sidebar:
        st.markdown("## WC2026 Analytics Pro")
        st.caption("Plataforma analítica MVP")
        st.markdown("**Motor:** Poisson + Monte Carlo")

        current_plan = normalize_plan(st.session_state.get("current_plan", get_default_plan()))
        plan_labels = {"Free": "Gratis", "Basic": "Básico", "Pro": "Pro", "Admin": "Admin"}
        selected_plan = st.selectbox(
            "Plan actual",
            PLANS,
            index=PLANS.index(current_plan),
            format_func=lambda plan: plan_labels.get(plan, plan),
            help="Selector de plan simulado para prototipado de producto.",
        )
        st.session_state["current_plan"] = normalize_plan(selected_plan)
        st.markdown(f"**Plan simulado:** {plan_labels.get(st.session_state['current_plan'], st.session_state['current_plan'])}")

        with st.expander("Funciones disponibles"):
            for feature in get_available_features(st.session_state["current_plan"]):
                st.caption(FEATURE_LABELS.get(feature, feature.replace("_", " ").title()))

        st.text_input("URL base de API", value=get_api_base_url(), disabled=True)
        st.info("La selección de plan es simulada. No hay cobros ni autenticación real.")
        st.info("Análisis probabilístico: no garantiza resultados ni constituye recomendación de apuestas.")
        st.caption("Crafted by Harold Castro Chávez")


def render_page_header(title: str, subtitle: str | None = None) -> None:
    st.title(title)
    if subtitle:
        st.caption(subtitle)
