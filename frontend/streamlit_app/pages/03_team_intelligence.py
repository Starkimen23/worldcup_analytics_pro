"""Team Intelligence page."""

from __future__ import annotations

from pathlib import Path
import sys

import pandas as pd
import plotly.express as px
import streamlit as st

STREAMLIT_APP_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = Path(__file__).resolve().parents[3]
for path in (STREAMLIT_APP_DIR, PROJECT_ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from access import can_access, normalize_plan  # noqa: E402
from api_client import ApiClientError, get_model_rankings  # noqa: E402
from src.advanced_analytics import (  # noqa: E402
    compute_dark_horse_score,
    compute_favorite_risk_score,
    compute_team_tiers,
)
from src.fifa_ranking import normalize_team_name_for_fifa_merge  # noqa: E402
from src.team_adjustments import compute_adjusted_match_context, load_team_form_data  # noqa: E402
from src.wc2026_official_data import build_official_scenario, load_official_groups  # noqa: E402
from src.worldcup_data_loader import load_worldcup_csv  # noqa: E402
from src.worldcup_historical_analytics import build_team_historical_profile  # noqa: E402
from ui.charts import team_comparison_bar_chart, team_metric_radar_chart  # noqa: E402
from ui.components import (  # noqa: E402
    info_callout,
    locked_feature_card,
    metric_card,
    plan_badge,
    section_header,
)
from ui.layout import configure_page, render_page_header, render_sidebar  # noqa: E402


def _team_row(df: pd.DataFrame, team_name: str) -> dict:
    rows = df[df["model_team_name"] == team_name]
    if rows.empty:
        return {}
    return rows.iloc[0].where(pd.notna(rows.iloc[0]), None).to_dict()


def _metric_value(row: dict, key: str) -> str:
    value = row.get(key)
    if value is None:
        return "n/a"
    if isinstance(value, float):
        return f"{value:.2f}"
    return str(value)


def _analytics_row(df: pd.DataFrame, team_name: str) -> dict:
    if df.empty or "team_name" not in df.columns:
        return {}
    rows = df[df["team_name"] == team_name]
    if rows.empty:
        return {}
    return rows.iloc[0].where(pd.notna(rows.iloc[0]), None).to_dict()


def _official_group_context(team_name: str) -> dict:
    scenario = build_official_scenario(load_official_groups())
    scenario["_team_key"] = scenario["team_name"].map(normalize_team_name_for_fifa_merge)
    target_key = normalize_team_name_for_fifa_merge(team_name)
    rows = scenario[scenario["_team_key"] == target_key]
    if rows.empty:
        return {"group_name": None, "rivals": []}
    group_name = rows.iloc[0]["group_name"]
    rivals = scenario[
        (scenario["group_name"] == group_name) & (scenario["_team_key"] != target_key)
    ]["team_name"].tolist()
    return {"group_name": group_name, "rivals": rivals}


configure_page()
render_sidebar()
render_page_header("Inteligencia de Selección", "Perfil histórico, rating actual y comparación lado a lado.")
current_plan = normalize_plan(st.session_state.get("current_plan"))
plan_badge(current_plan)

if not can_access("team_intelligence", current_plan):
    locked_feature_card("Inteligencia de Selección", required_plan="Básico")
    st.stop()

try:
    rankings = get_model_rankings(limit=200, eligible_only=False)
except ApiClientError as exc:
    st.error(str(exc))
    st.stop()

df = pd.DataFrame(rankings.get("rankings", []))
if df.empty:
    st.warning("No team ratings available.")
    st.stop()

teams = df["model_team_name"].dropna().sort_values().tolist()
team_tiers = compute_team_tiers(df)
dark_horse_scores = compute_dark_horse_score(df)
favorite_risk_scores = compute_favorite_risk_score(df)
form_df = load_team_form_data()
historical_profiles = build_team_historical_profile(
    load_worldcup_csv("matches"),
    teams_df=load_worldcup_csv("teams"),
    goals_df=load_worldcup_csv("goals"),
    team_appearances_df=load_worldcup_csv("team_appearances"),
    tournament_standings_df=load_worldcup_csv("tournament_standings"),
)
selected_team = st.selectbox("Selecciona selección", teams, index=teams.index("France") if "France" in teams else 0)
team = _team_row(df, selected_team)
team.update(
    {
        "team_tier": _analytics_row(team_tiers, selected_team).get("team_tier"),
        "dark_horse_score": _analytics_row(dark_horse_scores, selected_team).get("dark_horse_score"),
        "dark_horse_label": _analytics_row(dark_horse_scores, selected_team).get("dark_horse_label"),
        "favorite_risk_score": _analytics_row(favorite_risk_scores, selected_team).get("favorite_risk_score"),
        "favorite_risk_label": _analytics_row(favorite_risk_scores, selected_team).get("favorite_risk_label"),
    }
)
historical_row = _analytics_row(historical_profiles, selected_team)

section_header("Snapshot de Selección", "Campos actuales del modelo y señales FIFA/históricas.")
cols = st.columns(4)
snapshot_metrics = [
    ("Selección", "model_team_name"),
    ("model_score_v3", "model_score_v3"),
    ("Elo rating", "elo_rating"),
    ("Elo rank", "elo_rank"),
    ("model_score_v2", "model_score_v2"),
    ("ranking_score", "ranking_score"),
    ("FIFA rank", "fifa_rank"),
    ("FIFA points", "fifa_points"),
    ("Fuerza histórica", "historical_strength_score"),
    ("Confiabilidad", "reliability_score"),
    ("Tamaño muestra", "sample_size_label"),
]
for index, (label, key) in enumerate(snapshot_metrics):
    with cols[index % 4]:
        metric_card(label, _metric_value(team, key))

info_cols = st.columns(3)
with info_cols[0]:
    metric_card("Elegible modelo", _metric_value(team, "is_model_eligible"))
with info_cols[1]:
    metric_card("Estado v2", _metric_value(team, "model_score_v2_status"))
with info_cols[2]:
    metric_card("Tier", _metric_value(team, "team_tier"))

official_context = _official_group_context(selected_team)
section_header("Grupo Oficial 2026", "Rivales de fase de grupos cargados localmente.")
official_cols = st.columns(3)
with official_cols[0]:
    metric_card("Grupo", str(official_context.get("group_name") or "No disponible"))
with official_cols[1]:
    metric_card("Rivales", ", ".join(official_context.get("rivals", [])) or "No disponible")
with official_cols[2]:
    metric_card("Estado ensemble", _metric_value(team, "model_score_v3_status"))

section_header("Componentes Ensemble V3", "FIFA, Elo, histórico y calidad de datos en escala 0-100.")
component_cols = st.columns(4)
with component_cols[0]:
    metric_card("Componente FIFA", _metric_value(team, "fifa_component"))
with component_cols[1]:
    metric_card("Componente Elo", _metric_value(team, "elo_component"))
with component_cols[2]:
    metric_card("Componente histórico", _metric_value(team, "historical_component"))
with component_cols[3]:
    metric_card("Calidad de datos", _metric_value(team, "data_quality_component"))

section_header("Señales Avanzadas", "Analítica derivada sobre ratings, confiabilidad y estado FIFA.")
advanced_cols = st.columns(4)
with advanced_cols[0]:
    metric_card("Tier", _metric_value(team, "team_tier"))
with advanced_cols[1]:
    metric_card("Dark horse score", _metric_value(team, "dark_horse_score"))
with advanced_cols[2]:
    metric_card("Etiqueta dark horse", _metric_value(team, "dark_horse_label"))
with advanced_cols[3]:
    metric_card("Riesgo favorito", _metric_value(team, "favorite_risk_label"))

section_header("Perfil Histórico Mundialista", "Calculado desde matches, team_appearances y tournament_standings.")
if historical_row:
    hist_cols = st.columns(4)
    historical_metrics = [
        ("Torneos jugados", "tournaments_played"),
        ("Partidos", "matches_played"),
        ("Victorias", "wins"),
        ("Empates", "draws"),
        ("Derrotas", "losses"),
        ("Goles a favor", "goals_for"),
        ("Goles en contra", "goals_against"),
        ("Win rate", "win_rate"),
        ("Goles/partido", "goals_per_match"),
        ("Títulos", "titles"),
        ("Finales", "finals_played"),
        ("Último Mundial", "last_tournament_year"),
    ]
    for index, (label, key) in enumerate(historical_metrics):
        with hist_cols[index % 4]:
            metric_card(label, _metric_value(historical_row, key))
    hist_bar = pd.DataFrame(
        [
            {"Métrica": "Victorias", "Valor": historical_row.get("wins", 0)},
            {"Métrica": "Empates", "Valor": historical_row.get("draws", 0)},
            {"Métrica": "Derrotas", "Valor": historical_row.get("losses", 0)},
            {"Métrica": "Goles a favor", "Valor": historical_row.get("goals_for", 0)},
            {"Métrica": "Goles en contra", "Valor": historical_row.get("goals_against", 0)},
        ]
    )
    st.plotly_chart(px.bar(hist_bar, x="Métrica", y="Valor", title=f"Histórico mundialista: {selected_team}"), use_container_width=True)
else:
    info_callout("Métrica no disponible", "Esta selección no tiene perfil histórico calculable con los CSV actuales.", kind="warning")

radar_metrics = {
    "model_score_v3": team.get("model_score_v3"),
    "model_score_v2": team.get("model_score_v2"),
    "Elo": team.get("elo_component"),
    "ranking_score": team.get("ranking_score"),
    "historical": team.get("historical_strength_score"),
    "reliability": (team.get("reliability_score") or 0) * 100 if team.get("reliability_score") is not None else None,
    "FIFA current": team.get("fifa_current_strength_score"),
}
st.plotly_chart(team_metric_radar_chart(selected_team, radar_metrics), use_container_width=True)

section_header("Tabla de Métricas")
preferred_columns = [
    "model_team_name",
    "model_score_v3",
    "model_score_v3_rank",
    "model_score_v3_status",
    "elo_rating",
    "elo_rank",
    "fifa_component",
    "elo_component",
    "historical_component",
    "data_quality_component",
    "model_score_v2",
    "model_tier_v2",
    "ranking_score",
    "adjusted_power_rating",
    "reliability_score",
    "sample_size_label",
    "is_model_eligible",
    "fifa_rank",
    "fifa_points",
    "fifa_match_status",
    "model_score_v2_status",
    "team_tier",
    "dark_horse_score",
    "dark_horse_label",
    "favorite_risk_score",
    "favorite_risk_label",
]
st.dataframe(pd.DataFrame([team])[[column for column in preferred_columns if column in team]], use_container_width=True, hide_index=True)

section_header("Comparar con otra selección")
default_compare = "Brazil" if selected_team != "Brazil" and "Brazil" in teams else teams[0]
comparison_team = st.selectbox("Selección comparativa", teams, index=teams.index(default_compare))
other = _team_row(df, comparison_team)
other.update(
    {
        "team_tier": _analytics_row(team_tiers, comparison_team).get("team_tier"),
        "dark_horse_score": _analytics_row(dark_horse_scores, comparison_team).get("dark_horse_score"),
        "dark_horse_label": _analytics_row(dark_horse_scores, comparison_team).get("dark_horse_label"),
        "favorite_risk_score": _analytics_row(favorite_risk_scores, comparison_team).get("favorite_risk_score"),
        "favorite_risk_label": _analytics_row(favorite_risk_scores, comparison_team).get("favorite_risk_label"),
    }
)

context = compute_adjusted_match_context(selected_team, comparison_team, df, form_df)
section_header("Contexto Manual de Forma", "Campos opcionales desde data/external/team_form/team_form_manual.csv.")
st.dataframe(pd.DataFrame([context]), use_container_width=True, hide_index=True)

other_historical = _analytics_row(historical_profiles, comparison_team)
if historical_row and other_historical:
    hist_comparison = pd.DataFrame(
        [
            {"Selección": selected_team, **historical_row},
            {"Selección": comparison_team, **other_historical},
        ]
    )
    compare_columns = [
        "Selección",
        "tournaments_played",
        "matches_played",
        "wins",
        "draws",
        "losses",
        "goals_for",
        "goals_against",
        "win_rate",
        "titles",
    ]
    st.dataframe(hist_comparison[[column for column in compare_columns if column in hist_comparison.columns]], use_container_width=True, hide_index=True)

comparison_cols = st.columns(2)
with comparison_cols[0]:
    st.subheader(selected_team)
    st.dataframe(pd.DataFrame([team])[[column for column in preferred_columns if column in team]], use_container_width=True, hide_index=True)
with comparison_cols[1]:
    st.subheader(comparison_team)
    st.dataframe(pd.DataFrame([other])[[column for column in preferred_columns if column in other]], use_container_width=True, hide_index=True)

st.plotly_chart(team_comparison_bar_chart(team, other), use_container_width=True)

info_callout(
    "Interpretación",
    "model_score_v2 es FIFA-heavy y orientado a forecast. ranking_score es histórico interno. FIFA rank/points son campos oficiales externos cuando existen.",
    kind="info",
)
