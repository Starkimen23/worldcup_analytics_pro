"""Real implementation status for optional enrichment data layers."""

from __future__ import annotations

import os
from pathlib import Path

import pandas as pd

from src.config import DEFAULT_ENCODING
from src.enrichment_features.market_value_features import MARKET_VALUE_FEATURES_PATH
from src.enrichment_features.market_value_features import PLAYER_MARKET_VALUE_NORMALIZED_PATH
from src.enrichment_features.team_enrichment_features import TEAM_ENRICHMENT_FEATURES_PATH
from src.enrichment_features.xg_features import XG_FEATURES_PATH
from src.data_provenance import PROVENANCE_PATH
from src.paths import API_FOOTBALL_EXTERNAL_DIR, LIVE_DATA_DIR, PROCESSED_DATA_DIR, SCRAPERFC_EXTERNAL_DIR


def build_enrichment_status() -> dict:
    """Return honest availability status for xG, market value and API-Football."""
    xg = _file_status(XG_FEATURES_PATH, "recent_xg_score")
    market = _file_status(MARKET_VALUE_FEATURES_PATH, "market_value_score")
    player_market = _file_status(PLAYER_MARKET_VALUE_NORMALIZED_PATH, "market_value_eur")
    team_enrichment = _team_enrichment_status()
    provenance = _load_provenance()
    live_matches = LIVE_DATA_DIR / "live_matches.csv"
    api_key_configured = bool(os.getenv("API_FOOTBALL_KEY"))
    live = _file_status(live_matches, "fixture_id")
    return {
        "xg_recent": {
            **xg,
            "label": _availability_label(xg["rows_with_data"], xg["row_count"]),
            "source": "StatsBomb Open Data / ScraperFC opcional",
            "message": _message("xG historico", xg, "No se ha ejecutado la ingesta de StatsBomb Open Data todavia."),
        },
        "market_value": {
            **market,
            "label": _availability_label(market["rows_with_data"], market["row_count"]),
            "source": "dcaribou/transfermarkt-datasets / CSV manual opcional",
            "message": _message("valor de mercado", market, "No se ha ejecutado la ingesta de Transfermarkt Open Data todavia."),
        },
        "player_market_value": {
            **player_market,
            "label": _availability_label(player_market["rows_with_data"], player_market["row_count"]),
            "source": "dcaribou/transfermarkt-datasets / CSV manual opcional",
            "message": _message(
                "valor de mercado de jugadores",
                player_market,
                "No hay dataset normalizado player_market_value todavia.",
            ),
        },
        "team_enrichment": team_enrichment,
        "api_football": {
            **live,
            "label": "Configurado" if api_key_configured else "Pendiente API key",
            "source": "API-Football",
            "api_key_configured": api_key_configured,
            "message": "API_FOOTBALL_KEY configurada." if api_key_configured else "API_FOOTBALL_KEY no esta configurada.",
        },
        "files": {
            "scraperfc_dir": str(SCRAPERFC_EXTERNAL_DIR),
            "api_football_dir": str(API_FOOTBALL_EXTERNAL_DIR),
            "xg_features": str(XG_FEATURES_PATH),
            "market_value_features": str(MARKET_VALUE_FEATURES_PATH),
            "player_market_value": str(PLAYER_MARKET_VALUE_NORMALIZED_PATH),
            "live_matches": str(live_matches),
            "provenance": str(PROVENANCE_PATH),
        },
        "provenance": provenance,
    }


def _file_status(path: Path, data_column: str) -> dict:
    exists = path.exists()
    row_count = 0
    rows_with_data = 0
    updated_at = None
    if exists:
        updated_at = pd.Timestamp(path.stat().st_mtime, unit="s").isoformat()
        try:
            df = pd.read_csv(path, encoding=DEFAULT_ENCODING)
            row_count = int(len(df))
            if data_column in df.columns:
                rows_with_data = int(pd.to_numeric(df[data_column], errors="coerce").notna().sum())
            elif row_count:
                rows_with_data = row_count
        except Exception:
            row_count = 0
            rows_with_data = 0
    return {
        "file_exists": exists,
        "row_count": row_count,
        "rows_with_data": rows_with_data,
        "last_updated": updated_at,
    }


def _availability_label(rows_with_data: int, row_count: int) -> str:
    if rows_with_data <= 0:
        return "No disponible"
    if rows_with_data < row_count:
        return "Parcial"
    return "Disponible"


def _message(name: str, status: dict, missing_message: str) -> str:
    if not status["file_exists"]:
        return missing_message
    if status["rows_with_data"] <= 0:
        return f"Archivo de {name} existe, pero no contiene datos reales para selecciones."
    return f"{name} disponible para {status['rows_with_data']} filas."


def _load_provenance() -> list[dict]:
    if not PROVENANCE_PATH.exists():
        return []
    try:
        df = pd.read_csv(PROVENANCE_PATH, encoding=DEFAULT_ENCODING)
    except Exception:
        return []
    return df.where(pd.notna(df), None).to_dict("records")


def _team_enrichment_status() -> dict:
    if not TEAM_ENRICHMENT_FEATURES_PATH.exists():
        return {
            "file_exists": False,
            "row_count": 0,
            "with_xg": 0,
            "with_market_value": 0,
            "with_both": 0,
            "fallback_v3": 0,
            "v31_enriched": 0,
            "label": "No disponible",
            "message": "No se ha construido team_enrichment_features.csv.",
        }
    df = pd.read_csv(TEAM_ENRICHMENT_FEATURES_PATH, encoding=DEFAULT_ENCODING)
    ratings = _read_v31()
    with_xg = int(_bool_series(df, "has_xg").sum())
    with_market = int(_bool_series(df, "has_market_value").sum())
    with_both = int((_bool_series(df, "has_xg") & _bool_series(df, "has_market_value")).sum())
    fallback_v3 = 0
    v31_enriched = 0
    if not ratings.empty and "model_score_v31_status" in ratings.columns:
        fallback_v3 = int((ratings["model_score_v31_status"] == "fallback_v3_no_advanced_coverage").sum())
        v31_enriched = int((ratings["model_score_v31_status"] != "fallback_v3_no_advanced_coverage").sum())
    return {
        "file_exists": True,
        "row_count": int(len(df)),
        "with_xg": with_xg,
        "with_market_value": with_market,
        "with_both": with_both,
        "fallback_v3": fallback_v3,
        "v31_enriched": v31_enriched,
        "last_updated": pd.Timestamp(TEAM_ENRICHMENT_FEATURES_PATH.stat().st_mtime, unit="s").isoformat(),
        "label": "Disponible" if len(df) else "No disponible",
        "source": "team_enrichment_features.csv",
        "message": f"{with_xg} selecciones con xG, {with_market} con valor de plantilla, {v31_enriched} con contexto auxiliar.",
    }


def _bool_series(df: pd.DataFrame, column: str) -> pd.Series:
    if column not in df.columns:
        return pd.Series(False, index=df.index)
    return df[column].astype(str).str.lower().isin({"true", "1", "yes", "si", "sí"})


def _read_v31() -> pd.DataFrame:
    path = PROCESSED_DATA_DIR / "ratings" / "team_model_ratings_v31.csv"
    if not path.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(path, encoding=DEFAULT_ENCODING)
    except Exception:
        return pd.DataFrame()
