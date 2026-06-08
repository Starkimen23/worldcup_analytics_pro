"""Contexto del Torneo page."""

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

from access import normalize_plan  # noqa: E402
from downloads import dataframe_csv_bytes  # noqa: E402
from src.worldcup_data_loader import load_worldcup_csv  # noqa: E402
from src.worldcup_historical_analytics import (  # noqa: E402
    build_discipline_analytics,
    build_manager_analytics,
    build_stadium_host_analytics,
)
from ui.components import info_callout, metric_card, plan_badge, section_header  # noqa: E402
from ui.layout import configure_page, render_page_header, render_sidebar  # noqa: E402


configure_page()
render_sidebar()
render_page_header("Contexto del Torneo", "Disciplina, estadios, sedes, árbitros y managers desde datos históricos.")
plan_badge(normalize_plan(st.session_state.get("current_plan")))

bookings_df = load_worldcup_csv("bookings")
matches_df = load_worldcup_csv("matches")
teams_df = load_worldcup_csv("teams")
stadiums_df = load_worldcup_csv("stadiums")
host_countries_df = load_worldcup_csv("host_countries")
referees_df = load_worldcup_csv("referees")
referee_appearances_df = load_worldcup_csv("referee_appearances")
managers_df = load_worldcup_csv("managers")
manager_appearances_df = load_worldcup_csv("manager_appearances")

discipline = build_discipline_analytics(bookings_df, matches_df=matches_df, teams_df=teams_df)
venues = build_stadium_host_analytics(stadiums_df, matches_df=matches_df, host_countries_df=host_countries_df)
managers = build_manager_analytics(managers_df, manager_appearances_df=manager_appearances_df)

cols = st.columns(4)
with cols[0]:
    metric_card("Tarjetas registradas", f"{len(bookings_df):,}")
with cols[1]:
    metric_card("Estadios", f"{len(stadiums_df):,}")
with cols[2]:
    metric_card("Árbitros", f"{len(referees_df):,}")
with cols[3]:
    metric_card("Apariciones árbitro", f"{len(referee_appearances_df):,}")

section_header("Disciplina")
cards_by_tournament = discipline["cards_by_tournament"]
cards_by_team = discipline["cards_by_team"]
chart_cols = st.columns(2)
with chart_cols[0]:
    st.dataframe(cards_by_tournament.head(25), use_container_width=True, hide_index=True)
    if not cards_by_tournament.empty:
        st.plotly_chart(px.bar(cards_by_tournament.head(20), x="total_cards", y="tournament_name", orientation="h", title="Tarjetas por torneo"), use_container_width=True)
with chart_cols[1]:
    st.dataframe(cards_by_team.head(25), use_container_width=True, hide_index=True)
    if not cards_by_team.empty:
        st.plotly_chart(px.bar(cards_by_team.head(20), x="total_cards", y="team_name", orientation="h", title="Tarjetas por selección"), use_container_width=True)

section_header("Estadios y Sedes")
matches_by_stadium = venues["matches_by_stadium"]
matches_by_city = venues["matches_by_city"]
host_summary = venues["host_country_summary"]
venue_cols = st.columns(2)
with venue_cols[0]:
    st.dataframe(matches_by_stadium.head(30), use_container_width=True, hide_index=True)
    if not matches_by_stadium.empty:
        st.plotly_chart(px.bar(matches_by_stadium.head(20), x="matches", y="stadium_name", orientation="h", title="Partidos por estadio"), use_container_width=True)
with venue_cols[1]:
    if not matches_by_city.empty:
        st.dataframe(matches_by_city.head(30), use_container_width=True, hide_index=True)
    if not host_summary.empty:
        st.dataframe(host_summary, use_container_width=True, hide_index=True)

section_header("Árbitros y Managers")
if not referee_appearances_df.empty:
    referee_appearances_df["referee_name"] = (
        referee_appearances_df.get("given_name", "").astype(str).str.strip()
        + " "
        + referee_appearances_df.get("family_name", "").astype(str).str.strip()
    ).str.strip()
    referee_counts = referee_appearances_df.groupby(["referee_id", "referee_name", "country_name"], dropna=False).size().reset_index(name="matches")
    referee_counts = referee_counts.sort_values("matches", ascending=False)
    st.dataframe(referee_counts.head(30), use_container_width=True, hide_index=True)
else:
    info_callout("Árbitros no disponibles", "No se encontraron apariciones de árbitros en los CSV actuales.", kind="warning")

manager_appearances = managers["manager_appearances"]
if not manager_appearances.empty:
    st.dataframe(manager_appearances.head(30), use_container_width=True, hide_index=True)

st.download_button("Descargar tarjetas por selección CSV", data=dataframe_csv_bytes(cards_by_team), file_name="wc2026_tarjetas_por_seleccion.csv", mime="text/csv")
st.download_button("Descargar partidos por estadio CSV", data=dataframe_csv_bytes(matches_by_stadium), file_name="wc2026_partidos_por_estadio.csv", mime="text/csv")
