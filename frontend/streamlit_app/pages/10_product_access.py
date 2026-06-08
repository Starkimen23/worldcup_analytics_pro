"""Product and mock access page."""

from __future__ import annotations

from pathlib import Path
import sys

import pandas as pd
import streamlit as st

STREAMLIT_APP_DIR = Path(__file__).resolve().parents[1]
if str(STREAMLIT_APP_DIR) not in sys.path:
    sys.path.insert(0, str(STREAMLIT_APP_DIR))

from access import FEATURES, PLANS, can_access, normalize_plan  # noqa: E402
from ui.components import info_callout, metric_card, plan_badge, section_header  # noqa: E402
from ui.layout import configure_page, render_page_header, render_sidebar  # noqa: E402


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
PLAN_LABELS = {"Free": "Gratis", "Basic": "Básico", "Pro": "Pro", "Admin": "Admin"}


configure_page()
render_sidebar()
render_page_header("Planes y Acceso", "Empaquetado simulado del producto WC2026 Analytics Pro MVP.")
current_plan = normalize_plan(st.session_state.get("current_plan"))
plan_badge(current_plan)

section_header("Plan Simulado Actual")
cols = st.columns(4)
with cols[0]:
    metric_card("Plan", PLAN_LABELS.get(current_plan, current_plan))
with cols[1]:
    metric_card("Cobro", "solo mock")
with cols[2]:
    metric_card("Login", "no activo")
with cols[3]:
    metric_card("Pagos", "no activo")

info_callout(
    "Acceso simulado",
    "La selección de plan es solo para prototipado. No hay autenticación real, base de datos de usuarios, cobros, Mercado Pago ni Stripe.",
    kind="warning",
)

section_header("Matriz de Planes")
rows = []
for feature, allowed_plans in FEATURES.items():
    row = {"Función": FEATURE_LABELS.get(feature, feature.replace("_", " ").title())}
    for plan in PLANS:
        row[PLAN_LABELS.get(plan, plan)] = "Incluido" if plan in allowed_plans else "Bloqueado"
    rows.append(row)
matrix = pd.DataFrame(rows)
st.dataframe(matrix, use_container_width=True, hide_index=True)

section_header("Posicionamiento de Planes")
plan_cols = st.columns(4)
descriptions = {
    "Free": "Dashboard y rankings básicos para exploración inicial.",
    "Basic": "Inteligencia de selección y centro de partido para análisis ligero.",
    "Pro": "Simuladores, escenarios custom, descargas y reportes avanzados.",
    "Admin": "Acceso completo mock y futuras herramientas admin.",
}
for index, plan in enumerate(PLANS):
    with plan_cols[index]:
        included = [FEATURE_LABELS.get(feature, feature) for feature in FEATURES if can_access(feature, plan)]
        metric_card(PLAN_LABELS.get(plan, plan), f"{len(included)} funciones")
        st.caption(descriptions[plan])
        with st.expander("Incluido"):
            for feature in included:
                st.caption(feature)

section_header("Notas Responsables de Producto")
st.markdown(
    "- No se crean suscripciones reales.\n"
    "- No se procesan pagos.\n"
    "- No se almacena información de usuarios.\n"
    "- Los outputs analíticos son probabilísticos y no son recomendación de apuestas."
)
