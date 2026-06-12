"""Generate the WC2026 data/model audit documentation package.

This script is intentionally read-only with respect to model artifacts: it
profiles existing data/code/diagnostics and writes documentation reports only.
It does not rebuild ratings, recalibrate probabilities, touch auth/billing, or
read secrets.
"""

from __future__ import annotations

import json
import re
import sys
import warnings
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

DATA_DIR = PROJECT_ROOT / "data"
DOCS_DIR = PROJECT_ROOT / "docs"
DIAG_DIR = DATA_DIR / "processed" / "diagnostics"
OUTPUT_INVENTORY = DIAG_DIR / "full_data_inventory.csv"
OUTPUT_CHECKLIST = DIAG_DIR / "model_documentation_completion_checklist.csv"
GENERATED_AT = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

PROFILE_EXTENSIONS = {
    ".csv",
    ".json",
    ".md",
    ".txt",
    ".xlsx",
    ".xls",
    ".parquet",
    ".png",
    ".pdf",
    ".html",
}

EXCLUDED_DATA_NAME_PATTERNS = (
    "beta_users",
    "supabase",
    "stripe",
    "billing",
)

IMPORTANT_DATASETS = [
    "data/processed/canonical/fact_matches.csv",
    "data/processed/canonical/dim_teams.csv",
    "data/external/fifa/fifa_mens_ranking_latest.csv",
    "data/processed/ratings/team_elo_ratings.csv",
    "data/processed/ratings/team_internal_ratings.csv",
    "data/processed/ratings/team_model_ratings_v2.csv",
    "data/processed/ratings/team_model_ratings_v3.csv",
    "data/processed/ratings/team_model_ratings_v31.csv",
    "data/processed/enrichment/statsbomb_shots_xg.csv",
    "data/processed/enrichment/team_xg_features.csv",
    "data/processed/enrichment/player_xg_features.csv",
    "data/processed/enrichment/player_advanced_stats.csv",
    "data/processed/enrichment/official_squads_statsbomb.csv",
    "data/processed/enrichment/player_market_value.csv",
    "data/processed/enrichment/team_market_value_features.csv",
    "data/processed/enrichment/team_enrichment_features.csv",
    "data/processed/diagnostics/model_v31_backtest_summary.json",
    "data/processed/diagnostics/model_baseline_comparison.csv",
    "data/processed/diagnostics/calibration_report.md",
    "data/processed/diagnostics/draw_reliability_report.md",
]

COLUMN_DESCRIPTIONS = {
    "team": "canonical team display name",
    "team_name": "canonical team display name",
    "team_id": "historical team identifier from the source dataset",
    "team_normalized": "normalized join key used to align external providers",
    "team_normalized_audit": "audit-only normalized join key",
    "match_id": "unique match identifier",
    "match_date": "match date used for chronology and temporal audits",
    "tournament_id": "World Cup tournament identifier",
    "tournament_name": "human-readable tournament name",
    "tournament_year": "tournament year",
    "stage_name": "competition stage or round",
    "group_name": "group label when the match belongs to group play",
    "home_team_id": "home-side team identifier",
    "away_team_id": "away-side team identifier",
    "home_team_name": "home-side team name",
    "away_team_name": "away-side team name",
    "home_team_score": "home goals at full time or official score field",
    "away_team_score": "away goals at full time or official score field",
    "result": "derived 1X2 outcome",
    "winning_team_id": "winner identifier when available",
    "winning_team_name": "winner name when available",
    "fifa_rank": "current FIFA rank used as an external strength signal",
    "fifa_points": "current FIFA points used to scale FIFA strength",
    "fifa_current_strength_score": "0-100 score derived from FIFA points/rank",
    "elo_rating": "historical Elo rating from World Cup match results",
    "elo_score_0_100": "min-max Elo score normalized to 0-100",
    "power_rating": "internal historical power rating before reliability shrinkage",
    "adjusted_power_rating": "power rating shrunk toward 50 by reliability",
    "ranking_score": "eligible adjusted ranking score used by earlier models",
    "model_score_v2": "v2 model score dominated by FIFA with historical support",
    "model_score_v3": "v3 ensemble score with FIFA plus supporting components",
    "model_score_v31": "v3.1 conservative overlay of v3 with xG and market value",
    "model_score_v31_status": "coverage status for the v3.1 overlay",
    "avg_goals_for": "average goals scored by the team in historical data",
    "avg_goals_against": "average goals conceded by the team in historical data",
    "matches_played": "number of historical matches represented",
    "goals_for": "total goals for",
    "goals_against": "total goals against",
    "win_rate": "historical wins divided by matches played",
    "reliability_score": "data volume/reliability score used for shrinkage",
    "statsbomb_xg": "StatsBomb shot-level expected-goals value",
    "xg_for": "sum of expected goals for",
    "xg_against": "sum of expected goals against",
    "xg_for_per_match": "team xG for per covered match",
    "xg_against_per_match": "team xG against per covered match",
    "xg_diff_per_match": "team xG differential per covered match",
    "recent_xg_score": "0-100 xG-derived support score",
    "xg_coverage_score": "coverage score based on provider matches",
    "shot_outcome": "shot result from StatsBomb events",
    "player_id": "provider player identifier",
    "player_name": "player display name",
    "position_name": "player position label",
    "market_value_eur": "player market value in euros",
    "squad_total_market_value": "team squad value in euros",
    "top26_market_value_eur": "team value estimated from top 26 player values",
    "market_value_score": "0-100 market-value support score",
    "players_with_market_value": "count of players with value coverage",
    "source": "data source or generation script marker",
    "last_updated": "provider refresh or artifact update marker",
    "prob_home_win": "predicted home/team A win probability",
    "prob_draw": "predicted draw probability",
    "prob_away_win": "predicted away/team B win probability",
    "accuracy": "share of matches where the top probability class matched result",
    "log_loss": "multiclass negative log likelihood",
    "brier_score": "multiclass Brier score over 1X2 outcomes",
    "calibration_error": "expected calibration error by confidence bucket",
}


def main() -> None:
    warnings.filterwarnings("ignore", message="Could not infer format.*", category=UserWarning)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    DIAG_DIR.mkdir(parents=True, exist_ok=True)

    inventory = build_inventory()
    inventory.to_csv(OUTPUT_INVENTORY, index=False, encoding="utf-8")

    context = build_context(inventory)
    write_docs(inventory, context)

    checklist = build_checklist()
    checklist.to_csv(OUTPUT_CHECKLIST, index=False, encoding="utf-8")

    print(
        json.dumps(
            {
                "status": "ok",
                "generated_at": GENERATED_AT,
                "inventory_rows": int(len(inventory)),
                "docs_written": len(checklist[checklist["artifact_type"] == "markdown"]),
                "inventory_csv": rel(OUTPUT_INVENTORY),
                "checklist_csv": rel(OUTPUT_CHECKLIST),
            },
            indent=2,
        )
    )


def build_inventory() -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for path in sorted(DATA_DIR.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in PROFILE_EXTENSIONS:
            continue
        if is_excluded_sensitive_data_path(path):
            continue
        rows.append(profile_path(path))
    frame = pd.DataFrame(rows)
    if frame.empty:
        return pd.DataFrame(columns=inventory_columns())
    return frame[inventory_columns()].sort_values(["layer", "source_type", "path"]).reset_index(drop=True)


def inventory_columns() -> list[str]:
    return [
        "path",
        "file_name",
        "extension",
        "layer",
        "source_original",
        "source_type",
        "rows",
        "columns_count",
        "columns_available",
        "important_column_descriptions",
        "granularity",
        "temporal_range",
        "coverage_teams",
        "coverage_players",
        "coverage_tournaments",
        "coverage_years",
        "null_pct",
        "key_join_fields",
        "quality_risks",
        "usage_area",
        "known_limitations",
        "file_size_bytes",
        "last_modified_utc",
    ]


def profile_path(path: Path) -> dict[str, Any]:
    suffix = path.suffix.lower()
    columns: list[str] = []
    row_count: int | str = ""
    null_pct: str = ""
    df: pd.DataFrame | None = None
    json_obj: Any = None

    if suffix == ".csv":
        df = read_csv(path)
        if df is not None:
            columns = [str(col) for col in df.columns]
            row_count = int(len(df))
            null_pct = format_pct(float(df.isna().mean().mean() * 100)) if len(df.columns) else "0.00"
    elif suffix == ".json":
        json_obj = read_json(path)
        columns, row_count = describe_json(json_obj)

    return {
        "path": rel(path),
        "file_name": path.name,
        "extension": suffix.lstrip("."),
        "layer": infer_layer(path),
        "source_original": infer_source_original(path),
        "source_type": infer_source_type(path, columns),
        "rows": row_count,
        "columns_count": len(columns),
        "columns_available": "; ".join(columns),
        "important_column_descriptions": describe_columns(columns),
        "granularity": infer_granularity(path, columns),
        "temporal_range": infer_temporal_range(df, json_obj, path),
        "coverage_teams": infer_coverage(df, json_obj, columns, "team"),
        "coverage_players": infer_coverage(df, json_obj, columns, "player"),
        "coverage_tournaments": infer_coverage(df, json_obj, columns, "tournament"),
        "coverage_years": infer_coverage_years(df, json_obj, path),
        "null_pct": null_pct,
        "key_join_fields": "; ".join(infer_join_keys(columns, path)),
        "quality_risks": infer_quality_risks(path, columns, df),
        "usage_area": infer_usage_area(path),
        "known_limitations": infer_known_limitations(path, columns),
        "file_size_bytes": path.stat().st_size,
        "last_modified_utc": datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
    }


def read_csv(path: Path) -> pd.DataFrame | None:
    for encoding in ("utf-8", "utf-8-sig", "latin1"):
        try:
            return pd.read_csv(path, encoding=encoding, low_memory=False)
        except UnicodeDecodeError:
            continue
        except Exception:
            return None
    return None


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except UnicodeDecodeError:
        try:
            return json.loads(path.read_text(encoding="latin1"))
        except Exception:
            return None
    except Exception:
        return None


def describe_json(obj: Any) -> tuple[list[str], int | str]:
    if obj is None:
        return [], ""
    if isinstance(obj, list):
        columns: set[str] = set()
        for item in obj[:500]:
            if isinstance(item, dict):
                columns.update(str(key) for key in item.keys())
        return sorted(columns), len(obj)
    if isinstance(obj, dict):
        keys = sorted(str(key) for key in obj.keys())
        list_lengths = [len(value) for value in obj.values() if isinstance(value, list)]
        return keys, max(list_lengths) if list_lengths else 1
    return [], 1


def infer_layer(path: Path) -> str:
    text = rel(path)
    if "/raw/" in text:
        return "raw"
    if "/external/" in text:
        return "external"
    if "/processed/canonical/" in text:
        return "processed/canonical"
    if "/processed/features/" in text:
        return "processed/features"
    if "/processed/ratings/" in text:
        return "processed/ratings"
    if "/processed/enrichment/" in text:
        return "processed/enrichment"
    if "/processed/diagnostics/" in text:
        return "processed/diagnostics"
    if "/processed/" in text:
        return "processed"
    if "/reports/" in text:
        return "reports"
    if "/simulations/" in text:
        return "simulations"
    if "/scenarios/" in text:
        return "scenarios"
    return "data"


def infer_source_original(path: Path) -> str:
    text = rel(path).lower()
    if "statsbomb" in text or "/events/" in text or "/lineups/" in text:
        return "StatsBomb Open Data"
    if "transfermarkt" in text or "market_value" in text:
        return "Transfermarkt Open Data / derived local market features"
    if "/fifa/" in text or "fifa" in text or "world_cup_2026" in text:
        return "FIFA ranking / official WC2026 local configuration"
    if "/raw/" in text or "/data-csv/" in text:
        return "Historical World Cup CSV archive"
    if "elo" in text:
        return "Derived from historical World Cup match results"
    if "/diagnostics/" in text:
        return "Local model audit/backtest/calibration diagnostics"
    if "/simulations/" in text:
        return "Local simulator output"
    if "/reports/" in text:
        return "Local report/export artifact"
    return "Local derived artifact"


def infer_source_type(path: Path, columns: list[str]) -> str:
    text = rel(path).lower()
    joined = " ".join(columns).lower()
    if "diagnostics" in text or "audit" in text or "calibration" in text:
        return "diagnosticos"
    if (
        "model_v31_selected_config" in text
        or "bracket_slots" in text
        or "official_groups" in text
        or "groups_official" in text
    ):
        return "configuracion"
    if "fifa" in text or "ranking" in text:
        return "FIFA/ranking"
    if "elo" in text:
        return "Elo"
    if "xg" in text or "statsbomb" in text or "shot" in joined:
        return "xG"
    if "market" in text or "valuation" in text:
        return "market value"
    if "player" in text or "player" in joined:
        return "jugadores"
    if "squad" in text or "lineup" in text:
        return "plantillas"
    if "match" in text or "home_team" in joined or "away_team" in joined:
        return "partidos"
    if "team" in text:
        return "equipos"
    if "tournament" in text or "groups" in text:
        return "torneo/grupo"
    return "otro"


def infer_granularity(path: Path, columns: list[str]) -> str:
    text = rel(path).lower()
    joined = " ".join(columns).lower()
    if "events" in text:
        return "evento"
    if "shot" in text or "statsbomb_xg" in joined:
        return "tiro"
    if "player" in text or "player_name" in joined:
        return "jugador"
    if "match" in text or "match_id" in joined:
        return "partido"
    if "team" in text or "team_name" in joined:
        return "equipo"
    if "tournament" in text:
        return "torneo"
    if "group" in text:
        return "grupo"
    if "ranking" in text or "fifa_rank" in joined:
        return "ranking"
    if "diagnostics" in text:
        return "diagnostico"
    return "archivo"


def infer_temporal_range(df: pd.DataFrame | None, json_obj: Any, path: Path) -> str:
    values: list[pd.Timestamp] = []
    years: set[int] = set()
    if df is not None:
        for col in df.columns:
            lower = str(col).lower()
            if any(token in lower for token in ("date", "as_of", "updated")):
                parsed = pd.to_datetime(df[col], errors="coerce", utc=True)
                values.extend(parsed.dropna().tolist())
            if "year" in lower:
                for value in pd.to_numeric(df[col], errors="coerce").dropna().astype(int).tolist():
                    if 1800 <= value <= 2100:
                        years.add(value)
        if values:
            return f"{min(values).date()} to {max(values).date()}"
        if years:
            return f"{min(years)} to {max(years)}"

    if json_obj is not None:
        text = json.dumps(json_obj)[:200000]
        years.update(int(match) for match in re.findall(r"\b(19\d{2}|20\d{2})\b", text))
    years.update(int(match) for match in re.findall(r"\b(19\d{2}|20\d{2})\b", rel(path)))
    if years:
        return f"{min(years)} to {max(years)}"
    return ""


def infer_coverage(df: pd.DataFrame | None, json_obj: Any, columns: list[str], kind: str) -> str:
    if df is None or df.empty:
        return ""
    candidate_cols: list[str]
    if kind == "team":
        candidate_cols = [
            col
            for col in df.columns
            if "team" in str(col).lower()
            and "score" not in str(col).lower()
            and "key" not in str(col).lower()
            and "normalized" not in str(col).lower()
        ]
    elif kind == "player":
        candidate_cols = [col for col in df.columns if "player" in str(col).lower()]
    else:
        candidate_cols = [col for col in df.columns if "tournament" in str(col).lower()]
    values: set[str] = set()
    for col in candidate_cols[:8]:
        series = df[col].dropna().astype(str).str.strip()
        values.update(value for value in series.unique().tolist() if value and value.lower() not in {"nan", "none"})
    if not values:
        return ""
    sample = sorted(values)[:6]
    suffix = "" if len(values) <= 6 else f"; sample={', '.join(sample)}"
    return f"{len(values)}{suffix}"


def infer_coverage_years(df: pd.DataFrame | None, json_obj: Any, path: Path) -> str:
    years: set[int] = set()
    if df is not None:
        for col in df.columns:
            lower = str(col).lower()
            if "year" in lower:
                values = pd.to_numeric(df[col], errors="coerce").dropna().astype(int)
                years.update(value for value in values.tolist() if 1800 <= value <= 2100)
            if any(token in lower for token in ("date", "as_of", "updated")):
                parsed = pd.to_datetime(df[col], errors="coerce", utc=True).dropna()
                years.update(int(value.year) for value in parsed.tolist())
    if json_obj is not None:
        text = json.dumps(json_obj)[:200000]
        years.update(int(match) for match in re.findall(r"\b(19\d{2}|20\d{2})\b", text))
    years.update(int(match) for match in re.findall(r"\b(19\d{2}|20\d{2})\b", rel(path)))
    if not years:
        return ""
    if len(years) <= 12:
        return ", ".join(str(year) for year in sorted(years))
    return f"{min(years)} to {max(years)} ({len(years)} distinct years)"


def infer_join_keys(columns: list[str], path: Path) -> list[str]:
    keys = []
    lower_map = {str(col).lower(): str(col) for col in columns}
    for candidate in (
        "team_normalized",
        "team_name",
        "team",
        "team_id",
        "match_id",
        "player_id",
        "player_name",
        "tournament_id",
        "tournament_year",
        "fifa_rank",
        "group_id",
    ):
        if candidate in lower_map:
            keys.append(lower_map[candidate])
    if not keys:
        text = rel(path).lower()
        if "events" in text:
            keys.extend(["match_id", "team_name", "player_id"])
        elif "lineups" in text:
            keys.extend(["match_id", "team_name", "player_id"])
    return keys


def infer_quality_risks(path: Path, columns: list[str], df: pd.DataFrame | None) -> str:
    risks: list[str] = []
    text = rel(path).lower()
    if "/raw/" in text:
        risks.append("historical naming variance and legacy team identities")
    if "fifa" in text:
        risks.append("current ranking snapshot can leak future strength in historical backtests")
    if "xg" in text or "statsbomb" in text:
        risks.append("provider coverage is sparse by year/team; not all World Cups have xG")
    if "market" in text:
        risks.append("market values are current/provider dependent and not tournament-time values unless explicitly as-of filtered")
    if "diagnostics" in text:
        risks.append("diagnostic metrics may use different scopes and are not always directly comparable")
    if df is not None and not df.empty:
        null_fraction = float(df.isna().mean().mean()) if len(df.columns) else 0.0
        if null_fraction > 0.25:
            risks.append(f"high missingness ({format_pct(null_fraction * 100)} pct overall)")
        if any("normalized" in str(col).lower() for col in df.columns):
            risks.append("depends on name normalization/alias coverage for joins")
    return "; ".join(dict.fromkeys(risks))


def infer_usage_area(path: Path) -> str:
    text = rel(path).lower()
    if "/ratings/" in text or "team_enrichment_features" in text:
        return "modelo, rankings, API, frontend"
    if "/canonical/" in text or "/features/" in text:
        return "features, ratings, backtests, data explorer"
    if "statsbomb" in text or "player_" in text or "market" in text:
        return "enrichment, data explorer, explainability, frontend"
    if "/diagnostics/" in text:
        return "auditoria, validacion, documentacion"
    if "/external/fifa/" in text:
        return "modelo, configuracion WC2026, grupos/bracket, frontend"
    if "/raw/" in text:
        return "fuente historica, canonicalizacion, data explorer"
    if "/simulations/" in text:
        return "simulador, auditoria operativa"
    return "documentacion o soporte"


def infer_known_limitations(path: Path, columns: list[str]) -> str:
    text = rel(path).lower()
    if "official_squads_statsbomb" in text:
        return "lineups/plantillas historicas de partidos cubiertos por StatsBomb; no son listas oficiales 2026"
    if "team_model_ratings_v31" in text:
        return "fallback a v3 para equipos sin cobertura avanzada; pesos no deben cambiarse sin validacion temporal segura"
    if "model_v31_selected_config" in text:
        return "configuracion seleccionada existente; no debe reescribirse en una auditoria documental"
    if "draw" in text:
        return "audita probabilidad de empate; argmax 1X2 puede no seleccionar empate aunque el scoreline 1-1 sea mas probable"
    if "calibration" in text:
        return "puede usar alcance/folds distintos a backtests estaticos; comparar solo dentro del mismo reporte"
    if "statsbomb" in text or "xg" in text:
        return "cobertura de World Cups masculinos parcial; xG no representa todos los equipos/anos"
    if "market" in text:
        return "valor de mercado no mide forma tactica ni disponibilidad real; sensible a snapshots"
    if "/raw/" in text:
        return "datos historicos requieren normalizacion de nombres y entidades antes de modelar"
    return ""


def is_excluded_sensitive_data_path(path: Path) -> bool:
    text = rel(path).lower()
    return any(pattern in text for pattern in EXCLUDED_DATA_NAME_PATTERNS)


def describe_columns(columns: list[str]) -> str:
    descriptions = []
    for column in columns:
        lower = str(column).lower()
        if lower in COLUMN_DESCRIPTIONS:
            descriptions.append(f"{column}: {COLUMN_DESCRIPTIONS[lower]}")
        elif "prob" in lower:
            descriptions.append(f"{column}: probability output or calibration bucket field")
        elif "score" in lower:
            descriptions.append(f"{column}: score/rating/metric field")
        elif "rank" in lower:
            descriptions.append(f"{column}: ranking position or ordering field")
        elif "source" in lower:
            descriptions.append(f"{column}: provenance/source field")
    if not descriptions:
        return ""
    if len(descriptions) > 18:
        descriptions = descriptions[:18] + [f"... {len(descriptions) - 18} more described columns"]
    return " | ".join(descriptions)


def build_context(inventory: pd.DataFrame) -> dict[str, Any]:
    context: dict[str, Any] = {
        "inventory_count": int(len(inventory)),
        "layer_counts": inventory["layer"].value_counts().to_dict(),
        "source_type_counts": inventory["source_type"].value_counts().to_dict(),
        "selected_config": load_json(DIAG_DIR / "model_v31_selected_config.json"),
        "v31_backtest": load_json(DIAG_DIR / "model_v31_backtest_summary.json"),
        "baseline_comparison": read_csv(DIAG_DIR / "model_baseline_comparison.csv"),
        "draw_candidates": read_csv(DIAG_DIR / "draw_model_candidate_results.csv"),
        "draw_by_gap": read_csv(DIAG_DIR / "draw_probability_by_rating_gap.csv"),
        "calibration_candidates": read_csv(DIAG_DIR / "calibration_candidate_results.csv"),
        "team_enrichment": read_csv(DATA_DIR / "processed" / "enrichment" / "team_enrichment_features.csv"),
        "ratings_v31": read_csv(DATA_DIR / "processed" / "ratings" / "team_model_ratings_v31.csv"),
        "fact_matches": read_csv(DATA_DIR / "processed" / "canonical" / "fact_matches.csv"),
        "dim_teams": read_csv(DATA_DIR / "processed" / "canonical" / "dim_teams.csv"),
        "fifa_latest": read_csv(DATA_DIR / "external" / "fifa" / "fifa_mens_ranking_latest.csv"),
        "explainability_examples": build_explainability_examples(),
    }
    return context


def load_json(path: Path) -> dict[str, Any]:
    obj = read_json(path)
    return obj if isinstance(obj, dict) else {}


def write_docs(inventory: pd.DataFrame, context: dict[str, Any]) -> None:
    docs = {
        "DATA_INVENTORY_WC2026.md": doc_data_inventory(inventory, context),
        "DATA_LINEAGE_WC2026.md": doc_data_lineage(context),
        "DATASETS_EXPLAINED_WC2026.md": doc_datasets_explained(context),
        "MODEL_V3_EXPLAINED.md": doc_model_v3(context),
        "MODEL_V31_EXPLAINED.md": doc_model_v31(context),
        "POISSON_AND_SCORE_MATRIX_EXPLAINED.md": doc_poisson(context),
        "MONTE_CARLO_SIMULATOR_EXPLAINED.md": doc_monte_carlo(context),
        "API_FRONTEND_DATA_FLOW.md": doc_api_frontend(context),
        "MODEL_VALIDATION_EXPLAINED.md": doc_validation(context),
        "DRAW_CALIBRATION_EXPLAINED.md": doc_draw_calibration(context),
        "EXPLAINABILITY_MODEL_OUTPUTS.md": doc_explainability(context),
        "WC2026_MODEL_TECHNICAL_WHITEPAPER.md": doc_whitepaper(context),
        "WC2026_MODEL_NON_TECHNICAL_EXPLANATION.md": doc_non_technical(context),
    }
    for name, text in docs.items():
        (DOCS_DIR / name).write_text(text, encoding="utf-8")


def doc_data_inventory(inventory: pd.DataFrame, context: dict[str, Any]) -> str:
    layer_rows = [[key, value] for key, value in sorted(context["layer_counts"].items())]
    type_rows = [[key, value] for key, value in sorted(context["source_type_counts"].items())]
    important = inventory[inventory["path"].isin(IMPORTANT_DATASETS)]
    appendix_rows = []
    for row in inventory.to_dict("records"):
        appendix_rows.append(
            [
                row["path"],
                row["source_type"],
                row["rows"],
                row["columns_count"],
                row["granularity"],
                row["temporal_range"],
                row["coverage_teams"],
                row["null_pct"],
                row["usage_area"],
            ]
        )
    return f"""# Inventario de datos WC2026

Generado: {GENERATED_AT}

Este reporte audita los archivos bajo `data/` que pueden alimentar modelo,
aplicacion, auditoria, simulaciones, reportes o documentacion. El detalle
exhaustivo por archivo esta en `{rel(OUTPUT_INVENTORY)}` con {len(inventory)}
filas. Este Markdown resume la estructura y deja un apendice de rutas para
trazabilidad.

Por el limite explicito de no tocar auth/billing, el inventario excluye archivos
de soporte con patrones `beta_users`, `supabase`, `stripe` o `billing`. No se
leyeron secretos ni `.env`.

## Cobertura por capa

{md_table(["capa", "archivos"], layer_rows)}

## Cobertura por tipo de fuente

{md_table(["tipo", "archivos"], type_rows)}

## Datasets principales

{md_table(["ruta", "tipo", "filas", "columnas", "granularidad", "rango temporal", "equipos", "nulos pct", "uso"], compact_rows(important, ["path", "source_type", "rows", "columns_count", "granularity", "temporal_range", "coverage_teams", "null_pct", "usage_area"]))}

## Como leer el CSV de inventario

Cada fila del CSV incluye ruta exacta, nombre, extension, capa, fuente original,
tipo de fuente, filas, columnas, descripciones de columnas importantes,
granularidad, rango temporal, cobertura de equipos/jugadores/torneos/anos,
porcentaje global de nulos, campos de join, riesgos de calidad, area de uso,
limitaciones conocidas, tamano de archivo y fecha de modificacion.

La columna `important_column_descriptions` no pretende sustituir un diccionario
de datos completo para cada proveedor externo. Identifica las columnas que
afectan joins, features, ratings, probabilidades, validacion y visualizacion.

## Riesgos transversales

- Los historicos del Mundial tienen nombres de equipos, IDs y entidades
  heredadas; por eso la normalizacion de selecciones es parte central del
  pipeline.
- FIFA, mercado y algunas capas de xG son snapshots actuales o cobertura
  incompleta. Son validos para forecast WC2026, pero contaminan backtests
  historicos si se usan sin cortes temporales.
- Los diagnosticos de calibracion, draw y backtesting pueden tener alcances
  distintos. Sus metricas solo deben compararse cuando el reporte indique el
  mismo universo de partidos/folds.
- `official_squads_statsbomb.csv` describe lineups/plantillas historicas de
  partidos StatsBomb, no convocatorias oficiales 2026.

## Apendice: archivos auditados

{md_table(["ruta", "tipo", "filas", "cols", "granularidad", "temporal", "equipos", "nulos", "uso"], appendix_rows)}
"""


def doc_data_lineage(context: dict[str, Any]) -> str:
    return f"""# Linaje de datos WC2026

Generado: {GENERATED_AT}

## Pipeline historico base

```text
data/raw/*.csv
-> scripts/build_processed_tables.py
-> data/processed/*.csv
-> src/canonical.py
-> data/processed/canonical/fact_matches.csv + dim_teams.csv
-> src/features.py
-> data/processed/features/team_historical_features.csv
-> src/ratings.py
-> data/processed/ratings/team_internal_ratings.csv
-> src/team_lineage.py
-> adjusted_power_rating / ranking_score
```

Transformaciones clave: limpieza ligera de strings, canonicalizacion de
partidos/equipos, expansion de partidos a registros por equipo, agregados
historicos, componentes de ataque/defensa/experiencia/penales/exito y
shrinkage por confiabilidad.

Validaciones esperadas: presencia de scores, fechas, equipos, IDs de partido,
rangos de goles, cobertura de equipos y no duplicacion accidental de joins.

Consumo: ratings, backtests, data explorer, perfiles de equipo y reportes.

## Pipeline FIFA y v2

```text
data/external/fifa/fifa_mens_ranking_manual.csv or latest.csv
-> src/fifa_ranking.py
-> FIFA points/rank normalized to fifa_current_strength_score
-> src/model_ratings_v2.py
-> data/processed/ratings/team_model_ratings_v2.csv
```

El join usa normalizacion de nombres y aliases. La formula v2 combina FIFA,
historico y confiabilidad; si no hay FIFA, aplica fallback conservador sobre
historico.

Consumo: v3, v3.1, rankings, Poisson, Match Center y Simulator.

## Pipeline Elo

```text
fact_matches
-> src/elo_ratings.py
-> chronological Elo updates
-> data/processed/ratings/team_elo_ratings.csv
```

Transformaciones: Elo inicial 1500, K=40, multiplicador por diferencia de
goles y actualizacion cronologica por resultado. El score normalizado 0-100 se
usa como soporte, no como unico modelo productivo.

## Pipeline StatsBomb xG

```text
data/external/statsbomb/competitions.json + events/*.json + lineups/*.json
-> src/data_ingestion/statsbomb_open_data.py
-> statsbomb_shots_xg.csv
-> player_xg_features.csv
-> player_advanced_stats.csv
-> official_squads_statsbomb.csv
-> team_xg_features.csv
```

Transformaciones: filtros de Mundial masculino cubierto, extraccion de tiros
con `statsbomb_xg`, agregados jugador/equipo, xG for/against/diff por partido y
scores 0-100 de soporte. Validacion: no inventar eventos ausentes; equipos sin
cobertura quedan como fallback.

## Pipeline Transfermarkt / mercado

```text
Transfermarkt open datasets
-> src/data_ingestion/transfermarkt_open_data.py
-> player_market_value.csv
-> src/enrichment_features/market_value_features.py
-> team_market_value_features.csv
```

Transformaciones: normalizacion de jugador/equipo, seleccion de valores
actuales, agregado por seleccion o top 26, score 0-100 y diagnosticos de
cobertura.

## Pipeline enriquecimiento canonico

```text
team_model_ratings_v3.csv
-> team_xg_features.csv + team_market_value_features.csv
-> src/enrichment_features/team_enrichment_features.py
-> team_enrichment_features.csv
-> src/model_ratings_v31.py
-> team_model_ratings_v31.csv
```

El enriquecimiento canonico alinea proveedores con nombres normalizados. Equipos
sin xG/mercado no reciben datos ficticios: conservan v3 como fallback.

## Pipeline modelo a probabilidades

```text
team_model_ratings_v31.csv
-> backend/services/model_service.py
-> src/models/poisson.py
-> lambdas por equipo
-> score matrix
-> 1X2 probabilities
-> backend/services/simulation_service.py
-> API
-> frontend/react_app
```

Endpoints principales:

- `POST /predict/match`: prediccion Poisson de partido.
- `POST /simulate/match`: Monte Carlo de partido.
- `POST /simulate/world-cup-2026/official`: simulador oficial aproximado.
- `GET /rankings/model`: rankings.
- `GET /data/catalog` y `GET /data/table/{{table_name}}`: Data Explorer.
- `GET /world-cup-2026/official-groups`: grupos oficiales locales.
- `GET /reports/*`: reportes PDF.

## Consumo frontend

- Rankings: rankings v3.1/v3/v2 y grupos oficiales.
- Match Center: ranking, prediccion, simulacion, xG, scorelines y heatmap.
- Simulator: grupos, bracket local, Monte Carlo oficial y muestras.
- Groups/Teams/Players/Data Explorer/Reports: tablas procesadas, perfiles y
  descargas autenticadas.
"""


def doc_datasets_explained(context: dict[str, Any]) -> str:
    fact = context["fact_matches"]
    teams = context["dim_teams"]
    fifa = context["fifa_latest"]
    enrichment = context["team_enrichment"]
    return f"""# Datasets principales explicados

Generado: {GENERATED_AT}

## fact_matches

Representa partidos canonicos del Mundial. Cada fila es un partido con torneo,
fecha, etapa, grupo, equipos, goles, penales, sede y ganador. Filas actuales:
{rows(fact)}. Columnas clave: `{cols(fact, 20)}`.

Uso: reconstruye resultados historicos, alimenta backtests, genera features por
equipo, sirve al Data Explorer y permite reportes de historial. En backtesting,
el resultado real 1X2 se infiere desde goles home/away. Para ratings historicos
se expande cada partido a dos registros por equipo.

## dim_teams

Representa selecciones canonicas. Filas actuales: {rows(teams)}. Se usa para
joins con partidos, features, perfiles de equipo y normalizacion. Los IDs
historicos no bastan para proveedores externos, por eso el pipeline usa aliases
y claves normalizadas (`team_normalized`, funciones de FIFA y enrichment).

## FIFA/ranking data

Fuente: CSV manual/latest bajo `data/external/fifa`. Filas actuales en latest:
{rows(fifa)}. Columnas: `{cols(fifa, 18)}`. El ranking se transforma con
normalizacion de nombres y min-max de puntos FIFA; si faltan puntos, puede
apoyarse en rank. Entra al modelo como `fifa_current_strength_score`.

Limitacion: es snapshot actual. Es adecuado para forecast WC2026, pero no para
validacion historica libre de leakage si se aplica a torneos pasados.

## Elo y power ratings

`team_elo_ratings.csv` se calcula cronologicamente desde resultados del Mundial:
Elo inicial 1500, K=40, resultado esperado logistico y multiplicador por margen.
`team_internal_ratings.csv` usa features historicas: ataque, defensa,
experiencia, penales, exito de torneo y fortaleza historica.

Diferencias:

- `elo_rating`: rating secuencial historico tipo Elo.
- `power_rating`: score interno de fortaleza historica antes de shrinkage.
- `adjusted_power_rating`: `power_rating` acercado a 50 segun confiabilidad.
- `ranking_score`: score elegible para equipos con suficiente historial.
- `model_score_v2/v3/v31`: scores productivos por version.

## xG StatsBomb

StatsBomb aporta competencias, eventos y lineups cubiertos. En este repo se
usa para Mundiales masculinos cubiertos por el proveedor, no para todos los
anos. Se extraen tiros con `statsbomb_xg`, equipo, jugador, minuto, outcome y
contexto. Luego se agregan:

- `statsbomb_shots_xg.csv`: una fila por tiro.
- `player_xg_features.csv`: una fila jugador/equipo con shots, goals, xG.
- `player_advanced_stats.csv`: eventos avanzados por jugador.
- `team_xg_features.csv`: xG for, xG against, xG diff y score por equipo.

Limitacion: cobertura parcial por ano/equipo; no se rellenan faltantes con datos
inventados.

## player_xg_features

Agrega tiros por jugador y equipo: partidos, tiros, goles, xG total y xG medio
por tiro. Sirve a perfiles de jugadores, Data Explorer y explicabilidad de
cobertura; no reemplaza el rating de seleccion.

## player_advanced_stats

Resume eventos StatsBomb por jugador: eventos, tiros, goles, presiones,
conducciones, dribbles, key passes y asistencias cuando existen en el proveedor.
Uso principal: perfiles, auditoria de cobertura y contexto de scouting.

## official_squads_statsbomb

Contiene jugadores/lineups historicos de partidos StatsBomb. No debe
interpretarse como convocatoria oficial 2026. Sirve para listar cobertura
historica y unir jugador-equipo cuando StatsBomb lo permite.

## player_market_value

Normaliza valores de mercado de jugadores desde Transfermarkt Open Data:
jugador, club/equipo, seleccion, valor EUR, fuente y fecha/snapshot si existe.
Se usa para features agregadas de seleccion.

## team_market_value_features

Agrega valor por seleccion: valor total de plantilla o top 26, valor promedio,
mediana, conteo de jugadores y score 0-100. Limitacion: sensibilidad a
snapshot, cobertura y criterio de top players.

## team_enrichment_features

Archivo canonico de enriquecimiento. Filas actuales: {rows(enrichment)}.
Combina xG y mercado alineados por nombre normalizado. Cobertura actual: {enrichment_summary(enrichment)}.
Columnas: `{cols(enrichment, 28)}`.

Uso: fuente directa para v3.1, rankings enriquecidos, Match Center, perfiles de
equipo y explainability.

## Diagnosticos

Los diagnosticos bajo `data/processed/diagnostics` documentan backtests,
calibracion, draw audit, cobertura, leakage, segmentacion, plots y decisiones de
pesos/configuracion. No son datos de entrenamiento productivo; son evidencia de
auditoria y validacion.
"""


def doc_model_v3(context: dict[str, Any]) -> str:
    return """# Modelo v3 explicado

## Objetivo

v3 combina la fortaleza actual de FIFA con soporte historico y de calidad de
datos. Su diseno es conservador: FIFA domina porque es la senal actual mas
completa para selecciones 2026.

## Inputs

- `team_model_ratings_v2.csv`: base FIFA/historica previa.
- `fifa_mens_ranking_latest.csv` o manual: rank/puntos actuales.
- `team_elo_ratings.csv`: soporte historico cronologico.
- `team_historical_features.csv`: rendimiento historico.
- `team_enrichment_features.csv` opcional: cobertura xG/mercado para soporte.

## Normalizacion y joins

Los equipos se unen por nombres normalizados y aliases. El pipeline evita
suponer que `team_id` historico coincide con proveedores externos. Si un equipo
no tiene FIFA, queda en una rama fallback y su score no se infla con senales
faltantes.

## Formula principal

```text
fifa_component = minmax(FIFA points or inverse FIFA rank) on 0..100
historical_support = model_score_v2 if present else ranking_score
elo_support = elo_score_0_100
reliability_support = reliability_score scaled to 0..100

base_supporting =
  0.40 * elo_support
+ 0.35 * historical_support
+ 0.25 * reliability_support

if enrichment is available:
  supporting =
    0.65 * base_supporting
  + 0.15 * xg_support
  + 0.15 * market_support
  + 0.05 * coverage_support
else:
  supporting = base_supporting

model_score_v3 =
  0.95 * fifa_component
+ 0.05 * supporting
```

Si no hay FIFA:

```text
model_score_v3 = supporting * 0.55
```

## Guardrail de orden FIFA

El codigo protege el orden relativo de equipos rankeados por FIFA: un equipo con
peor FIFA rank no debe quedar artificialmente arriba por ruido de soporte. Esto
mantiene v3 como ranking actualista.

## Outputs

`team_model_ratings_v3.csv` incluye score v3, componentes, columnas historicas,
FIFA, Elo y banderas de cobertura. Es input para v3.1, ranking service, Poisson
y simuladores.

## Limitaciones

- No es una validacion temporal pura; usa snapshots actuales para forecast.
- El componente avanzado en v3 es pequeno.
- Equipos sin FIFA quedan penalizados por fallback.
- No modela lesiones, alineaciones confirmadas ni tactica de partido.
"""


def doc_model_v31(context: dict[str, Any]) -> str:
    config = context["selected_config"]
    weights = config.get("weights", {}) if isinstance(config, dict) else {}
    current = config.get("current_metrics", {}) if isinstance(config, dict) else {}
    backtest = context["v31_backtest"]
    return f"""# Modelo v3.1 explicado

Generado: {GENERATED_AT}

## Que es v3.1

v3.1 es una capa conservadora sobre v3. No reemplaza la base FIFA/historica; la
mezcla con senales avanzadas cuando hay cobertura confiable de xG y mercado.

## Pesos seleccionados existentes

```json
{json.dumps(weights, indent=2)}
```

Lectura: el score v3 conserva el peso principal. xG y mercado solo ajustan de
forma limitada. La auditoria documental no cambia esta configuracion.

## Formula

```text
advanced_signal =
  weighted_average(recent_xg_score, market_value_score)

model_score_v31 =
  base_v3_weight * model_score_v3
+ xg_weight * recent_xg_score
+ market_weight * market_value_score
```

Si falta xG o mercado, el promedio avanzado usa las senales disponibles. Si el
equipo no tiene cobertura avanzada, el resultado cae a:

```text
model_score_v31 = model_score_v3
status = fallback_v3_no_advanced_coverage
```

## Estados de cobertura

- `v31_xg_market_enriched`: tiene xG y mercado.
- `v31_xg_enriched_missing_market`: tiene xG pero no mercado.
- `v31_market_enriched_missing_xg`: tiene mercado pero no xG.
- `fallback_v3_no_advanced_coverage`: conserva v3.

## Evidencia diagnostica existente

Metricas actuales guardadas en configuracion:

```json
{json.dumps(current, indent=2)}
```

Backtest v3 vs v3.1:

```json
{json.dumps(backtest, indent=2)}
```

El archivo de seleccion indica que una busqueda diagnostica encontro candidatos
alternativos, pero la decision fue no cambiar produccion por riesgo de leakage
temporal en ratings estaticos.

## Que significa "modelo recomendado"

En la app, el frontend usa `ensemble_v3_1` como default de experiencia premium.
El backend conserva v3 como default interno cuando el cliente no especifica
modelo. Por eso la recomendacion operativa es: usar v3.1 para prediccion WC2026
actual con disclaimer probabilistico, no afirmar que sea una verdad garantizada.

## Limitaciones

- La cobertura xG/mercado no es uniforme.
- Las metricas historicas con snapshots actuales no son leakage-free.
- No ajusta por lesion, suspension, convocatoria final, clima ni XI confirmado.
- No debe recalibrarse ni reponderarse sin validacion temporal segura.
"""


def doc_poisson(context: dict[str, Any]) -> str:
    return """# Poisson y matriz de marcador

## Objetivo

Transformar ratings de equipo y features historicas en goles esperados,
probabilidades de marcador y probabilidades 1X2.

## Inputs

- Rating por equipo: `model_score_v31`, `model_score_v3`, `model_score_v2`,
  `ranking_score` o `adjusted_power_rating`.
- `avg_goals_for` y `avg_goals_against`.
- Parametros por version desde `backend/services/model_service.py`.

## Parametros ensemble

```text
baseline_goals = 1.28
attack_weight = 0.35
defense_weight = 0.25
rating_weight = 1.05
min_expected_goals = 0.25
max_expected_goals = 3.25
min_rating_adjustment = 0.62
max_rating_adjustment = 1.38
```

## Lambdas

```text
global_average = mean(avg_goals_for)
attack_factor_a = avg_goals_for_a / global_average
defense_factor_b = avg_goals_against_b / global_average
rating_difference = rating_a - rating_b
rating_adjustment_a = clip(1 + (rating_difference / 100) * rating_weight)

lambda_a =
  baseline_goals
* attack_factor_a ^ attack_weight
* defense_factor_b ^ defense_weight
* rating_adjustment_a
* home_advantage_factor
```

`lambda_b` se calcula de forma simetrica. Ambos lambdas se acotan para evitar
extremos no realistas.

## Matriz de marcador

Para goles 0..`max_goals`:

```text
P(score i-j) = Poisson(lambda_a, i) * Poisson(lambda_b, j)
```

Luego:

```text
P(team_a_win) = sum P(i-j) where i > j
P(draw)       = sum P(i-j) where i = j
P(team_b_win) = sum P(i-j) where i < j
```

La implementacion normaliza la masa truncada de la matriz para que 1X2 sume 1.
El cache rapido tambien normaliza matrices de scoreline.

## Por que el scoreline mas probable puede ser empate

Un marcador individual como 1-1 puede ser el scoreline mas probable, pero la
clase "gana A" suma muchos marcadores posibles. Por eso el top scoreline puede
ser empate aunque el mayor bloque 1X2 sea victoria de un equipo.

## Validaciones

`score_matrix_validation.csv` revisa suma de matrices, colas truncadas y
estabilidad numerica. Los lambdas estan capados a 3.25, asi que la cola por
encima de `max_goals=10` suele ser pequena, pero se documenta y normaliza.

## Limitaciones

- Supone independencia de goles entre equipos.
- No incluye tiempo real, lesiones, XI confirmado, clima ni sede exacta.
- No aplica Dixon-Coles en produccion; los candidatos de draw/low-score no
  pasaron gates robustos.
"""


def doc_monte_carlo(context: dict[str, Any]) -> str:
    return """# Simulador Monte Carlo

## Simulador de partido

`src/simulation/match_simulator.py` usa los lambdas Poisson del modelo y genera
`n_simulations` marcadores. Para cada corrida muestrea goles de ambos equipos,
recorta a `max_goals` y agrega:

- probabilidad de victoria/empate/derrota;
- over/under;
- BTTS;
- top scorelines;
- matriz simulada.

El endpoint `POST /simulate/match` esta protegido por auth/feature flag de Match
Center y respeta limites de simulaciones.

## Cache rapido de probabilidades

`src/simulation/poisson_probability_cache.py` precalcula paquetes por matchup:
lambdas, matriz normalizada, acumulados, 1X2, scoreline mas probable y metadata
de modelo. Esto acelera simulaciones oficiales con muchos partidos.

## Simulador WC2026 simple

`src/simulation/world_cup_2026.py` valida 48 equipos en 12 grupos de 4, simula
round-robin, ordena por puntos/GD/GF/nombre y arma rondas KO simplificadas.
Empates KO se resuelven aleatoriamente por penales. Es util para pruebas, no
para afirmar bracket oficial exacto.

## Simulador oficial aproximado

`src/simulation/world_cup_2026_fast.py` usa:

- `world_cup_2026_groups_official.csv`;
- `world_cup_2026_bracket_slots.csv`;
- cache Poisson por matchup;
- ranking de grupos por puntos, diferencia, goles a favor, model score y nombre;
- top 2 por grupo + mejores 8 terceros;
- slots de bracket locales aproximados.

Agrega probabilidades de campeon, final, semifinal, cuartos, octavos, R32,
ganador de grupo, segundo, tercero, eliminacion, puntos promedio y GD promedio.

## Modos de muestreo

- `monte_carlo`: samplea desde la distribucion acumulada de scorelines.
- `most_likely`: elige el marcador mas probable.
- `favorite`: escoge el mejor scoreline compatible con la clase 1X2 favorita.
- `expected_score`: redondea lambdas esperados.

En knockout, si el marcador queda empate, el avance se decide con probabilidades
de avance derivadas del modelo.

## Limitaciones

- El bracket oficial 2026 puede tener reglas operativas mas detalladas que la
  aproximacion local.
- No modela descanso, viajes, lesiones, sanciones, lista final ni tactica.
- Las probabilidades agregadas dependen de `n_simulations`; se debe comunicar
  incertidumbre.
"""


def doc_api_frontend(context: dict[str, Any]) -> str:
    rows = [
        ["Rankings", "GET /rankings/model", "team_model_ratings_v31/v3/v2, groups", "Rankings page, Teams"],
        ["Match Center", "POST /predict/match, POST /simulate/match", "ratings, Poisson, enrichment", "1X2, xG, scorelines, heatmap"],
        ["Simulator", "POST /simulate/world-cup-2026/official, /official/once", "official groups, bracket slots, cache", "Tournament probabilities"],
        ["Groups", "GET /world-cup-2026/official-groups", "official group CSV", "Group tables"],
        ["Data Explorer", "GET /data/catalog, GET /data/table/{table_name}", "allowlisted processed tables", "Tables and summaries"],
        ["Players", "GET /data/players/summary, /data/players/{id}", "StatsBomb/market player tables", "Player profiles"],
        ["Reports", "GET /reports/*", "ratings, groups, predictions", "PDF downloads"],
    ]
    return f"""# API y flujo frontend

Generado: {GENERATED_AT}

## Principio de flujo

```text
CSV/JSON local
-> backend service
-> API route
-> frontend lib/api.ts
-> frontend adapters
-> page/component
```

El frontend define `ensemble_v3_1` como modelo default visible. El backend puede
usar v3 si el cliente no manda version; por eso las pantallas de Match Center y
Simulator mandan explicitamente la version seleccionada.

## Mapa por modulo

{md_table(["modulo", "endpoints", "datasets/servicios", "visualizacion"], rows)}

## Transformaciones backend

- `model_service.py` carga ratings y construye modelos Poisson por version.
- `simulation_service.py` une prediccion, enrichment, explicaciones, warnings y
  disclaimers.
- `ranking_service.py` prefiere v3.1 y cae a v3/v2/ranking si falta una columna.
- `data.py` expone solo tablas allowlisted para Data Explorer.
- `world_cup_2026.py` expone grupos y partidos locales oficiales.
- `reports.py` genera PDFs desde servicios y datasets ya procesados.

## Transformaciones frontend

- `frontend/react_app/src/lib/api.ts` centraliza requests y token auth.
- `frontend/react_app/src/lib/adapters.ts` normaliza respuestas para graficas y
  tablas, eligiendo el primer score disponible entre v3.1, v3, v2 y ranking.
- Las paginas aplican filtros, ordenamientos y formatos de porcentaje/moneda.

## Riesgos de comunicacion

- No presentar una probabilidad como certeza.
- Mostrar cobertura xG/mercado cuando afecte la interpretacion.
- Distinguir simulador oficial aproximado de bracket oficial definitivo.
- Evitar comparar metricas de validacion con scopes distintos.
"""


def doc_validation(context: dict[str, Any]) -> str:
    backtest = context["v31_backtest"]
    baseline = dataframe_to_markdown(context["baseline_comparison"], max_rows=20)
    return f"""# Validacion del modelo

Generado: {GENERATED_AT}

## Backtest v3/v3.1 existente

```json
{json.dumps(backtest, indent=2)}
```

Regla guardada: aceptar v3.1 si `calibration_error <= v3 + 0.02` y
`log_loss <= v3 + 0.03`.

## Comparacion de baselines

{baseline}

## Definiciones de metricas

- Accuracy: clase 1X2 con mayor probabilidad coincide con resultado real.
- Log loss: penaliza con fuerza asignar poca probabilidad al resultado real.
- Brier score: suma de errores cuadraticos sobre home/draw/away.
- Calibration error: diferencia ponderada entre confianza y acierto por bucket.

## Alcance y leakage

Los reportes de auditoria indican que los backtests con ratings actuales,
FIFA actual, xG actual o mercado actual son diagnosticos retrospectivos, no
validacion temporal leakage-free. El reporte `temporal_validation_audit.md`
separa alcances y advierte que algunas corridas anteriores mezclaban torneos
masculinos/femeninos o snapshots actuales.

## Sobre numeros aparentemente distintos

El Brier `0.602482` del resumen v3.1 y el Brier `0.556321` de reportes de draw
o folds no deben compararse directamente si no comparten universo, folds,
segmentacion y forma de ponderacion. Cada metrica se interpreta dentro del
reporte que la produjo.

## Claims permitidos

- "Modelo probabilistico para estimar resultados."
- "v3.1 conserva v3 y agrega senales xG/mercado cuando hay cobertura."
- "Los backtests actuales son evidencia diagnostica con riesgo temporal."
- "La app comunica probabilidades, no garantias."

## Claims prohibidos

- "Predice con certeza."
- "Backtest historico libre de leakage" sin validacion rolling/as-of.
- "Convocatorias oficiales 2026" para datos StatsBomb historicos.
- "Pesos optimos de produccion" basados solo en busquedas estaticas.

## Requisitos para v4

- Features rolling por fecha.
- Snapshots FIFA historicos.
- Valores de mercado as-of torneo.
- xG filtrado por fecha disponible.
- Splits temporales por torneo/ano y validacion externa.
- Calibracion promocionada solo con gates robustos y monitoreo.
"""


def doc_draw_calibration(context: dict[str, Any]) -> str:
    draw_candidates = dataframe_to_markdown(context["draw_candidates"], max_rows=30)
    draw_gap = dataframe_to_markdown(context["draw_by_gap"], max_rows=20)
    return f"""# Calibracion de empates

Generado: {GENERATED_AT}

## Hallazgo principal

El modelo puede asignar probabilidad material de empate, pero el argmax 1X2 rara
vez o nunca elige empate porque las probabilidades de victoria suman muchos
scorelines. En varios matchups, 1-1 puede ser el scoreline individual mas
probable sin que "empate" sea la clase 1X2 mas alta.

## Evidencia por gap de rating

{draw_gap}

## Candidatos auditados

{draw_candidates}

Los reportes existentes indican que capas isotonic/draw y ajustes low-score no
pasaron gates robustos para promocionarse. Por eso no se aplica recalibracion de
draw en produccion.

## Como comunicar empates en frontend

Bandas sugeridas de comunicacion, sin cambiar modelo:

- Menor a 0.18: empate bajo.
- 0.18 a 0.22: empate posible.
- 0.22 a 0.27: empate relevante.
- 0.27 o mas: empate muy relevante.

Estas bandas son redaccion/UX, no recalibracion. Deben acompanarse con
scorelines top y disclaimer.
"""


def doc_explainability(context: dict[str, Any]) -> str:
    examples = context["explainability_examples"]
    return f"""# Explainability de outputs del modelo

Generado: {GENERATED_AT}

## Servicio

`backend/services/explainability_service.py` expone
`explain_match_prediction(team_a, team_b, model_version='ensemble_v3_1')`.

## Estructura JSON

- `team_a`, `team_b`, `model_version`.
- `summary`: lectura compacta del favorito o empate.
- `probabilities`: `team_a_win`, `draw`, `team_b_win`.
- `expected_goals`: lambdas/total.
- `most_likely_score` y `top_scorelines`.
- `main_drivers`: rating edge, expected-goals edge, mercado, xG y bullets.
- `risk_factors`: warnings, draw material, cobertura xG/mercado y temporalidad.
- `data_coverage`: xG, market, fuentes y fecha por equipo.
- `methodology`: columna de rating usada y notas.
- `disclaimer`: recordatorio probabilistico.

## Drivers principales

El servicio no inventa explicaciones: lee la prediccion y enrichment disponibles.
Si falta xG o mercado, lo declara como riesgo de cobertura. Si hay diferencia de
rating o lambdas, reporta magnitud y lider.

## Que no debe decir la app

- No afirmar que una seleccion "ganara seguro".
- No ocultar cobertura faltante.
- No llamar "xG reciente" a datos historicos/provider-covered sin matiz.
- No mezclar metricas de auditoria como si fueran precision live.

## Ejemplos reales generados desde el servicio

```json
{json.dumps(examples, indent=2)}
```
"""


def doc_whitepaper(context: dict[str, Any]) -> str:
    return f"""# WC2026 Model Technical Whitepaper

Generado: {GENERATED_AT}

## 1. Proposito

Copa del Mundo 2026 by Draft Analytica estima probabilidades de partido, rankings y resultados
de torneo para el Mundial 2026 usando datos historicos, FIFA, Elo, xG, mercado,
Poisson y Monte Carlo.

## 2. Alcance

El sistema es probabilistico y documentalmente auditado. No garantiza resultados
ni sustituye informacion oficial de alineaciones/lesiones.

## 3. Fuentes

Historico Mundial CSV, FIFA/ranking local, StatsBomb Open Data, Transfermarkt
Open Data, configuracion local de grupos/bracket 2026 y diagnosticos propios.

## 4. Capas de datos

Raw/external -> processed -> canonical -> features -> ratings -> enrichment ->
diagnostics -> API/frontend.

## 5. Canonicalizacion

`src/canonical.py` produce facts y dims. `dim_teams` y aliases evitan depender
de IDs incompatibles entre proveedores.

## 6. Features historicas

`src/features.py` genera volumen, resultados, goles, tasas, etapas, podios y
penales por equipo.

## 7. Ratings internos

`src/ratings.py` combina ataque, defensa, experiencia, penales, exito y
fortaleza historica.

## 8. Reliability

`src/team_lineage.py` aplica shrinkage por partidos/torneos y excluye entidades
legacy no elegibles.

## 9. FIFA

`src/fifa_ranking.py` normaliza nombres, puntos/rank y construye score 0-100.

## 10. Elo

`src/elo_ratings.py` actualiza Elo cronologicamente desde partidos del Mundial.

## 11. Modelo v2

v2 = 0.90 FIFA + 0.07 historico + 0.03 reliability, con fallback historico si
no hay FIFA.

## 12. Modelo v3

v3 = 0.95 FIFA + 0.05 soporte. El soporte mezcla Elo, historico, reliability y,
si existe, enrichment pequeno.

## 13. Enrichment

StatsBomb aporta xG/eventos; Transfermarkt aporta mercado. `team_enrichment`
los alinea por equipo normalizado.

## 14. Modelo v3.1

v3.1 conserva v3 y aplica overlay xG/mercado solo cuando hay cobertura. Pesos
existentes: `{json.dumps((context['selected_config'] or {}).get('weights', {}))}`.

## 15. Poisson

Ratings y goles historicos se transforman en lambdas. La matriz independiente
Poisson produce scorelines y 1X2.

## 16. Score matrix

Matriz 0..max_goals normalizada. Suma clases de victoria, empate y derrota.

## 17. Simulador de partido

Muestrea scorelines/lambdas para estimar distribuciones empiricas de partido.

## 18. Simulador de torneo

Simula grupos, terceros, bracket y rondas KO; agrega probabilidades por etapa.

## 19. API

FastAPI expone prediccion, simulacion, rankings, grupos, data explorer y
reportes.

## 20. Frontend

Next/React consume endpoints via `lib/api.ts` y adapta respuestas en
`lib/adapters.ts`.

## 21. Explainability

Explica drivers, riesgos y cobertura con base en outputs reales de servicio.

## 22. Validacion

Backtests 1X2, baselines, segmentos, calibracion, draw audit, leakage audit y
score matrix validation.

## 23. Leakage

Snapshots actuales son validos para forecast WC2026 pero no para backtests
historicos leakage-free.

## 24. Draw calibration

Auditoria detecta problema de argmax de empates; no hay capa promovida.

## 25. Limitaciones

Cobertura parcial, snapshots actuales, independencia Poisson, bracket local
aproximado y ausencia de datos live.

## 26. Gobernanza

No cambiar pesos/configuracion productiva sin validacion temporal robusta y
documentacion de decision.

## 27. Checklist documental

Ver `{rel(OUTPUT_CHECKLIST)}`.

## 28. Roadmap v4

Features rolling, snapshots as-of, calibracion promocionable, datos live,
monitoreo post-partido y pruebas de regresion automatizadas.
"""


def doc_non_technical(context: dict[str, Any]) -> str:
    return """# Explicacion no tecnica del modelo WC2026

## Que hace

La plataforma estima que tan probable es que una seleccion gane, empate o pierda
un partido, y luego usa esas probabilidades para simular el torneo muchas veces.

## De donde sale la informacion

Usa resultados historicos de Mundiales, ranking FIFA, ratings tipo Elo, datos de
xG de StatsBomb cuando existen y valores de mercado de Transfermarkt cuando hay
cobertura.

## Como piensa el modelo

Primero ordena equipos con una base muy fuerte de FIFA y datos historicos. Luego
ajusta un poco cuando hay senales avanzadas: xG y valor de plantilla. Si no hay
datos avanzados para una seleccion, no inventa informacion; se queda con la base.

## Como calcula un partido

Convierte la fortaleza de cada seleccion en goles esperados. Despues calcula la
probabilidad de muchos marcadores posibles: 0-0, 1-0, 1-1, 2-1, etc. Sumando esos
marcadores obtiene victoria, empate y derrota.

## Como simula el Mundial

Corre el torneo muchas veces. En cada corrida juega grupos y eliminatorias con
marcadores probables. Al final cuenta cuantas veces cada seleccion fue campeona,
llego a final, semifinal, cuartos, octavos o quedo eliminada.

## Que significa una probabilidad

Si una seleccion tiene 40% de ganar, no significa que ganara seguro. Significa
que en muchos escenarios similares ganaria alrededor de 4 de cada 10.

## Que limitaciones tiene

No sabe alineaciones confirmadas, lesiones de ultimo minuto, clima, arbitraje ni
momentos emocionales. Tambien algunos datos avanzados no cubren a todos los
equipos por igual.

## Como se debe leer en la app

Leerlo como una herramienta de analisis probabilistico. Las mejores pantallas
muestran probabilidades, marcadores probables, explicaciones y advertencias de
cobertura.
"""


def build_checklist() -> pd.DataFrame:
    rows = [
        ["markdown", "docs/DATA_INVENTORY_WC2026.md", "complete", "Inventario resumido y apendice; CSV exhaustivo asociado"],
        ["csv", rel(OUTPUT_INVENTORY), "complete", "Inventario por archivo bajo data/"],
        ["markdown", "docs/DATA_LINEAGE_WC2026.md", "complete", "Linaje raw -> modelo -> API -> frontend"],
        ["markdown", "docs/DATASETS_EXPLAINED_WC2026.md", "complete", "Datasets principales explicados"],
        ["markdown", "docs/MODEL_V3_EXPLAINED.md", "complete", "Formula y componentes v3"],
        ["markdown", "docs/MODEL_V31_EXPLAINED.md", "complete", "Overlay v3.1, pesos existentes y fallback"],
        ["markdown", "docs/POISSON_AND_SCORE_MATRIX_EXPLAINED.md", "complete", "Lambdas, score matrix y 1X2"],
        ["markdown", "docs/MONTE_CARLO_SIMULATOR_EXPLAINED.md", "complete", "Match/tournament simulation"],
        ["markdown", "docs/API_FRONTEND_DATA_FLOW.md", "complete", "Endpoints, servicios y pantallas"],
        ["markdown", "docs/MODEL_VALIDATION_EXPLAINED.md", "complete", "Backtests, metricas, leakage y claims"],
        ["markdown", "docs/DRAW_CALIBRATION_EXPLAINED.md", "complete", "Draw audit y comunicacion UX"],
        ["markdown", "docs/EXPLAINABILITY_MODEL_OUTPUTS.md", "complete", "JSON de explainability y ejemplos reales"],
        ["markdown", "docs/WC2026_MODEL_TECHNICAL_WHITEPAPER.md", "complete", "Whitepaper tecnico"],
        ["markdown", "docs/WC2026_MODEL_NON_TECHNICAL_EXPLANATION.md", "complete", "Explicacion no tecnica"],
        ["csv", rel(OUTPUT_CHECKLIST), "complete", "Checklist de finalizacion documental"],
    ]
    return pd.DataFrame(rows, columns=["artifact_type", "path", "status", "notes"])


def build_explainability_examples() -> dict[str, Any]:
    examples: dict[str, Any] = {}
    try:
        from backend.services.explainability_service import explain_match_prediction
    except Exception as exc:
        return {"error": f"Could not import explainability service: {exc}"}

    for team_a, team_b in (("France", "Spain"), ("Brazil", "Argentina"), ("Mexico", "United States")):
        key = f"{team_a} vs {team_b}"
        try:
            output = explain_match_prediction(team_a, team_b)
            examples[key] = {
                "summary": output.get("summary"),
                "probabilities": output.get("probabilities"),
                "expected_goals": output.get("expected_goals"),
                "most_likely_score": output.get("most_likely_score"),
                "top_scorelines": output.get("top_scorelines", [])[:3],
                "main_drivers": output.get("main_drivers", [])[:4],
                "risk_factors": output.get("risk_factors", [])[:4],
                "data_coverage": output.get("data_coverage"),
                "disclaimer": output.get("disclaimer"),
            }
        except Exception as exc:
            examples[key] = {"error": str(exc)}
    return examples


def dataframe_to_markdown(df: pd.DataFrame | None, max_rows: int = 20) -> str:
    if df is None or df.empty:
        return "_No hay datos disponibles en el artefacto local._"
    sample = df.head(max_rows)
    return md_table([str(col) for col in sample.columns], sample.fillna("").astype(str).values.tolist())


def compact_rows(df: pd.DataFrame, columns: list[str]) -> list[list[Any]]:
    if df is None or df.empty:
        return []
    return df.fillna("").loc[:, columns].values.tolist()


def enrichment_summary(df: pd.DataFrame | None) -> str:
    if df is None or df.empty:
        return "sin archivo disponible"
    has_xg = int(pd.to_numeric(df.get("has_xg", pd.Series(dtype=int)), errors="coerce").fillna(0).astype(bool).sum())
    has_market = int(pd.to_numeric(df.get("has_market_value", pd.Series(dtype=int)), errors="coerce").fillna(0).astype(bool).sum())
    both = int(
        (
            pd.to_numeric(df.get("has_xg", pd.Series(dtype=int)), errors="coerce").fillna(0).astype(bool)
            & pd.to_numeric(df.get("has_market_value", pd.Series(dtype=int)), errors="coerce").fillna(0).astype(bool)
        ).sum()
    )
    return f"{len(df)} equipos, {has_xg} con xG, {has_market} con mercado, {both} con ambas senales"


def rows(df: pd.DataFrame | None) -> int:
    return 0 if df is None else int(len(df))


def cols(df: pd.DataFrame | None, limit: int) -> str:
    if df is None or df.empty:
        return ""
    names = [str(col) for col in df.columns[:limit]]
    if len(df.columns) > limit:
        names.append(f"... {len(df.columns) - limit} mas")
    return "`, `".join(names)


def md_table(headers: list[Any], rows_: list[list[Any]]) -> str:
    if not rows_:
        return "_Sin filas._"
    header = "| " + " | ".join(escape_md(value) for value in headers) + " |"
    sep = "| " + " | ".join("---" for _ in headers) + " |"
    body = []
    for row in rows_:
        body.append("| " + " | ".join(escape_md(value) for value in row) + " |")
    return "\n".join([header, sep, *body])


def escape_md(value: Any) -> str:
    text = "" if value is None else str(value)
    text = text.replace("\n", " ").replace("\r", " ")
    text = text.replace("|", "\\|")
    return text


def format_pct(value: float) -> str:
    return f"{value:.2f}"


def rel(path: Path) -> str:
    try:
        return path.relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


if __name__ == "__main__":
    main()
