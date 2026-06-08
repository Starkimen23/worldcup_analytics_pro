"""Entity normalization helpers for canonical tables."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

import pandas as pd

from src.cleaning import clean_person_name, clean_team_name, clean_text


def normalize_entity_name(value: object) -> str | None:
    """Normalize a generic entity name without applying aggressive rules."""
    return clean_text(value)


def normalize_team_name(value: object) -> str | None:
    """Normalize a team name while preserving valid characters and casing."""
    return clean_team_name(value)


def normalize_person_name(value: object) -> str | None:
    """Normalize a person name while preserving valid characters and casing."""
    return clean_person_name(value)


def normalize_tournament_name(value: object) -> str | None:
    """Normalize a tournament name while preserving valid characters and casing."""
    return clean_text(value)


def make_slug(value: object) -> str | None:
    """Create a simple ASCII slug for stable joins and readable IDs."""
    normalized = clean_text(value)
    if normalized is None:
        return None

    ascii_text = (
        unicodedata.normalize("NFKD", normalized)
        .encode("ascii", "ignore")
        .decode("ascii")
    )
    slug = ascii_text.casefold()
    slug = re.sub(r"[^a-z0-9]+", "-", slug)
    slug = re.sub(r"-+", "-", slug).strip("-")

    return slug or None


def coalesce_columns(df: pd.DataFrame, candidates: list[str]) -> pd.Series | None:
    """Return the first non-null value across existing candidate columns."""
    existing_columns = [column for column in candidates if column in df.columns]
    if not existing_columns:
        return None

    if len(existing_columns) == 1:
        return df[existing_columns[0]].copy()

    return df[existing_columns].bfill(axis=1).iloc[:, 0]
