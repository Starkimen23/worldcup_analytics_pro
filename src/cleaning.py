"""Basic reusable cleaning helpers."""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

NULL_TEXT_VALUES = {
    "n/a",
    "na",
    "nan",
    "none",
    "unknown",
    "not applicable",
}


def clean_text(value: Any) -> str | None:
    """Clean a scalar text value without applying aggressive transformations."""
    if value is None:
        return None

    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass

    text = str(value).strip()
    text = re.sub(r"\s+", " ", text)

    if not text:
        return None

    normalized_text = text.casefold()
    if normalized_text in NULL_TEXT_VALUES:
        return None

    if normalized_text.startswith("not applicable "):
        return None

    return text


def clean_person_name(value: Any) -> str | None:
    """Clean a person name while preserving valid spelling and casing."""
    return clean_text(value)


def clean_team_name(value: Any) -> str | None:
    """Clean a team name while preserving valid spelling and casing."""
    return clean_text(value)
