"""Explorador de Datos Historicos."""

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

from downloads import dataframe_csv_bytes  # noqa: E402
from src.worldcup_data_loader import (  # noqa: E402
    build_worldcup_data_catalog,
    list_available_worldcup_csvs,
    load_worldcup_csv,
    validate_worldcup_data_integrity,
)
from ui.components import info_callout, metric_card, plan_badge, section_header  # noqa: E402
from ui.layout import configure_page, render_page_header, render_sidebar  # noqa: E402
from access import normalize_plan  # noqa: E402


configure_page()
render_sidebar()
render_page_header("Explorador de Datos Históricos", "Catálogo, preview, columnas y calidad de los CSVs históricos.")
plan_badge(normalize_plan(st.session_state.get("current_plan")))

inventory = list_available_worldcup_csvs()
catalog = build_worldcup_data_catalog()
integrity = validate_worldcup_data_integrity()

cols = st.columns(4)
with cols[0]:
    metric_card("Archivos encontrados", str(integrity["files_present"]))
with cols[1]:
    metric_card("Filas totales", f"{integrity['total_rows']:,}")
with cols[2]:
    metric_card("Rango histórico", f"{integrity['year_min']} - {integrity['year_max']}")
with cols[3]:
    metric_card("Warnings", str(len(integrity["warnings"])))

if integrity["warnings"]:
    st.warning("\n".join(f"- {warning}" for warning in integrity["warnings"]))

section_header("Catálogo de Datasets")
st.dataframe(catalog, use_container_width=True, hide_index=True)

available_names = inventory[inventory["exists"]]["file_name"].str.replace(".csv", "", regex=False).tolist()
selected_dataset = st.selectbox("Dataset", available_names, index=available_names.index("matches") if "matches" in available_names else 0)
df = load_worldcup_csv(selected_dataset)

section_header(f"Dataset: {selected_dataset}")
metric_cols = st.columns(3)
with metric_cols[0]:
    metric_card("Filas", f"{len(df):,}")
with metric_cols[1]:
    metric_card("Columnas", str(len(df.columns)))
with metric_cols[2]:
    metric_card("Tamaño en memoria", f"{df.memory_usage(deep=True).sum() / (1024 * 1024):.2f} MB")

search_text = st.text_input("Buscar texto en el dataset", value="")
filtered_df = df.copy()
if search_text:
    mask = filtered_df.astype(str).apply(
        lambda column: column.str.contains(search_text, case=False, na=False)
    ).any(axis=1)
    filtered_df = filtered_df[mask]

categorical_columns = [
    column
    for column in filtered_df.columns
    if filtered_df[column].dtype == "object" and 1 < filtered_df[column].nunique(dropna=True) <= 50
]
if categorical_columns:
    filter_column = st.selectbox("Filtro categórico opcional", ["Sin filtro"] + categorical_columns)
    if filter_column != "Sin filtro":
        values = sorted(filtered_df[filter_column].dropna().astype(str).unique().tolist())
        selected_values = st.multiselect("Valores", values, default=values[: min(5, len(values))])
        if selected_values:
            filtered_df = filtered_df[filtered_df[filter_column].astype(str).isin(selected_values)]

section_header("Preview")
st.dataframe(filtered_df.head(500), use_container_width=True, hide_index=True)

section_header("Columnas, Tipos y Nulos")
profile = pd.DataFrame(
    {
        "columna": df.columns,
        "tipo": [str(dtype) for dtype in df.dtypes],
        "nulos": df.isna().sum().values,
        "nulos_pct": (df.isna().mean().values * 100).round(2),
        "valores_unicos": [df[column].nunique(dropna=True) for column in df.columns],
    }
)
st.dataframe(profile, use_container_width=True, hide_index=True)

st.download_button(
    "Descargar dataset filtrado CSV",
    data=dataframe_csv_bytes(filtered_df),
    file_name=f"wc2026_{selected_dataset}_filtrado.csv",
    mime="text/csv",
)

info_callout(
    "Fuente",
    "Esta página lee directamente los CSVs históricos del proyecto sin modificar data/raw.",
    kind="info",
)
