"""Reports Center page."""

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
from api_client import ApiClientError, get_model_rankings  # noqa: E402
from downloads import dataframe_csv_bytes, dict_json_bytes, metrics_dataframe  # noqa: E402
from src.advanced_analytics import (  # noqa: E402
    compute_dark_horse_score,
    compute_favorite_risk_score,
    compute_team_tiers,
)
from src.worldcup_data_loader import build_worldcup_data_catalog, load_worldcup_csv  # noqa: E402
from src.worldcup_historical_analytics import (  # noqa: E402
    build_discipline_analytics,
    build_goal_analytics,
    build_team_historical_profile,
    build_tournament_overview,
)
from src.wc2026_official_data import load_official_groups, load_team_aliases  # noqa: E402
from ui.components import info_callout, locked_feature_card, metric_card, plan_badge, section_header, upgrade_callout  # noqa: E402
from ui.layout import configure_page, render_page_header, render_sidebar  # noqa: E402


def _probability_frame(probabilities: dict[str, float], column_name: str) -> pd.DataFrame:
    return pd.DataFrame(
        [{"team": team, column_name: probability} for team, probability in probabilities.items()]
    ).sort_values(column_name, ascending=False)


configure_page()
render_sidebar()
render_page_header("Centro de Reportes", "Descarga tablas históricas, ratings y resultados de sesión.")
current_plan = normalize_plan(st.session_state.get("current_plan"))
plan_badge(current_plan)

if not can_access("advanced_reports", current_plan):
    locked_feature_card("Centro de Reportes", required_plan="Pro")
    st.stop()

section_header("Exportaciones Disponibles")
try:
    rankings = get_model_rankings(limit=200, eligible_only=False)
    rankings_df = pd.DataFrame(rankings.get("rankings", []))
except ApiClientError as exc:
    rankings_df = pd.DataFrame()
    st.warning(str(exc))

cols = st.columns(3)
with cols[0]:
    metric_card("Filas rankings", str(len(rankings_df)))
with cols[1]:
    metric_card("Último partido", "sí" if st.session_state.get("last_match_prediction") else "no")
with cols[2]:
    metric_card("Última sim Mundial", "sí" if st.session_state.get("last_world_cup_simulation") else "no")

if can_access("download_reports", current_plan):
    section_header("Datos Base")
    if not rankings_df.empty:
        dark_horses = st.session_state.get("advanced_dark_horses", compute_dark_horse_score(rankings_df))
        favorite_risk = st.session_state.get("advanced_favorite_risk", compute_favorite_risk_score(rankings_df))
        team_tiers = st.session_state.get("advanced_team_tiers", compute_team_tiers(rankings_df))
        st.download_button(
            "Descargar rankings CSV",
            data=dataframe_csv_bytes(rankings_df),
            file_name="wc2026_rankings_full.csv",
            mime="text/csv",
        )
        st.download_button(
            "Descargar rankings JSON",
            data=dict_json_bytes(rankings),
            file_name="wc2026_rankings_full.json",
            mime="application/json",
        )
        st.download_button(
            "Descargar dark horses CSV",
            data=dataframe_csv_bytes(dark_horses),
            file_name="wc2026_dark_horses.csv",
            mime="text/csv",
        )
        st.download_button(
            "Descargar riesgo favoritos CSV",
            data=dataframe_csv_bytes(favorite_risk),
            file_name="wc2026_favorite_risk.csv",
            mime="text/csv",
        )
        st.download_button(
            "Descargar tiers de selecciones CSV",
            data=dataframe_csv_bytes(team_tiers),
            file_name="wc2026_team_tiers.csv",
            mime="text/csv",
        )
        st.download_button(
            "Descargar model ratings v3 CSV",
            data=dataframe_csv_bytes(rankings_df),
            file_name="wc2026_model_ratings_v3.csv",
            mime="text/csv",
        )

    official_groups = load_official_groups()
    aliases = load_team_aliases()
    elo_path = PROJECT_ROOT / "data" / "processed" / "ratings" / "team_elo_ratings.csv"
    v3_path = PROJECT_ROOT / "data" / "processed" / "ratings" / "team_model_ratings_v3.csv"
    official_cols = st.columns(3)
    with official_cols[0]:
        st.download_button(
            "Descargar grupos oficiales CSV",
            data=dataframe_csv_bytes(official_groups),
            file_name="world_cup_2026_groups_official.csv",
            mime="text/csv",
        )
    with official_cols[1]:
        st.download_button(
            "Descargar aliases equipos CSV",
            data=dataframe_csv_bytes(aliases),
            file_name="team_name_aliases.csv",
            mime="text/csv",
        )
    with official_cols[2]:
        if elo_path.exists():
            st.download_button(
                "Descargar Elo ratings CSV",
                data=elo_path.read_bytes(),
                file_name="team_elo_ratings.csv",
                mime="text/csv",
            )
        if v3_path.exists():
            st.download_button(
                "Descargar team_model_ratings_v3 CSV",
                data=v3_path.read_bytes(),
                file_name="team_model_ratings_v3.csv",
                mime="text/csv",
            )

    section_header("Reportes Históricos")
    matches_df = load_worldcup_csv("matches")
    tournaments_df = load_worldcup_csv("tournaments")
    teams_df = load_worldcup_csv("teams")
    goals_df = load_worldcup_csv("goals")
    bookings_df = load_worldcup_csv("bookings")
    team_appearances_df = load_worldcup_csv("team_appearances")
    tournament_standings_df = load_worldcup_csv("tournament_standings")
    catalog = build_worldcup_data_catalog()
    tournament_overview = build_tournament_overview(matches_df, tournaments_df, teams_df)
    team_profiles = build_team_historical_profile(
        matches_df,
        teams_df=teams_df,
        goals_df=goals_df,
        team_appearances_df=team_appearances_df,
        tournament_standings_df=tournament_standings_df,
    )
    goal_analytics = build_goal_analytics(goals_df, matches_df=matches_df, teams_df=teams_df)
    discipline = build_discipline_analytics(bookings_df, matches_df=matches_df, teams_df=teams_df)
    historical_cols = st.columns(3)
    with historical_cols[0]:
        st.download_button("Descargar catálogo CSV", data=dataframe_csv_bytes(catalog), file_name="wc2026_catalogo_datasets.csv", mime="text/csv")
        st.download_button("Descargar resumen torneos CSV", data=dataframe_csv_bytes(tournament_overview), file_name="wc2026_resumen_torneos.csv", mime="text/csv")
    with historical_cols[1]:
        st.download_button("Descargar perfiles selecciones CSV", data=dataframe_csv_bytes(team_profiles), file_name="wc2026_perfiles_historicos.csv", mime="text/csv")
        st.download_button("Descargar goles por selección CSV", data=dataframe_csv_bytes(goal_analytics["goals_by_team"]), file_name="wc2026_goles_por_seleccion.csv", mime="text/csv")
    with historical_cols[2]:
        st.download_button("Descargar tarjetas por selección CSV", data=dataframe_csv_bytes(discipline["cards_by_team"]), file_name="wc2026_tarjetas_por_seleccion.csv", mime="text/csv")

    section_header("Reportes de Sesión")
    match_prediction = st.session_state.get("last_match_prediction")
    match_simulation = st.session_state.get("last_match_simulation")
    world_cup_summary = st.session_state.get("last_world_cup_simulation")
    custom_validation = st.session_state.get("last_custom_scenario_validation")
    group_analytics = st.session_state.get("last_group_analytics")

    if match_prediction:
        st.download_button(
            "Descargar última predicción JSON",
            data=dict_json_bytes(match_prediction),
            file_name="wc2026_last_match_prediction.json",
            mime="application/json",
        )
        st.download_button(
            "Descargar última predicción CSV",
            data=dataframe_csv_bytes(metrics_dataframe(match_prediction)),
            file_name="wc2026_last_match_prediction.csv",
            mime="text/csv",
        )
    else:
        info_callout("Sin predicción en sesión", "Ejecuta primero el Centro de Partido o Predictor.")

    if match_simulation:
        st.download_button(
            "Descargar última simulación de partido JSON",
            data=dict_json_bytes(match_simulation),
            file_name="wc2026_last_match_simulation.json",
            mime="application/json",
        )

    if world_cup_summary:
        st.download_button(
            "Descargar última simulación Mundial JSON",
            data=dict_json_bytes(world_cup_summary),
            file_name="wc2026_last_world_cup_simulation.json",
            mime="application/json",
        )
        if world_cup_summary.get("champion_probabilities"):
            champion_df = _probability_frame(
                world_cup_summary["champion_probabilities"],
                "champion_probability",
            )
        if world_cup_summary.get("group_winner_probabilities"):
            st.download_button(
                "Descargar probabilidades de ganar grupo CSV",
                data=dataframe_csv_bytes(_probability_frame(world_cup_summary["group_winner_probabilities"], "group_winner_probability")),
                file_name="wc2026_group_winner_probabilities.csv",
                mime="text/csv",
            )
        if world_cup_summary.get("round_of_32_probabilities"):
            st.download_button(
                "Descargar probabilidades por ronda CSV",
                data=dataframe_csv_bytes(_probability_frame(world_cup_summary["round_of_32_probabilities"], "round_of_32_probability")),
                file_name="wc2026_round_of_32_probabilities.csv",
                mime="text/csv",
            )
            st.download_button(
                "Descargar probabilidades de campeón CSV",
                data=dataframe_csv_bytes(champion_df),
                file_name="wc2026_last_champion_probabilities.csv",
                mime="text/csv",
            )

    if custom_validation:
        st.download_button(
            "Descargar última validación de escenario JSON",
            data=dict_json_bytes(custom_validation),
            file_name="wc2026_last_custom_scenario_validation.json",
            mime="application/json",
        )

    if group_analytics:
        group_strength = group_analytics.get("group_strength", pd.DataFrame())
        team_context = group_analytics.get("team_group_context", pd.DataFrame())
        st.download_button(
            "Descargar última dificultad de grupos CSV",
            data=dataframe_csv_bytes(group_strength),
            file_name="wc2026_last_group_difficulty.csv",
            mime="text/csv",
        )
        st.download_button(
            "Descargar último contexto de grupos CSV",
            data=dataframe_csv_bytes(team_context),
            file_name="wc2026_last_team_group_context.csv",
            mime="text/csv",
        )
else:
    upgrade_callout("download_reports")
