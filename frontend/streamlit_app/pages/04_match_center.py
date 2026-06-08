"""Professional Match Center page."""

from __future__ import annotations

from pathlib import Path
import sys

import pandas as pd
import streamlit as st

STREAMLIT_APP_DIR = Path(__file__).resolve().parents[1]
if str(STREAMLIT_APP_DIR) not in sys.path:
    sys.path.insert(0, str(STREAMLIT_APP_DIR))

from access import can_access, normalize_plan  # noqa: E402
from api_client import ApiClientError, predict_match, simulate_match  # noqa: E402
from downloads import dataframe_csv_bytes, dict_json_bytes, metrics_dataframe  # noqa: E402
from src.team_adjustments import apply_manual_team_adjustments  # noqa: E402
from src.value_analyzer import compute_value_edge  # noqa: E402
from src.worldcup_data_loader import load_worldcup_csv  # noqa: E402
from src.worldcup_historical_analytics import build_team_historical_profile  # noqa: E402
from ui.charts import probability_bar_chart, scoreline_matrix_chart  # noqa: E402
from ui.components import (  # noqa: E402
    disclaimer_box,
    info_callout,
    locked_feature_card,
    metric_card,
    plan_badge,
    probability_cards,
    probability_table,
    section_header,
    upgrade_callout,
)
from ui.layout import configure_page, render_page_header, render_sidebar  # noqa: E402


MODEL_LABELS = {
    "ensemble_v3": "ensemble_v3 - Ensemble profesional FIFA + Elo + historico",
    "fifa_weighted_v2": "fifa_weighted_v2 - Forecast de forma actual",
    "baseline_v1": "baseline_v1 - Benchmark historico",
}


def _historical_context(team_a: str, team_b: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    matches = load_worldcup_csv("matches")
    profiles = build_team_historical_profile(
        matches,
        teams_df=load_worldcup_csv("teams"),
        goals_df=load_worldcup_csv("goals"),
        team_appearances_df=load_worldcup_csv("team_appearances"),
        tournament_standings_df=load_worldcup_csv("tournament_standings"),
    )
    mask = (
        ((matches["home_team_name"] == team_a) & (matches["away_team_name"] == team_b))
        | ((matches["home_team_name"] == team_b) & (matches["away_team_name"] == team_a))
    )
    h2h = matches[mask].copy()
    team_profile = profiles[profiles["team_name"].isin([team_a, team_b])].copy()
    return h2h, team_profile


def _render_prediction(prediction: dict, team_a: str, team_b: str) -> None:
    section_header("Pronóstico")
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        metric_card(f"xG {team_a}", str(prediction.get("expected_goals_team_a")))
    with c2:
        metric_card(f"xG {team_b}", str(prediction.get("expected_goals_team_b")))
    with c3:
        metric_card("Marcador más probable", prediction.get("most_likely_score", "n/a"))
    with c4:
        metric_card("Columna rating", prediction.get("rating_column_used", "n/a"))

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

    section_header("Top marcadores probables")
    st.dataframe(pd.DataFrame(prediction.get("top_scorelines", [])), use_container_width=True, hide_index=True)
    st.plotly_chart(
        scoreline_matrix_chart(prediction.get("top_scorelines", []), "Matriz compacta 0-5 de marcadores probables"),
        use_container_width=True,
    )


configure_page()
render_sidebar()
render_page_header("Centro de Partido", "Pronóstico, simulación y contexto histórico entre selecciones.")
current_plan = normalize_plan(st.session_state.get("current_plan"))
plan_badge(current_plan)

if not can_access("match_center", current_plan):
    locked_feature_card("Centro de Partido", required_plan="Básico")
    st.stop()

input_cols = st.columns(2)
team_a = input_cols[0].text_input("Local / Selección A", value="France")
team_b = input_cols[1].text_input("Visitante / Selección B", value="Brazil")
model_version = st.selectbox(
    "Versión de modelo",
    ["ensemble_v3", "fifa_weighted_v2", "baseline_v1"],
    format_func=lambda value: MODEL_LABELS[value],
    index=0,
)
n_match_simulations = st.slider("Simulaciones Monte Carlo", min_value=100, max_value=10000, value=1000, step=100)
random_seed = st.number_input("Semilla aleatoria", min_value=0, value=42, step=1)
compare_versions = st.checkbox("Comparar versiones de modelo", value=False)

with st.expander("Ajustes manuales de escenario", expanded=False):
    adjustment_cols = st.columns(2)
    home_adjustment = adjustment_cols[0].slider(
        "Ajuste selección local",
        min_value=-15,
        max_value=15,
        value=0,
        step=1,
        help="Ajuste exploratorio de fuerza contextual, aplicado de forma conservadora.",
    )
    away_adjustment = adjustment_cols[1].slider(
        "Ajuste selección visitante",
        min_value=-15,
        max_value=15,
        value=0,
        step=1,
        help="Ajuste exploratorio de fuerza contextual, aplicado de forma conservadora.",
    )
    st.caption("Los ajustes manuales son controles de escenario; no reentrenan el modelo.")

with st.expander("Analizador de valor manual", expanded=False):
    odds_cols = st.columns(3)
    home_decimal_odds = odds_cols[0].number_input(f"Cuota decimal {team_a}", min_value=1.01, value=2.20, step=0.01)
    draw_decimal_odds = odds_cols[1].number_input("Cuota decimal empate", min_value=1.01, value=3.20, step=0.01)
    away_decimal_odds = odds_cols[2].number_input(f"Cuota decimal {team_b}", min_value=1.01, value=2.60, step=0.01)
    st.caption("Las cuotas son inputs manuales para comparación matemática solamente.")

info_callout(
    "Modelo recomendado",
    "ensemble_v3 combina FIFA, Elo interno, ratings historicos y calidad de datos. fifa_weighted_v2 queda como modelo estable; baseline_v1 como benchmark historico.",
    kind="info",
)

if st.button("Ejecutar Centro de Partido", type="primary"):
    try:
        prediction = predict_match(team_a, team_b, model_version=model_version)
        simulation = simulate_match(
            team_a,
            team_b,
            n_simulations=n_match_simulations,
            random_seed=int(random_seed),
            model_version=model_version,
        )
    except ApiClientError as exc:
        st.error(str(exc))
        st.stop()

    st.session_state["last_match_prediction"] = prediction
    st.session_state["last_match_simulation"] = simulation
    _render_prediction(prediction, team_a, team_b)

    section_header("Contexto Histórico Mundialista")
    h2h, team_profile = _historical_context(team_a, team_b)
    h_cols = st.columns(3)
    with h_cols[0]:
        metric_card("Enfrentamientos históricos", str(len(h2h)))
    with h_cols[1]:
        metric_card(f"Partidos {team_a}", str(team_profile.loc[team_profile["team_name"] == team_a, "matches_played"].sum() if not team_profile.empty else 0))
    with h_cols[2]:
        metric_card(f"Partidos {team_b}", str(team_profile.loc[team_profile["team_name"] == team_b, "matches_played"].sum() if not team_profile.empty else 0))
    if not team_profile.empty:
        st.dataframe(team_profile, use_container_width=True, hide_index=True)
    if not h2h.empty:
        st.dataframe(h2h[["tournament_name", "match_date", "stage_name", "home_team_name", "away_team_name", "score", "result"]].head(20), use_container_width=True, hide_index=True)
    else:
        info_callout("Sin historial directo", "No se encontraron enfrentamientos directos en los CSV históricos disponibles.", kind="info")

    section_header("Ajustes Manuales de Escenario")
    adjusted = apply_manual_team_adjustments(
        prediction,
        home_team_adjustment=home_adjustment,
        away_team_adjustment=away_adjustment,
    )
    adjustment_df = pd.DataFrame(
        [
            {
                "resultado": f"Gana {team_a}",
                "probabilidad_base": prediction.get("prob_team_a_win"),
                "probabilidad_ajustada": adjusted["prob_team_a_win"],
                "delta": adjusted["delta_prob_team_a_win"],
            },
            {
                "resultado": "Empate",
                "probabilidad_base": prediction.get("prob_draw"),
                "probabilidad_ajustada": adjusted["prob_draw"],
                "delta": adjusted["delta_prob_draw"],
            },
            {
                "resultado": f"Gana {team_b}",
                "probabilidad_base": prediction.get("prob_team_b_win"),
                "probabilidad_ajustada": adjusted["prob_team_b_win"],
                "delta": adjusted["delta_prob_team_b_win"],
            },
        ]
    )
    st.dataframe(adjustment_df, use_container_width=True, hide_index=True)
    probability_cards(
        team_a,
        team_b,
        adjusted["prob_team_a_win"],
        adjusted["prob_draw"],
        adjusted["prob_team_b_win"],
    )
    disclaimer_box(adjusted["disclaimer"])

    section_header("Valor Analítico Manual")
    value_rows = [
        {"resultado": f"Gana {team_a}", **compute_value_edge(prediction.get("prob_team_a_win", 0), home_decimal_odds)},
        {"resultado": "Empate", **compute_value_edge(prediction.get("prob_draw", 0), draw_decimal_odds)},
        {"resultado": f"Gana {team_b}", **compute_value_edge(prediction.get("prob_team_b_win", 0), away_decimal_odds)},
    ]
    st.dataframe(pd.DataFrame(value_rows), use_container_width=True, hide_index=True)
    disclaimer_box(
        "El valor analítico compara probabilidades del modelo con probabilidades implícitas de cuotas decimales manuales. "
        "No es asesoría financiera ni recomendación de acción."
    )

    section_header("Resumen Monte Carlo")
    sim_cols = st.columns(4)
    with sim_cols[0]:
        metric_card("Goles promedio total", str(simulation.get("avg_total_goals_simulated")))
    with sim_cols[1]:
        metric_card("Over 2.5", f"{simulation.get('prob_over_2_5', 0):.1%}")
    with sim_cols[2]:
        metric_card("Ambos anotan", f"{simulation.get('prob_both_teams_score', 0):.1%}")
    with sim_cols[3]:
        metric_card("Marcador más común", simulation.get("most_common_scoreline", "n/a"))

    st.dataframe(pd.DataFrame(simulation.get("top_scorelines", [])), use_container_width=True, hide_index=True)

    if compare_versions:
        section_header("Comparación de Versiones")
        try:
            baseline = predict_match(team_a, team_b, model_version="baseline_v1")
            fifa_weighted = predict_match(team_a, team_b, model_version="fifa_weighted_v2")
            ensemble = predict_match(team_a, team_b, model_version="ensemble_v3")
        except ApiClientError as exc:
            st.error(str(exc))
            st.stop()

        comparison = pd.DataFrame(
            {
                "model_version": version,
                "prob_team_a_win": payload.get("prob_team_a_win"),
                "prob_draw": payload.get("prob_draw"),
                "prob_team_b_win": payload.get("prob_team_b_win"),
                "xg_team_a": payload.get("expected_goals_team_a"),
                "xg_team_b": payload.get("expected_goals_team_b"),
                "rating_column": payload.get("rating_column_used"),
                "rating_team_a": payload.get("rating_value_team_a"),
                "rating_team_b": payload.get("rating_value_team_b"),
            }
            for version, payload in [
                ("baseline_v1", baseline),
                ("fifa_weighted_v2", fifa_weighted),
                ("ensemble_v3", ensemble),
            ]
        )
        st.dataframe(comparison, use_container_width=True, hide_index=True)

    section_header("Descargas")
    if can_access("download_reports", current_plan):
        download_cols = st.columns(2)
        with download_cols[0]:
            report_df = metrics_dataframe(prediction)
            st.download_button(
                "Descargar reporte CSV",
                data=dataframe_csv_bytes(report_df),
                file_name="wc2026_match_center_report.csv",
                mime="text/csv",
            )
        with download_cols[1]:
            st.download_button(
                "Descargar reporte JSON",
                data=dict_json_bytes({"prediction": prediction, "simulation": simulation}),
                file_name="wc2026_match_center_report.json",
                mime="application/json",
            )
    else:
        upgrade_callout("download_reports")

    disclaimer_box(prediction.get("disclaimer", ""))
