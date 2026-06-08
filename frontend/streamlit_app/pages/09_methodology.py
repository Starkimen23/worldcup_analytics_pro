"""Methodology page."""

from __future__ import annotations

from pathlib import Path
import sys

import streamlit as st

STREAMLIT_APP_DIR = Path(__file__).resolve().parents[1]
if str(STREAMLIT_APP_DIR) not in sys.path:
    sys.path.insert(0, str(STREAMLIT_APP_DIR))

from access import normalize_plan  # noqa: E402
from ui.components import disclaimer_box, info_callout, plan_badge, section_header  # noqa: E402
from ui.layout import configure_page, render_page_header, render_sidebar  # noqa: E402


configure_page()
render_sidebar()
render_page_header("Metodología", "Cómo WC2026 Analytics Pro convierte datos históricos y ratings en probabilidades.")
plan_badge(normalize_plan(st.session_state.get("current_plan")))

section_header("Qué hace WC2026 Analytics Pro")
st.write(
    "WC2026 Analytics Pro combina datos históricos de Mundiales, campos oficiales FIFA/Coca-Cola "
    "cuando están disponibles, ratings internos, un modelo Poisson calibrado y simulación Monte Carlo "
    "para explorar probabilidades de partidos y torneos."
)

section_header("Versiones de Modelo")
info_callout(
    "fifa_weighted_v2 - default",
    (
        "Versión orientada a forecast 2026. Usa model_score_v2 como señal principal. "
        "model_score_v2 tiene fuerte peso de puntos FIFA e incorpora componentes menores de historia y confiabilidad."
    ),
    kind="success",
)
info_callout(
    "baseline_v1 - benchmark histórico",
    (
        "Modelo histórico interno. Permanece disponible para comparación, continuidad de backtesting "
        "y usuarios avanzados que quieren una visión menos orientada a forma actual."
    ),
    kind="info",
)

section_header("Modelo Poisson")
st.write(
    "El modelo Poisson estima goles esperados para dos selecciones desde tasas de ataque, perfiles defensivos "
    "y un ajuste por rating. En fifa_weighted_v2 el ajuste de rating tiene más impacto y los componentes "
    "históricos son más suaves, por lo que la fuerza actual FIFA-heavy pesa más."
)

section_header("Simulación Monte Carlo")
st.write(
    "La simulación Monte Carlo muestrea miles de marcadores desde los goles esperados Poisson. "
    "El motor de torneo usa esos marcadores para construir tablas de grupo, resolver eliminatorias "
    "y estimar probabilidades de avance por fase."
)

section_header("Muestra y Estado del Rating")
st.markdown(
    "- `sample_size_label`: tamaño de muestra histórica mundialista.\n"
    "- `is_model_eligible`: si la selección es apta para ranking primario del modelo.\n"
    "- `fifa_enhanced`: selección vinculada con ranking FIFA oficial y enriquecida con puntos FIFA.\n"
    "- `historical_fallback`: selección mantenida por historia, sin match FIFA actual."
)

section_header("Formato Mundial 2026")
st.write(
    "El motor 2026 usa el formato de 48 selecciones: 12 grupos de 4, avanzan los dos primeros de cada grupo "
    "y los 8 mejores terceros, seguido por ronda de 32, octavos, cuartos, semifinal y final. "
    "No se hardcodea fixture oficial FIFA."
)

section_header("Limitaciones")
st.markdown(
    "- No hay fixture oficial FIFA 2026 hardcodeado.\n"
    "- Los escenarios custom son inputs hipotéticos, no forecasts oficiales.\n"
    "- No hay Elo, XGBoost ni ensemble activo.\n"
    "- Lesiones, sedes, planteles recientes y matchups tácticos aún no están modelados.\n"
    "- Las probabilidades son estimaciones, no certezas."
)

disclaimer_box(
    "Este producto genera análisis probabilístico. No garantiza resultados deportivos y no constituye recomendación de apuestas ni asesoría financiera."
)
