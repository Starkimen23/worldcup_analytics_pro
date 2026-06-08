"""Goles y Jugadores page."""

from __future__ import annotations

from pathlib import Path
import sys

import plotly.express as px
import streamlit as st

STREAMLIT_APP_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = Path(__file__).resolve().parents[3]
for path in (STREAMLIT_APP_DIR, PROJECT_ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from downloads import dataframe_csv_bytes  # noqa: E402
from src.worldcup_data_loader import load_worldcup_csv  # noqa: E402
from src.worldcup_historical_analytics import build_goal_analytics, build_player_analytics  # noqa: E402
from ui.components import info_callout, metric_card, plan_badge, section_header  # noqa: E402
from ui.layout import configure_page, render_page_header, render_sidebar  # noqa: E402
from access import normalize_plan  # noqa: E402


configure_page()
render_sidebar()
render_page_header("Goles y Jugadores", "Análisis histórico de goles, jugadores, apariciones y plantillas.")
plan_badge(normalize_plan(st.session_state.get("current_plan")))

goals_df = load_worldcup_csv("goals")
players_df = load_worldcup_csv("players")
player_appearances_df = load_worldcup_csv("player_appearances")
squads_df = load_worldcup_csv("squads")
matches_df = load_worldcup_csv("matches")
teams_df = load_worldcup_csv("teams")

goal_analytics = build_goal_analytics(goals_df, matches_df=matches_df, players_df=players_df, teams_df=teams_df)
player_analytics = build_player_analytics(
    players_df,
    player_appearances_df=player_appearances_df,
    goals_df=goals_df,
    squads_df=squads_df,
)

cols = st.columns(4)
with cols[0]:
    metric_card("Goles registrados", f"{len(goals_df):,}")
with cols[1]:
    metric_card("Jugadores", f"{len(players_df):,}")
with cols[2]:
    metric_card("Apariciones jugador", f"{len(player_appearances_df):,}")
with cols[3]:
    metric_card("Registros squad", f"{len(squads_df):,}")

section_header("Top Goleadores Históricos")
top_scorers = goal_analytics["top_scorers"]
st.dataframe(top_scorers.head(30), use_container_width=True, hide_index=True)
if not top_scorers.empty:
    st.plotly_chart(px.bar(top_scorers.head(15), x="goals", y="player_name", orientation="h", title="Top 15 goleadores"), use_container_width=True)

section_header("Goles por Torneo y Selección")
chart_cols = st.columns(2)
with chart_cols[0]:
    goals_by_tournament = goal_analytics["goals_by_tournament"]
    st.dataframe(goals_by_tournament.head(30), use_container_width=True, hide_index=True)
    if not goals_by_tournament.empty:
        st.plotly_chart(px.bar(goals_by_tournament.head(20), x="goals", y="tournament_name", orientation="h", title="Goles por torneo"), use_container_width=True)
with chart_cols[1]:
    goals_by_team = goal_analytics["goals_by_team"]
    st.dataframe(goals_by_team.head(30), use_container_width=True, hide_index=True)
    if not goals_by_team.empty:
        st.plotly_chart(px.bar(goals_by_team.head(20), x="goals", y="team_name", orientation="h", title="Goles por selección"), use_container_width=True)

section_header("Distribución por Minuto y Tipo de Gol")
dist_cols = st.columns(2)
with dist_cols[0]:
    minute_distribution = goal_analytics["minute_distribution"]
    if minute_distribution.empty:
        info_callout("No disponible", "La distribución por minuto no está disponible con las columnas actuales.", kind="warning")
    else:
        st.plotly_chart(px.bar(minute_distribution, x="minute_bucket", y="goals", title="Goles por tramo de minuto"), use_container_width=True)
with dist_cols[1]:
    goal_type_distribution = goal_analytics["goal_type_distribution"]
    if goal_type_distribution.empty:
        info_callout("No disponible", "La distribución de tipo de gol no está disponible con las columnas actuales.", kind="warning")
    else:
        st.dataframe(goal_type_distribution, use_container_width=True, hide_index=True)

section_header("Jugadores y Apariciones")
appearance_players = player_analytics["top_appearance_players"]
player_goals = player_analytics["player_goals"]
players_by_country = player_analytics["players_by_country"]
st.dataframe(appearance_players.head(30), use_container_width=True, hide_index=True)
if not appearance_players.empty:
    st.plotly_chart(px.bar(appearance_players.head(15), x="appearances", y="player_name", orientation="h", title="Jugadores con más apariciones"), use_container_width=True)
if not players_by_country.empty:
    st.dataframe(players_by_country.head(30), use_container_width=True, hide_index=True)

st.download_button("Descargar top goleadores CSV", data=dataframe_csv_bytes(top_scorers), file_name="wc2026_top_goleadores.csv", mime="text/csv")
st.download_button("Descargar goles por selección CSV", data=dataframe_csv_bytes(goal_analytics["goals_by_team"]), file_name="wc2026_goles_por_seleccion.csv", mime="text/csv")
