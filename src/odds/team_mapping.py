"""Manual team alias loading and conservative matching helpers."""

from __future__ import annotations

import csv
from difflib import SequenceMatcher
from pathlib import Path
from typing import Iterable

from src.odds.normalization import normalize_team_name


def load_team_aliases(path: str | Path | None) -> dict[str, str]:
    """Load editable team aliases from a simple YAML or CSV file.

    The YAML parser is intentionally small to avoid adding a runtime dependency.
    Supported forms:

    aliases:
      "Man United": "manchester united"

    or CSV with source,target columns.
    """
    if path is None:
        return {}
    alias_path = Path(path)
    if not alias_path.exists():
        return {}
    if alias_path.suffix.casefold() == ".csv":
        return _load_alias_csv(alias_path)
    return _load_alias_yaml(alias_path)


def canonicalize_team(value: str, aliases: dict[str, str] | None = None) -> str:
    """Normalize a team and apply manual aliases only."""
    normalized = normalize_team_name(value)
    alias_map = aliases or {}
    return alias_map.get(normalized, normalized)


def fuzzy_candidates(
    value: str,
    candidate_names: Iterable[str],
    *,
    limit: int = 5,
) -> list[dict[str, object]]:
    """Return fuzzy candidates for audit, without making a join decision."""
    source = normalize_team_name(value)
    scored = [
        {
            "source_team_norm": source,
            "candidate_team_norm": normalize_team_name(candidate),
            "score": round(
                SequenceMatcher(None, source, normalize_team_name(candidate)).ratio(),
                6,
            ),
        }
        for candidate in candidate_names
    ]
    return sorted(scored, key=lambda item: float(item["score"]), reverse=True)[:limit]


def _load_alias_csv(path: Path) -> dict[str, str]:
    aliases: dict[str, str] = {}
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            source = row.get("source") or row.get("alias") or row.get("raw")
            target = row.get("target") or row.get("canonical")
            if source and target:
                aliases[normalize_team_name(source)] = normalize_team_name(target)
    return aliases


def _load_alias_yaml(path: Path) -> dict[str, str]:
    aliases: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line == "aliases:":
            continue
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        source = _strip_yaml_scalar(key)
        target = _strip_yaml_scalar(value)
        if source and target:
            aliases[normalize_team_name(source)] = normalize_team_name(target)
    return aliases


def _strip_yaml_scalar(value: str) -> str:
    stripped = value.strip().strip(",")
    if " #" in stripped:
        stripped = stripped.split(" #", 1)[0].strip()
    if (
        len(stripped) >= 2
        and stripped[0] in {'"', "'"}
        and stripped[-1] == stripped[0]
    ):
        return stripped[1:-1]
    return stripped
