"""Dashboard Pro overview page."""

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

from api_client import ApiClientError, get_model_rankings, health_check  # noqa: E402
from access import can_access, normalize_plan  # noqa: E402
from downloads import dataframe_csv_bytes  # noqa: E402
from src.advanced_analytics import (  # noqa: E402
    compute_dark_horse_score,
    compute_favorite_risk_score,
    compute_team_tiers,
)
from src.group_analytics import compute_group_strength  # noqa: E402
from src.wc2026_official_data import build_official_scenario, load_official_groups  # noqa: E402
from src.worldcup_data_loader import (  # noqa: E402
    build_worldcup_data_catalog,
    load_worldcup_csv,
    validate_worldcup_data_integrity,
)
from src.worldcup_historical_analytics import (  # noqa: E402
    build_goal_analytics,
    build_team_historical_profile,
    build_tournament_overview,
)
from ui.charts import ranking_bar_chart  # noqa: E402
from ui.components import (  # noqa: E402
    api_status_card,
    disclaimer_box,
    hero_header,
    info_callout,
    metric_card,
    plan_badge,
    section_header,
    upgrade_callout,
)
from ui.layout import configure_page, render_sidebar  # noqa: E402


def _rating_file_label() -> str:
    for filename in (
        "team_model_ratings_v3.csv",
        "team_model_ratings_v2.csv",
        "team_model_ratings_with_fifa.csv",
        "team_model_ratings.csv",
    ):
        if (PROJECT_ROOT / "data" / "processed" / "ratings" / filename).exists():
            return filename
    return "not found"


def _safe_count(df: pd.DataFrame, column: str, value: str | bool) -> int:
    if column not in df.columns:
        return 0
    return int((df[column] == value).sum())


configure_page()
render_sidebar()
current_plan = normalize_plan(st.session_state.get("current_plan"))

hero_header(
    "WC2026 Analytics Pro",
    "Plataforma de análisis predictivo, simulación Monte Carlo y escenarios personalizados para el Mundial 2026",
    badge="Dashboard Ejecutivo",
)
plan_badge(current_plan)

try:
    status = health_check()
    rankings_response = get_model_rankings(limit=200, eligible_only=False)
except ApiClientError as exc:
    st.error(str(exc))
    st.stop()

rankings_df = pd.DataFrame(rankings_response.get("rankings", []))
api_status_card(status)
data_catalog = build_worldcup_data_catalog()
data_integrity = validate_worldcup_data_integrity()
matches_df = load_worldcup_csv("matches")
tournaments_df = load_worldcup_csv("tournaments")
teams_df = load_worldcup_csv("teams")
goals_df = load_worldcup_csv("goals")
team_appearances_df = load_worldcup_csv("team_appearances")
tournament_standings_df = load_worldcup_csv("tournament_standings")
tournament_overview = build_tournament_overview(matches_df, tournaments_df, teams_df)
team_profiles = build_team_historical_profile(
    matches_df,
    teams_df=teams_df,
    goals_df=goals_df,
    team_appearances_df=team_appearances_df,
    tournament_standings_df=tournament_standings_df,
)
goal_analytics = build_goal_analytics(goals_df, matches_df=matches_df, teams_df=teams_df)

total_teams = len(rankings_df)
fifa_enhanced = _safe_count(rankings_df, "model_score_v2_status", "fifa_enhanced")
historical_fallback = int(
    rankings_df.get("model_score_v2_status", pd.Series(dtype="object"))
    .astype(str)
    .str.contains("fallback", case=False, na=False)
    .sum()
) if not rankings_df.empty else 0
full_ensemble = _safe_count(rankings_df, "model_score_v3_status", "full_ensemble")
elo_coverage = int(rankings_df.get("elo_rating", pd.Series(dtype="float")).notna().sum()) if not rankings_df.empty else 0
official_groups = load_official_groups()
official_scenario = build_official_scenario(official_groups)
official_group_strength = compute_group_strength(official_scenario, rankings_df)

metric_cols = st.columns(4)
with metric_cols[0]:
    metric_card("CSVs históricos cargados", str(data_integrity["files_present"]))
with metric_cols[1]:
    metric_card("Partidos históricos", str(data_integrity["match_count"]))
with metric_cols[2]:
    metric_card("Torneos disponibles", str(data_integrity["tournament_count"]))
with metric_cols[3]:
    metric_card("Selecciones históricas", str(data_integrity["team_count"]))

metric_cols_2 = st.columns(4)
with metric_cols_2[0]:
    metric_card("Goles registrados", str(len(goals_df)))
with metric_cols_2[1]:
    metric_card("Jugadores registrados", str(len(load_worldcup_csv("players"))))
with metric_cols_2[2]:
    metric_card("Modelo recomendado", "ensemble_v3")
with metric_cols_2[3]:
    metric_card("Full ensemble", str(full_ensemble))

metric_cols_3 = st.columns(4)
with metric_cols_3[0]:
    metric_card("Archivo de ratings", _rating_file_label())
with metric_cols_3[1]:
    metric_card("Cobertura Elo", str(elo_coverage))
with metric_cols_3[2]:
    metric_card("Grupos oficiales", str(official_groups["group_name"].nunique()))
with metric_cols_3[3]:
    metric_card("Equipos oficiales", str(len(official_groups)))

section_header("Calidad de Datos", "Inventario real de CSVs históricos disponibles en data/raw.")
quality_cols = st.columns(4)
with quality_cols[0]:
    metric_card("Archivos encontrados", str(data_integrity["files_present"]))
with quality_cols[1]:
    metric_card("Archivos faltantes", str(len(data_integrity["missing_files"])))
with quality_cols[2]:
    metric_card("Rango de años", f"{data_integrity['year_min']} - {data_integrity['year_max']}")
with quality_cols[3]:
    metric_card("Filas totales", f"{data_integrity['total_rows']:,}")
if data_integrity["warnings"]:
    st.warning("\n".join(f"- {warning}" for warning in data_integrity["warnings"]))

section_header("Gráficas Históricas", "Torneos, goles y selecciones a partir de CSVs raw.")
chart_cols = st.columns(2)
with chart_cols[0]:
    st.plotly_chart(
        px.bar(tournament_overview, x="year", y="goals_total", title="Goles por torneo"),
        use_container_width=True,
    )
with chart_cols[1]:
    st.plotly_chart(
        px.bar(tournament_overview, x="year", y="matches_count", title="Partidos por torneo"),
        use_container_width=True,
    )
chart_cols_2 = st.columns(2)
with chart_cols_2[0]:
    st.plotly_chart(
        px.line(tournament_overview, x="year", y="goals_per_match", markers=True, title="Goles por partido por torneo"),
        use_container_width=True,
    )
with chart_cols_2[1]:
    top_matches = team_profiles.sort_values("matches_played", ascending=False).head(10)
    st.plotly_chart(
        px.bar(top_matches, x="matches_played", y="team_name", orientation="h", title="Top 10 selecciones por partidos"),
        use_container_width=True,
    )

chart_cols_3 = st.columns(2)
with chart_cols_3[0]:
    st.plotly_chart(
        px.bar(goal_analytics["goals_by_team"].head(10), x="goals", y="team_name", orientation="h", title="Top 10 selecciones por goles"),
        use_container_width=True,
    )
with chart_cols_3[1]:
    metric_for_chart = "model_score_v3" if "model_score_v3" in rankings_df.columns else "model_score_v2" if "model_score_v2" in rankings_df.columns else "ranking_score"
    st.plotly_chart(
        ranking_bar_chart(rankings_df.sort_values(metric_for_chart, ascending=False).to_dict("records"), limit=10, metric=metric_for_chart),
        use_container_width=True,
    )

if rankings_df.empty:
    st.warning("No rankings returned.")
    st.stop()

metric = "model_score_v3" if "model_score_v3" in rankings_df.columns else "model_score_v2" if "model_score_v2" in rankings_df.columns else "ranking_score"
rankings_df[metric] = pd.to_numeric(rankings_df[metric], errors="coerce")
top_teams = rankings_df.sort_values(metric, ascending=False, na_position="last").head(10)
team_tiers = compute_team_tiers(rankings_df)
dark_horse_scores = compute_dark_horse_score(rankings_df)
favorite_risk_scores = compute_favorite_risk_score(rankings_df)
st.session_state["advanced_team_tiers"] = team_tiers
st.session_state["advanced_dark_horses"] = dark_horse_scores
st.session_state["advanced_favorite_risk"] = favorite_risk_scores

section_header("Top Contenders 2026", f"Top 10 por {metric}.")
st.dataframe(top_teams, use_container_width=True, hide_index=True)

section_header("Grupos Oficiales Mundial 2026", "Grupos A-L cargados como dato externo local.")
group_cols = st.columns(3)
for index, (group_name, group_df) in enumerate(official_groups.groupby("group_name", sort=True)):
    with group_cols[index % 3]:
        st.caption(group_name)
        st.dataframe(
            group_df[["draw_position", "team_name", "confederation", "is_host"]],
            use_container_width=True,
            hide_index=True,
        )

section_header("Dificultad de Grupos Oficiales", "Indice calculado con ratings actuales disponibles.")
st.dataframe(official_group_strength, use_container_width=True, hide_index=True)

section_header("Catálogo de Datasets", "Resumen de tablas históricas detectadas.")
st.dataframe(data_catalog, use_container_width=True, hide_index=True)

section_header("Niveles de Selecciones", "Tiers actuales generados desde model_score_v2.")
tier_cols = st.columns(2)
with tier_cols[0]:
    st.dataframe(team_tiers.head(20), use_container_width=True, hide_index=True)
with tier_cols[1]:
    tier_counts = team_tiers["team_tier"].value_counts().reset_index()
    tier_counts.columns = ["team_tier", "teams"]
    st.dataframe(tier_counts, use_container_width=True, hide_index=True)

section_header("Dark Horses", "Selecciones con upside por momento actual, confiabilidad y brecha histórica.")
st.dataframe(
    dark_horse_scores[
        dark_horse_scores["dark_horse_label"].isin(["Elite contender", "Strong dark horse", "Moderate upside"])
    ].head(12),
    use_container_width=True,
    hide_index=True,
)

section_header("Riesgo de Favoritos", "Favoritos con señales de baja muestra, fallback histórico o menor confiabilidad.")
st.dataframe(
    favorite_risk_scores[favorite_risk_scores["favorite_risk_label"] != "Not a favorite"].head(12),
    use_container_width=True,
    hide_index=True,
)

section_header("Panel de Calidad del Modelo")
q1, q2, q3 = st.columns(3)
with q1:
    st.caption("Etiquetas de muestra")
    if "sample_size_label" in rankings_df.columns:
        st.dataframe(rankings_df["sample_size_label"].value_counts().reset_index(), use_container_width=True, hide_index=True)
with q2:
    st.caption("Elegibilidad del modelo")
    if "is_model_eligible" in rankings_df.columns:
        st.dataframe(rankings_df["is_model_eligible"].value_counts().reset_index(), use_container_width=True, hide_index=True)
with q3:
    st.caption("Estado FIFA v2")
    if "model_score_v2_status" in rankings_df.columns:
        st.dataframe(rankings_df["model_score_v2_status"].value_counts().reset_index(), use_container_width=True, hide_index=True)

section_header("Acciones Rápidas")
action_cols = st.columns(4)
with action_cols[0]:
    info_callout("Centro de Partido", "Abre el Centro de Partido para comparar selecciones y versiones de modelo.")
with action_cols[1]:
    info_callout("Simulador Mundial 2026", "Ejecuta el motor sample de formato 48 selecciones.")
with action_cols[2]:
    info_callout("Constructor de Escenarios", "Sube y valida escenarios personalizados de 48 selecciones.")
with action_cols[3]:
    if can_access("download_reports", current_plan):
        st.download_button(
            "Descargar rankings CSV",
            data=dataframe_csv_bytes(rankings_df),
            file_name="wc2026_dashboard_rankings.csv",
            mime="text/csv",
        )
    else:
        upgrade_callout("download_reports")

disclaimer_box(rankings_response.get("disclaimer", ""))
