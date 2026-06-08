"""Official FIFA/Coca-Cola men's ranking integration helpers."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Any

import pandas as pd
import requests

from src.config import DEFAULT_ENCODING, FIFA_MENS_RANKING_URL
from src.paths import FIFA_EXTERNAL_DIR


FIFA_COLUMNS = [
    "fifa_rank",
    "fifa_team_name",
    "fifa_points",
    "fifa_confederation",
    "fifa_last_updated",
    "fifa_source_url",
]

REQUIRED_FIFA_COLUMNS = ["fifa_rank", "fifa_team_name", "fifa_points"]

FIFA_MATCH_COLUMNS = [
    "fifa_rank",
    "fifa_team_name",
    "fifa_points",
    "fifa_confederation",
    "fifa_last_updated",
    "fifa_source_url",
    "fifa_match_status",
]

KNOWN_TEAM_KEY_ALIASES = {
    "usa": "united states",
    "u s a": "united states",
    "united states of america": "united states",
    "ir iran": "iran",
    "iran islamic republic of": "iran",
    "korea republic": "south korea",
    "korea republic of": "south korea",
    "czechia": "czech republic",
    "turkiye": "turkey",
    "türkiye": "turkey",
}

FIFA_LATEST_PATH = FIFA_EXTERNAL_DIR / "fifa_mens_ranking_latest.csv"


def normalize_team_name_for_fifa_merge(value: object) -> str | None:
    """Create a stable, accent-insensitive team key for model/FIFA joins."""

    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    text = str(value).strip().lower()
    if not text:
        return None
    text = unicodedata.normalize("NFKD", text)
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = re.sub(r"[^\w\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return KNOWN_TEAM_KEY_ALIASES.get(text, text)


def build_fifa_manual_template(output_path: Path | None = None) -> Path:
    """Create the manual FIFA ranking CSV template."""

    path = output_path or FIFA_EXTERNAL_DIR / "fifa_mens_ranking_manual.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(columns=FIFA_COLUMNS).to_csv(path, index=False, encoding=DEFAULT_ENCODING)
    return path


def load_fifa_ranking_csv(path: Path) -> pd.DataFrame:
    """Load a FIFA ranking CSV."""

    if not path.exists():
        raise FileNotFoundError(f"FIFA ranking CSV not found: {path}")
    return pd.read_csv(path, encoding=DEFAULT_ENCODING)


def validate_fifa_ranking_df(df: pd.DataFrame) -> dict[str, Any]:
    """Validate expected FIFA ranking fields without mutating input."""

    missing_columns = [column for column in REQUIRED_FIFA_COLUMNS if column not in df.columns]
    errors = []
    warnings = []
    if missing_columns:
        errors.append("Missing required FIFA ranking columns.")
    if df.empty:
        warnings.append("FIFA ranking data is empty.")
    if "fifa_team_name" in df.columns and df["fifa_team_name"].duplicated().any():
        warnings.append("Duplicate fifa_team_name values detected.")

    return {
        "is_valid": not missing_columns,
        "missing_columns": missing_columns,
        "row_count": int(len(df)),
        "warnings": warnings,
        "errors": errors,
    }


def standardize_fifa_ranking_df(
    df: pd.DataFrame,
    source_url: str | None = None,
) -> pd.DataFrame:
    """Return standardized FIFA ranking columns and merge key."""

    standardized = df.copy()
    for column in FIFA_COLUMNS:
        if column not in standardized.columns:
            standardized[column] = None

    standardized = standardized[FIFA_COLUMNS].copy()
    standardized["fifa_rank"] = pd.to_numeric(
        standardized["fifa_rank"],
        errors="coerce",
    ).astype("Int64")
    standardized["fifa_points"] = pd.to_numeric(
        standardized["fifa_points"],
        errors="coerce",
    )
    standardized["fifa_team_name"] = standardized["fifa_team_name"].apply(_clean_text)
    standardized["fifa_confederation"] = standardized["fifa_confederation"].apply(_clean_text)
    standardized["fifa_last_updated"] = standardized["fifa_last_updated"].apply(_clean_text)
    if source_url:
        standardized["fifa_source_url"] = standardized["fifa_source_url"].fillna(source_url)
        standardized.loc[standardized["fifa_source_url"].astype(str).str.strip() == "", "fifa_source_url"] = source_url
    standardized["fifa_team_key"] = standardized["fifa_team_name"].apply(
        normalize_team_name_for_fifa_merge
    )
    return standardized


def merge_fifa_with_model_ratings(
    model_ratings_df: pd.DataFrame,
    fifa_df: pd.DataFrame,
) -> pd.DataFrame:
    """Left join official FIFA fields onto internal model ratings."""

    model_ratings = model_ratings_df.copy()
    model_ratings["fifa_team_key"] = model_ratings["model_team_name"].apply(
        normalize_team_name_for_fifa_merge
    )

    fifa_standard = standardize_fifa_ranking_df(fifa_df)
    fifa_columns = ["fifa_team_key", *FIFA_COLUMNS]
    fifa_standard = fifa_standard[fifa_columns].dropna(subset=["fifa_team_key"])
    fifa_standard = fifa_standard.drop_duplicates("fifa_team_key", keep="first")

    merged = model_ratings.merge(
        fifa_standard,
        on="fifa_team_key",
        how="left",
    )
    merged["fifa_match_status"] = merged["fifa_team_name"].notna().map(
        {True: "matched", False: "unmatched"}
    )
    merged = merged.drop(columns=["fifa_team_key"])
    return merged


def fetch_fifa_ranking_best_effort() -> pd.DataFrame:
    """Best-effort fetch from the official FIFA ranking page.

    FIFA's website can change and may render ranking content dynamically, so this
    function intentionally uses simple table extraction only. Manual CSV remains
    the controlled integration path.
    """

    try:
        response = requests.get(
            FIFA_MENS_RANKING_URL,
            timeout=20,
            headers={"User-Agent": "WC2026AnalyticsPro/0.1"},
        )
        response.raise_for_status()
        tables = pd.read_html(response.text)
    except Exception as exc:
        raise RuntimeError(
            "Could not fetch FIFA ranking best-effort from the official page. "
            "Use data/external/fifa/fifa_mens_ranking_manual.csv instead."
        ) from exc

    for table in tables:
        standardized = _table_to_fifa_columns(table)
        if standardized is not None and not standardized.empty:
            return standardize_fifa_ranking_df(
                standardized,
                source_url=FIFA_MENS_RANKING_URL,
            )

    raise RuntimeError(
        "No usable FIFA ranking table was found on the official page. "
        "Use the manual CSV workflow."
    )


def load_fifa_ranking(path: Path | None = None) -> pd.DataFrame:
    """Load standardized local FIFA ranking data."""
    resolved_path = path or FIFA_LATEST_PATH
    return standardize_fifa_ranking_df(load_fifa_ranking_csv(resolved_path))


def validate_fifa_ranking(df: pd.DataFrame) -> dict[str, Any]:
    """Validate local FIFA ranking rows with stricter production checks."""
    validation = validate_fifa_ranking_df(df)
    errors = list(validation["errors"])
    warnings = list(validation["warnings"])
    if "fifa_rank" in df.columns:
        ranks = pd.to_numeric(df["fifa_rank"], errors="coerce")
        if ranks.isna().any():
            errors.append("fifa_rank contains non-numeric values.")
        if ranks.dropna().duplicated().any():
            errors.append("fifa_rank values must be unique.")
    if "fifa_points" in df.columns:
        points = pd.to_numeric(df["fifa_points"], errors="coerce")
        if points.isna().any():
            errors.append("fifa_points contains non-numeric values.")
    if "fifa_team_name" in df.columns and df["fifa_team_name"].isna().any():
        errors.append("fifa_team_name cannot contain missing values.")
    if "fifa_last_updated" not in df.columns or df["fifa_last_updated"].dropna().empty:
        warnings.append("fifa_last_updated is missing or empty.")
    validation["errors"] = errors
    validation["warnings"] = warnings
    validation["is_valid"] = len(errors) == 0 and len(validation["missing_columns"]) == 0
    return validation


def merge_fifa_ranking_with_ratings(
    ratings_df: pd.DataFrame,
    fifa_df: pd.DataFrame,
    aliases_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Merge FIFA ranking into ratings using optional aliases."""
    ratings = ratings_df.copy()
    fifa = standardize_fifa_ranking_df(fifa_df)
    name_column = "model_team_name" if "model_team_name" in ratings.columns else "team_name"
    alias_map = _alias_key_map(aliases_df)
    ratings["_fifa_key"] = ratings[name_column].map(lambda value: alias_map.get(normalize_team_name_for_fifa_merge(value), normalize_team_name_for_fifa_merge(value)))
    fifa["_fifa_key"] = fifa["fifa_team_name"].map(lambda value: alias_map.get(normalize_team_name_for_fifa_merge(value), normalize_team_name_for_fifa_merge(value)))
    fifa = fifa.drop_duplicates("_fifa_key", keep="first")
    merged = ratings.merge(
        fifa[["_fifa_key", *FIFA_COLUMNS]],
        on="_fifa_key",
        how="left",
        suffixes=("", "_fifa_latest"),
    )
    for column in FIFA_COLUMNS:
        latest_column = f"{column}_fifa_latest"
        if latest_column in merged.columns:
            if column in merged.columns:
                merged[column] = merged[latest_column].combine_first(merged[column])
            else:
                merged[column] = merged[latest_column]
            merged = merged.drop(columns=[latest_column])
    merged["fifa_match_status"] = merged["fifa_team_name"].notna().map({True: "matched", False: "unmatched"})
    return merged.drop(columns=["_fifa_key"])


def build_fifa_strength_score(fifa_df: pd.DataFrame) -> pd.DataFrame:
    """Add 0-100 FIFA strength score, primarily from official points."""
    fifa = standardize_fifa_ranking_df(fifa_df)
    points = pd.to_numeric(fifa["fifa_points"], errors="coerce")
    if points.notna().sum() > 1 and points.max() != points.min():
        fifa["fifa_strength_score"] = ((points - points.min()) / (points.max() - points.min()) * 100).round(2)
    elif points.notna().sum() == 1:
        fifa["fifa_strength_score"] = points.notna().map({True: 100.0, False: None})
    else:
        rank = pd.to_numeric(fifa["fifa_rank"], errors="coerce")
        if rank.notna().sum() == 1 or rank.max() == rank.min():
            fifa["fifa_strength_score"] = rank.notna().map({True: 100.0, False: None})
        else:
            fifa["fifa_strength_score"] = ((rank.max() - rank) / (rank.max() - rank.min()) * 100).round(2)
    return fifa


def _table_to_fifa_columns(table: pd.DataFrame) -> pd.DataFrame | None:
    rename_map: dict[str, str] = {}
    for column in table.columns:
        normalized = normalize_team_name_for_fifa_merge(str(column)) or ""
        if normalized in {"rank", "ranking", "rk"}:
            rename_map[column] = "fifa_rank"
        elif normalized in {"team", "country", "member association"}:
            rename_map[column] = "fifa_team_name"
        elif normalized in {"points", "total points", "pts"}:
            rename_map[column] = "fifa_points"
        elif normalized in {"confederation", "confed"}:
            rename_map[column] = "fifa_confederation"

    candidate = table.rename(columns=rename_map)
    if not set(REQUIRED_FIFA_COLUMNS).issubset(candidate.columns):
        return None
    return candidate


def _alias_key_map(aliases_df: pd.DataFrame | None) -> dict[str | None, str | None]:
    if aliases_df is None or aliases_df.empty:
        return {}
    if not {"source_name", "canonical_name"}.issubset(aliases_df.columns):
        return {}
    return {
        normalize_team_name_for_fifa_merge(row.source_name): normalize_team_name_for_fifa_merge(row.canonical_name)
        for row in aliases_df.itertuples(index=False)
        if pd.notna(row.source_name) and pd.notna(row.canonical_name)
    }


def _clean_text(value: object) -> str | None:
    if value is None or pd.isna(value):
        return None
    text = str(value).strip()
    return text or None
