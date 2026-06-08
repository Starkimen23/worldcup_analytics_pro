"""Diagnose a team's model rating inputs."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DEFAULT_ENCODING  # noqa: E402
from src.fifa_ranking import normalize_team_name_for_fifa_merge  # noqa: E402
from src.paths import PROCESSED_DATA_DIR  # noqa: E402
from src.wc2026_official_data import load_team_aliases  # noqa: E402


def diagnose_team_rating(team: str) -> dict:
    ratings_path = PROCESSED_DATA_DIR / "ratings" / "team_model_ratings_v3.csv"
    if not ratings_path.exists():
        raise FileNotFoundError("team_model_ratings_v3.csv not found. Run scripts/build_team_model_ratings_v3.py first.")
    ratings = pd.read_csv(ratings_path, encoding=DEFAULT_ENCODING)
    aliases = load_team_aliases()
    query_key = normalize_team_name_for_fifa_merge(team)
    alias_matches = aliases[
        aliases[["source_name", "canonical_name"]]
        .astype(str)
        .apply(lambda row: query_key in {normalize_team_name_for_fifa_merge(row["source_name"]), normalize_team_name_for_fifa_merge(row["canonical_name"])}, axis=1)
    ]
    candidate_keys = {query_key}
    for row in alias_matches.itertuples(index=False):
        candidate_keys.add(normalize_team_name_for_fifa_merge(row.source_name))
        candidate_keys.add(normalize_team_name_for_fifa_merge(row.canonical_name))
    mask = ratings.astype(str).apply(
        lambda column: column.map(normalize_team_name_for_fifa_merge).isin(candidate_keys)
    ).any(axis=1)
    if not mask.any():
        raise ValueError(f"Team not found in ratings v3: {team}")
    row = ratings.loc[mask].sort_values("model_score_v3_rank").iloc[0]
    warnings: list[str] = []
    for field in [
        "fifa_rank",
        "fifa_points",
        "fifa_component",
        "supporting_data_component",
        "elo_rating",
        "elo_component",
        "model_score_v3",
    ]:
        if field not in row.index or pd.isna(row[field]):
            warnings.append(f"Missing {field}")
    if row.get("model_score_v3_status") == "insufficient_fifa_data":
        warnings.append("FIFA data is missing; V3 uses a conservative supporting-data fallback.")
    return {
        "team_query": team,
        "team_name_found": row.get("team_name"),
        "aliases_applied": alias_matches.to_dict("records"),
        "model_score_v3_rank": int(row.get("model_score_v3_rank")),
        "model_score_v2": _value(row, "model_score_v2"),
        "model_score_v3": _value(row, "model_score_v3"),
        "fifa_rank": _value(row, "fifa_rank"),
        "fifa_points": _value(row, "fifa_points"),
        "fifa_component": _value(row, "fifa_component"),
        "supporting_data_component": _value(row, "supporting_data_component"),
        "elo_rating": _value(row, "elo_rating"),
        "elo_component": _value(row, "elo_component"),
        "historical_component": _value(row, "historical_component"),
        "reliability_component": _value(row, "reliability_component"),
        "final_score": _value(row, "model_score_v3"),
        "status": row.get("model_score_v3_status"),
        "ranking_position": int(row.get("model_score_v3_rank")),
        "warnings": warnings,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--team", required=True)
    args = parser.parse_args()
    diagnosis = diagnose_team_rating(args.team)
    for key, value in diagnosis.items():
        print(f"{key}: {value}")


def _value(row: pd.Series, column: str):
    value = row.get(column)
    return None if pd.isna(value) else value


if __name__ == "__main__":
    main()
