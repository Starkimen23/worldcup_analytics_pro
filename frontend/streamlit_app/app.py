"""Streamlit technical dashboard MVP for WC2026 Analytics Pro."""

from __future__ import annotations

from pathlib import Path
import sys

import streamlit as st

STREAMLIT_APP_DIR = Path(__file__).resolve().parent
if str(STREAMLIT_APP_DIR) not in sys.path:
    sys.path.insert(0, str(STREAMLIT_APP_DIR))

from api_client import ApiClientError, health_check
from state import initialize_state
from ui.components import api_status_card, hero_header, info_callout, plan_badge, section_header
from ui.layout import configure_page, render_sidebar


configure_page()
initialize_state()
render_sidebar()

hero_header(
    "WC2026 Analytics Pro",
    "Forecast FIFA-weighted, simulación Monte Carlo, data histórica y escenarios personalizados.",
    badge="MVP de Producto",
)
plan_badge(st.session_state.get("current_plan", "Pro"))

try:
    api_status_card(health_check())
except ApiClientError as exc:
    st.error(str(exc))
    st.stop()

section_header("Motor Analítico", "Stack actual expuesto por el backend FastAPI.")
engine_cols = st.columns(3)
with engine_cols[0]:
    info_callout("Poisson", "Goles esperados calibrados y probabilidades 1X2 por partido.")
with engine_cols[1]:
    info_callout("Monte Carlo", "Simulaciones repetidas de partidos y torneos usando tasas de gol.")
with engine_cols[2]:
    info_callout("Ratings FIFA-weighted", "model_score_v2 combina puntos FIFA oficiales con señales históricas internas. No es Elo.")

section_header("Módulos Disponibles", "Usa la navegación nativa de Streamlit en el sidebar.")
modules = [
    ("Dashboard Ejecutivo", "KPIs, data histórica, contenders, dark horses y calidad del modelo."),
    ("Explorador de Datos Históricos", "Catálogo y preview de todos los CSVs históricos disponibles."),
    ("Rankings de Selecciones", "Tabla model_score_v2, ranking_score y campos FIFA."),
    ("Inteligencia de Selección", "Perfil histórico, rating actual, confiabilidad y comparación."),
    ("Centro de Partido", "Pronóstico profesional con contexto histórico y comparación v1/v2."),
    ("Simulador de Partido", "Simulación Monte Carlo para partido individual."),
    ("Simulador Mundial 2026", "Formato 48 selecciones, sample y escenarios custom."),
    ("Goles y Jugadores", "Goleadores, jugadores, apariciones y distribución de goles."),
    ("Contexto del Torneo", "Disciplina, estadios, sedes, árbitros y managers."),
    ("Centro de Reportes", "Descargas de datos históricos, rankings y reportes de sesión."),
    ("Metodología", "Datos, modelo, limitaciones y análisis responsable."),
    ("Planes y Acceso", "Mock de planes Gratis, Básico, Pro y Admin."),
]
for title, body in modules:
    info_callout(title, body)

section_header("Acceso Simulado", "Los controles de plan son solo para estrategia de producto.")
info_callout(
    "Sin cobros ni login real",
    "Los planes Gratis, Básico, Pro y Admin son simulados en el sidebar. No crean usuarios, sesiones, pagos ni registros persistentes.",
)

section_header("Roadmap de Producto", "Fases futuras, fuera de alcance de este MVP.")
st.markdown(
    "- Autenticación y suscripciones reales\n"
    "- Fixtures oficiales FIFA 2026 cuando exista una fuente confiable\n"
    "- Familias de modelos avanzados y comparación de modelos\n"
    "- Automatización productiva de reportes"
)

section_header("Aviso de Análisis Responsable")
info_callout(
    "Outputs probabilísticos",
    "La app entrega estimaciones analíticas para exploración. No es recomendación de apuestas ni garantiza resultados deportivos.",
    kind="warning",
)
