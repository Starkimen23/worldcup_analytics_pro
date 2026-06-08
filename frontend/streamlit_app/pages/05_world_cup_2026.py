"""Simulador oficial Mundial 2026 y constructor de escenarios."""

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
from api_client import ApiClientError, get_model_rankings, simulate_world_cup_2026_custom, simulate_world_cup_2026_official  # noqa: E402
from downloads import dataframe_csv_bytes, dict_json_bytes  # noqa: E402
from src.fifa_ranking import normalize_team_name_for_fifa_merge  # noqa: E402
from src.group_analytics import compute_group_strength, compute_team_group_context  # noqa: E402
from src.scenario_builder import (  # noqa: E402
    build_empty_world_cup_2026_template,
    get_required_scenario_columns,
    normalize_scenario_df,
    scenario_to_csv_bytes,
    validate_scenario_against_ratings,
    validate_scenario_format,
)
from src.wc2026_official_data import build_official_scenario, load_official_groups, validate_official_groups  # noqa: E402
from ui.charts import champion_probability_chart, phase_probability_chart  # noqa: E402
from ui.components import (  # noqa: E402
    disclaimer_box,
    info_callout,
    locked_feature_card,
    metric_card,
    plan_badge,
    pro_badge,
    section_header,
    upgrade_callout,
)
from ui.layout import configure_page, render_page_header, render_sidebar  # noqa: E402


MODEL_LABELS = {
    "ensemble_v3": "ensemble_v3 - Ensemble profesional FIFA + Elo + historico",
    "fifa_weighted_v2": "fifa_weighted_v2 - Forecast de forma actual",
    "baseline_v1": "baseline_v1 - Benchmark historico",
}
ROUND_KEYS = {
    "Ronda de 32": "Round of 32",
    "Octavos": "Round of 16",
    "Cuartos": "Quarter-finals",
    "Semifinales": "Semi-finals",
    "Final": "Final",
}


def _ratings_df() -> pd.DataFrame:
    response = get_model_rankings(limit=500, eligible_only=False)
    return pd.DataFrame(response.get("rankings", []))


def _model_selector(key: str) -> str:
    return st.selectbox(
        "Version de modelo",
        ["ensemble_v3", "fifa_weighted_v2", "baseline_v1"],
        index=0,
        format_func=lambda value: MODEL_LABELS[value],
        key=key,
        help="ensemble_v3 es el modelo premium recomendado; fifa_weighted_v2 queda como modelo estable y baseline_v1 como benchmark historico.",
    )


def _probability_frame(probabilities: dict[str, float], column_name: str) -> pd.DataFrame:
    return (
        pd.DataFrame([{"seleccion": team, column_name: value} for team, value in probabilities.items()])
        .sort_values(column_name, ascending=False)
        .reset_index(drop=True)
    )


def _merge_official_groups_with_ratings(groups_df: pd.DataFrame, ratings_df: pd.DataFrame) -> pd.DataFrame:
    scenario = build_official_scenario(groups_df)
    ratings = ratings_df.copy()
    name_column = "model_team_name" if "model_team_name" in ratings.columns else "team_name"
    ratings["_team_key"] = ratings[name_column].map(normalize_team_name_for_fifa_merge)
    scenario["_team_key"] = scenario["team_name"].map(normalize_team_name_for_fifa_merge)
    merged = scenario.merge(ratings.drop_duplicates("_team_key"), on="_team_key", how="left", suffixes=("", "_rating"))
    display = "original_team_name" if "original_team_name" in merged.columns else "team_name"
    merged["seleccion"] = merged[display].combine_first(merged["team_name"])
    return merged.drop(columns=["_team_key"], errors="ignore")


def _render_official_group_cards(groups_with_ratings: pd.DataFrame, summary: dict | None = None) -> None:
    group_winner_probs = (summary or {}).get("group_winner_probabilities", {})
    for group_name, group_df in groups_with_ratings.groupby("group_name", sort=True):
        with st.expander(group_name, expanded=group_name in {"Group A", "Group B", "Group C"}):
            table = group_df[
                [
                    "draw_position",
                    "seleccion",
                    "confederation",
                    "is_host",
                    "fifa_rank",
                    "fifa_points",
                    "elo_rating",
                    "model_score_v3",
                ]
            ].copy()
            table["prob_ganar_grupo"] = table["team_name"].map(group_winner_probs).fillna(
                table["seleccion"].map(group_winner_probs)
            )
            st.dataframe(table, use_container_width=True, hide_index=True)


def _render_probability_section(title: str, probabilities: dict[str, float], column_name: str, limit: int = 20) -> None:
    if not probabilities:
        info_callout(title, "Aun no hay datos disponibles para esta probabilidad.", kind="info")
        return
    section_header(title)
    df = _probability_frame(probabilities, column_name)
    st.dataframe(df.head(limit), use_container_width=True, hide_index=True)
    chart = champion_probability_chart(probabilities, limit=limit) if "campeon" in column_name else phase_probability_chart(probabilities, title, limit=limit)
    st.plotly_chart(chart, use_container_width=True)


def _latest_summary() -> dict | None:
    return st.session_state.get("last_official_world_cup_simulation")


def _render_round(round_label: str) -> None:
    summary = _latest_summary()
    if not summary:
        info_callout(round_label, "Ejecuta primero una simulacion oficial para ver esta ronda.", kind="info")
        return
    knockout = pd.DataFrame(summary.get("latest_knockout_results", []))
    if knockout.empty:
        info_callout(round_label, "La ultima simulacion no devolvio llaves de eliminacion directa.", kind="warning")
        return
    rows = knockout[knockout["round_name"] == ROUND_KEYS[round_label]].copy()
    if rows.empty:
        info_callout(round_label, "No hay partidos disponibles para esta ronda.", kind="info")
        return
    st.dataframe(rows, use_container_width=True, hide_index=True)


def _run_official_simulation(current_plan: str) -> None:
    if not can_access("world_cup_simulation", current_plan):
        locked_feature_card("Simulador oficial Mundial 2026", required_plan="Pro")
        return

    cols = st.columns(4)
    n_tournaments = cols[0].slider("Torneos", min_value=10, max_value=1000, value=100, step=10)
    n_match_simulations = cols[1].slider("Simulaciones por partido", min_value=50, max_value=5000, value=500, step=50)
    random_seed = cols[2].number_input("Semilla", min_value=0, value=42, step=1)
    model_version = cols[3].selectbox(
        "Modelo",
        ["ensemble_v3", "fifa_weighted_v2", "baseline_v1"],
        index=0,
        format_func=lambda value: MODEL_LABELS[value],
    )
    if st.button("Simular Mundial oficial 2026", type="primary"):
        try:
            summary = simulate_world_cup_2026_official(
                n_tournaments=n_tournaments,
                n_match_simulations=n_match_simulations,
                random_seed=int(random_seed),
                model_version=model_version,
            )
        except ApiClientError as exc:
            st.error(str(exc))
            st.stop()
        st.session_state["last_official_world_cup_simulation"] = summary
        st.session_state["last_world_cup_simulation"] = summary
        st.success("Simulacion oficial completada.")


def _render_custom_builder(current_plan: str, ratings_df: pd.DataFrame) -> None:
    if not can_access("custom_scenario_builder", current_plan):
        locked_feature_card("Constructor de escenarios", required_plan="Pro")
        return

    uploaded_file = st.file_uploader("Subir CSV de escenario custom", type=["csv"])
    if uploaded_file is None:
        info_callout("Clonar grupos oficiales", "Puedes descargar el template en la pestaña de ayuda, editarlo y subirlo aqui.", kind="info")
        return

    try:
        scenario_df = normalize_scenario_df(pd.read_csv(uploaded_file))
    except Exception as exc:  # noqa: BLE001
        st.error(f"No se pudo leer el CSV: {exc}")
        return

    st.dataframe(scenario_df.head(60), use_container_width=True, hide_index=True)
    validation = validate_scenario_format(scenario_df)
    st.session_state["last_custom_scenario_validation"] = validation
    if validation["is_valid"]:
        st.success("Escenario valido: 48 selecciones, 12 grupos y 4 equipos por grupo.")
    else:
        st.error("Escenario invalido.")
        for error in validation["errors"]:
            st.error(error)
    if validation["warnings"]:
        st.warning("\n".join(validation["warnings"]))

    quality = validate_scenario_against_ratings(scenario_df, ratings_df)
    qcols = st.columns(4)
    qcols[0].metric("Encontrados", len(quality["teams_found"]))
    qcols[1].metric("No encontrados", len(quality["teams_missing"]))
    qcols[2].metric("FIFA-enhanced", quality.get("fifa_enhanced_count", 0))
    qcols[3].metric("Fallback historico", len(quality.get("historical_fallback_teams", [])))
    if quality["teams_missing"]:
        st.warning("Equipos no encontrados en ratings: " + ", ".join(quality["teams_missing"]))

    group_strength = compute_group_strength(scenario_df, ratings_df)
    team_context = compute_team_group_context(scenario_df, ratings_df)
    st.session_state["last_group_analytics"] = {"group_strength": group_strength, "team_group_context": team_context}
    st.dataframe(group_strength, use_container_width=True, hide_index=True)

    cols = st.columns(4)
    n_tournaments = cols[0].slider("Torneos custom", 10, 500, 50, 10)
    n_match_simulations = cols[1].slider("Simulaciones custom", 50, 1000, 200, 50)
    random_seed = cols[2].number_input("Semilla custom", min_value=0, value=42, step=1)
    model_version = cols[3].selectbox("Modelo custom", ["ensemble_v3", "fifa_weighted_v2", "baseline_v1"], format_func=lambda value: MODEL_LABELS[value])

    if can_access("download_reports", current_plan):
        st.download_button("Descargar escenario CSV", scenario_to_csv_bytes(scenario_df), "wc2026_custom_scenario.csv", "text/csv")

    if validation["is_valid"] and st.button("Simular escenario custom", type="primary"):
        try:
            summary = simulate_world_cup_2026_custom(
                teams=scenario_df.to_dict("records"),
                n_tournaments=n_tournaments,
                n_match_simulations=n_match_simulations,
                random_seed=int(random_seed),
                model_version=model_version,
            )
        except ApiClientError as exc:
            st.error(str(exc))
            return
        st.session_state["last_custom_scenario_summary"] = summary
        st.session_state["last_world_cup_simulation"] = summary
        st.success("Escenario custom simulado.")
        _render_probability_section("Probabilidades de campeon custom", summary.get("champion_probabilities", {}), "probabilidad_campeon")


configure_page()
render_sidebar()
render_page_header(
    "Simulador Mundial 2026",
    "Grupos oficiales, simulacion grupo por grupo, llaves y constructor de escenarios.",
)
pro_badge("Official groups + ensemble_v3")
current_plan = normalize_plan(st.session_state.get("current_plan"))
plan_badge(current_plan)

groups_df = load_official_groups()
official_validation = validate_official_groups(groups_df)
try:
    ratings_df = _ratings_df()
except ApiClientError as exc:
    st.error(str(exc))
    st.stop()
groups_with_ratings = _merge_official_groups_with_ratings(groups_df, ratings_df)

info_callout(
    "Grupos oficiales cargados localmente",
    "La plataforma usa los 12 grupos A-L indicados para el Mundial 2026. Si el bracket oficial completo no esta cargado, la fase knockout usa una aproximacion deterministica documentada.",
    kind="info",
)

tabs = st.tabs(
    [
        "Grupos Oficiales",
        "Simulacion Grupo por Grupo",
        "Ronda de 32",
        "Octavos",
        "Cuartos",
        "Semifinales",
        "Final",
        "Probabilidades",
        "Constructor de Escenarios",
    ]
)

with tabs[0]:
    section_header("Grupos Oficiales A-L")
    vcols = st.columns(4)
    vcols[0].metric("Equipos", official_validation["team_count"])
    vcols[1].metric("Grupos", official_validation["group_count"])
    vcols[2].metric("Formato valido", str(official_validation["is_valid"]))
    vcols[3].metric("Modelo recomendado", "ensemble_v3")
    if official_validation["errors"]:
        st.error("\n".join(official_validation["errors"]))
    _render_official_group_cards(groups_with_ratings, _latest_summary())
    if can_access("download_reports", current_plan):
        st.download_button(
            "Descargar grupos oficiales CSV",
            dataframe_csv_bytes(groups_df),
            "world_cup_2026_groups_official.csv",
            "text/csv",
        )

with tabs[1]:
    section_header("Simulacion Grupo por Grupo")
    _run_official_simulation(current_plan)
    summary = _latest_summary()
    selected_group = st.selectbox("Selecciona grupo", sorted(groups_df["group_name"].unique()))
    if summary:
        standings = pd.DataFrame(summary.get("latest_group_standings", []))
        group_results = pd.DataFrame(summary.get("latest_group_results", []))
        if not standings.empty:
            st.dataframe(standings[standings["group_name"] == selected_group], use_container_width=True, hide_index=True)
        if not group_results.empty:
            st.dataframe(group_results[group_results["group_name"] == selected_group], use_container_width=True, hide_index=True)
        _render_probability_section("Probabilidad de ganar grupo", summary.get("group_winner_probabilities", {}), "probabilidad_ganar_grupo", limit=30)
        _render_probability_section("Probabilidad de mejor tercer lugar", summary.get("best_third_place_probabilities", {}), "probabilidad_mejor_tercero", limit=30)
    else:
        info_callout("Sin simulacion activa", "Ejecuta una simulacion oficial para ver tablas de grupo y partidos simulados.", kind="info")

with tabs[2]:
    _render_round("Ronda de 32")

with tabs[3]:
    _render_round("Octavos")

with tabs[4]:
    _render_round("Cuartos")

with tabs[5]:
    _render_round("Semifinales")

with tabs[6]:
    _render_round("Final")
    summary = _latest_summary()
    if summary:
        metric_card("Campeon mas frecuente", summary.get("most_common_champion", "n/a"))
        path = summary.get("latest_champion_path", [])
        if path:
            st.dataframe(pd.DataFrame(path), use_container_width=True, hide_index=True)

with tabs[7]:
    section_header("Probabilidades del Torneo")
    summary = _latest_summary()
    if not summary:
        info_callout("Sin resultados", "Ejecuta primero una simulacion oficial.", kind="info")
    else:
        metric_card("Campeon mas frecuente", summary.get("most_common_champion", "n/a"))
        _render_probability_section("Probabilidades de campeon", summary.get("champion_probabilities", {}), "probabilidad_campeon")
        _render_probability_section("Probabilidades de final", summary.get("final_probabilities", {}), "probabilidad_final")
        _render_probability_section("Probabilidades de semifinal", summary.get("semifinal_probabilities", {}), "probabilidad_semifinal")
        _render_probability_section("Probabilidades de cuartos", summary.get("quarterfinal_probabilities", {}), "probabilidad_cuartos")
        _render_probability_section("Probabilidades de ronda de 32", summary.get("round_of_32_probabilities", {}), "probabilidad_r32")
        _render_probability_section("Probabilidades de eliminacion en grupos", summary.get("group_elimination_probabilities", {}), "probabilidad_eliminacion")
        if can_access("download_reports", current_plan):
            st.download_button("Descargar resumen oficial JSON", dict_json_bytes(summary), "wc2026_official_summary.json", "application/json")
            st.download_button(
                "Descargar probabilidades de campeon CSV",
                dataframe_csv_bytes(_probability_frame(summary.get("champion_probabilities", {}), "probabilidad_campeon")),
                "wc2026_official_champion_probabilities.csv",
                "text/csv",
            )
        else:
            upgrade_callout("download_reports")
        disclaimer_box(summary.get("disclaimer", "Analisis probabilistico; no garantiza resultados deportivos."))

with tabs[8]:
    section_header("Constructor de Escenarios")
    _render_custom_builder(current_plan, ratings_df)
    section_header("Ayuda de Formato")
    st.code(",".join(get_required_scenario_columns()), language="text")
    template_df = build_empty_world_cup_2026_template()
    st.dataframe(template_df.head(12), use_container_width=True, hide_index=True)
    st.download_button(
        "Descargar template 48 selecciones",
        scenario_to_csv_bytes(template_df),
        "wc2026_custom_scenario_template.csv",
        "text/csv",
    )
    disclaimer_box("No se inventa fixture oficial. Los escenarios custom son hipotesis del usuario y deben tener 48 selecciones, 12 grupos y 4 equipos por grupo.")
