"""Text and result normalization helpers for odds datasets."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

COMMON_TEAM_SUFFIXES = (
    "football club",
    "futbol club",
    "club de futbol",
    "fc",
    "cf",
    "afc",
    "sc",
)


def normalize_text(value: Any) -> str:
    """Return a lowercase, accent-free, punctuation-normalized token string."""
    if value is None:
        return ""
    text = str(value).strip().casefold()
    if not text:
        return ""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def normalize_team_name(value: Any, *, remove_suffixes: bool = True) -> str:
    """Normalize team names without doing silent fuzzy matching."""
    text = normalize_text(value)
    if not remove_suffixes or not text:
        return text

    tokens = text.split()
    changed = True
    while changed and tokens:
        changed = False
        joined = " ".join(tokens)
        for suffix in COMMON_TEAM_SUFFIXES:
            suffix_tokens = suffix.split()
            if tokens[-len(suffix_tokens) :] == suffix_tokens and len(tokens) > len(
                suffix_tokens
            ):
                tokens = tokens[: -len(suffix_tokens)]
                changed = True
                break
            if tokens[: len(suffix_tokens)] == suffix_tokens and len(tokens) > len(
                suffix_tokens
            ):
                tokens = tokens[len(suffix_tokens) :]
                changed = True
                break
        if joined == " ".join(tokens):
            changed = False
    return " ".join(tokens)


def normalize_league(value: Any) -> str:
    """Normalize a league or competition code/name."""
    return normalize_text(value).upper()


def result_1x2(home_goals: Any, away_goals: Any) -> str | None:
    """Convert final goals to a 1X2 label."""
    try:
        home = int(float(home_goals))
        away = int(float(away_goals))
    except (TypeError, ValueError):
        return None
    if home > away:
        return "home_win"
    if home < away:
        return "away_win"
    return "draw"


def outcome_to_result_label(outcome: str) -> str:
    """Map a betting outcome name to the model result label."""
    normalized = normalize_text(outcome)
    if normalized == "home":
        return "home_win"
    if normalized == "away":
        return "away_win"
    if normalized == "draw":
        return "draw"
    raise ValueError(f"Unsupported outcome: {outcome}")
