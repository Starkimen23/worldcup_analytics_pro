"""Historical team feature builders based on canonical tables."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from src.config import DEFAULT_ENCODING
from src.paths import PROCESSED_DATA_DIR, ensure_directories

CANONICAL_DATA_DIR = PROCESSED_DATA_DIR / "canonical"
FEATURES_DATA_DIR = PROCESSED_DATA_DIR / "features"

TEAM_MATCH_RECORD_COLUMNS = [
    "match_id",
    "tournament_id",
    "tournament_name",
    "match_date",
    "stage_name",
    "team_id",
    "team_name",
    "opponent_team_id",
    "opponent_team_name",
    "goals_for",
    "goals_against",
    "goal_difference",
    "result",
    "is_win",
    "is_draw",
    "is_loss",
    "is_home_team",
    "went_to_extra_time",
    "went_to_penalties",
]

TEAM_HISTORICAL_FEATURE_COLUMNS = [
    "team_id",
    "team_name",
    "matches_played",
    "wins",
    "draws",
    "losses",
    "goals_for",
    "goals_against",
    "goal_difference",
    "win_rate",
    "draw_rate",
    "loss_rate",
    "avg_goals_for",
    "avg_goals_against",
    "tournaments_played",
    "first_tournament_year",
    "last_tournament_year",
    "group_stage_matches",
    "knockout_matches",
    "final_matches",
    "titles",
    "runner_up_finishes",
    "third_place_finishes",
    "fourth_place_finishes",
    "penalty_shootouts",
    "penalty_shootout_wins",
    "penalty_kicks_taken",
    "penalty_kicks_converted",
    "penalty_conversion_rate",
]


def load_canonical_tables() -> dict[str, pd.DataFrame]:
    """Load canonical CSV tables from data/processed/canonical."""
    if not CANONICAL_DATA_DIR.exists():
        return {}

    tables: dict[str, pd.DataFrame] = {}
    for file_path in sorted(CANONICAL_DATA_DIR.glob("*.csv")):
        if file_path.is_file():
            tables[file_path.stem] = pd.read_csv(
                file_path,
                encoding=DEFAULT_ENCODING,
            )

    return tables


def _empty_table(columns: list[str]) -> pd.DataFrame:
    return pd.DataFrame(columns=columns)


def _get_value(row: pd.Series, column: str, default: Any = None) -> Any:
    if column not in row.index:
        return default

    value = row[column]
    return default if pd.isna(value) else value


def _to_number(value: Any) -> float | None:
    if value is None or pd.isna(value):
        return None

    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _to_int_like(value: Any) -> int | None:
    number = _to_number(value)
    if number is None:
        return None

    return int(number)


def _is_truthy_flag(value: Any) -> bool:
    number = _to_number(value)
    if number is None:
        return False

    return int(number) == 1


def _add_missing_columns(table: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    result = table.copy()
    for column in columns:
        if column not in result.columns:
            result[column] = None

    return result[columns]


def _derive_team_result(
    *,
    team_id: Any,
    opponent_team_id: Any,
    goals_for: int | None,
    goals_against: int | None,
    winning_team_id: Any,
    match_result: Any,
    is_home_team: bool,
) -> str | None:
    if winning_team_id is not None:
        if str(winning_team_id) == str(team_id):
            return "win"
        if str(winning_team_id) == str(opponent_team_id):
            return "loss"

    if goals_for is not None and goals_against is not None:
        if goals_for > goals_against:
            return "win"
        if goals_for < goals_against:
            return "loss"
        return "draw"

    if isinstance(match_result, str):
        normalized_result = match_result.casefold().strip()
        if "draw" in normalized_result:
            return "draw"
        if "home" in normalized_result and "win" in normalized_result:
            return "win" if is_home_team else "loss"
        if "away" in normalized_result and "win" in normalized_result:
            return "loss" if is_home_team else "win"

    return None


def _build_team_match_record(row: pd.Series, *, is_home_team: bool) -> dict[str, Any]:
    team_prefix = "home" if is_home_team else "away"
    opponent_prefix = "away" if is_home_team else "home"

    goals_for = _to_int_like(_get_value(row, f"{team_prefix}_team_score"))
    goals_against = _to_int_like(_get_value(row, f"{opponent_prefix}_team_score"))
    goal_difference = (
        goals_for - goals_against
        if goals_for is not None and goals_against is not None
        else None
    )
    team_id = _get_value(row, f"{team_prefix}_team_id")
    opponent_team_id = _get_value(row, f"{opponent_prefix}_team_id")
    result = _derive_team_result(
        team_id=team_id,
        opponent_team_id=opponent_team_id,
        goals_for=goals_for,
        goals_against=goals_against,
        winning_team_id=_get_value(row, "winning_team_id"),
        match_result=_get_value(row, "result"),
        is_home_team=is_home_team,
    )

    return {
        "match_id": _get_value(row, "match_id"),
        "tournament_id": _get_value(row, "tournament_id"),
        "tournament_name": _get_value(row, "tournament_name"),
        "match_date": _get_value(row, "match_date"),
        "stage_name": _get_value(row, "stage_name"),
        "team_id": team_id,
        "team_name": _get_value(row, f"{team_prefix}_team_name"),
        "opponent_team_id": opponent_team_id,
        "opponent_team_name": _get_value(row, f"{opponent_prefix}_team_name"),
        "goals_for": goals_for,
        "goals_against": goals_against,
        "goal_difference": goal_difference,
        "result": result,
        "is_win": result == "win",
        "is_draw": result == "draw",
        "is_loss": result == "loss",
        "is_home_team": is_home_team,
        "went_to_extra_time": _is_truthy_flag(_get_value(row, "extra_time")),
        "went_to_penalties": _is_truthy_flag(_get_value(row, "penalty_shootout")),
    }


def build_team_match_records(matches_df: pd.DataFrame) -> pd.DataFrame:
    """Expand fact_matches to one row per team per match.

    The team-level ``result`` is derived from ``winning_team_id`` when available,
    then from goals, then from the match result label. If it cannot be derived,
    the result is left null and all outcome flags are False.
    """
    if matches_df.empty:
        return _empty_table(TEAM_MATCH_RECORD_COLUMNS)

    records: list[dict[str, Any]] = []
    matches = matches_df.copy()

    for _, row in matches.iterrows():
        records.append(_build_team_match_record(row, is_home_team=True))
        records.append(_build_team_match_record(row, is_home_team=False))

    return pd.DataFrame(records, columns=TEAM_MATCH_RECORD_COLUMNS)


def _dataset(tables: dict[str, pd.DataFrame], table_name: str) -> pd.DataFrame:
    return tables.get(table_name, pd.DataFrame()).copy()


def _round_rate(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    safe_denominator = denominator.replace(0, pd.NA)
    return (numerator / safe_denominator).fillna(0).round(4)


def _stage_counts(records: pd.DataFrame) -> pd.DataFrame:
    if records.empty:
        return pd.DataFrame(columns=["team_id"])

    stage_names = records["stage_name"].fillna("").astype(str).str.casefold()
    has_stage_name = stage_names.str.strip() != ""
    staged = records[["team_id"]].copy()
    staged["group_stage_matches"] = stage_names.str.contains("group").astype(int)
    staged["knockout_matches"] = (
        has_stage_name & ~stage_names.str.contains("group")
    ).astype(int)
    staged["final_matches"] = (stage_names.str.strip() == "final").astype(int)

    return staged.groupby("team_id", dropna=False).sum(numeric_only=True).reset_index()


def _tournament_year_features(
    records: pd.DataFrame,
    dim_tournaments: pd.DataFrame,
) -> pd.DataFrame:
    columns = [
        "team_id",
        "tournaments_played",
        "first_tournament_year",
        "last_tournament_year",
    ]
    if records.empty:
        return pd.DataFrame(columns=columns)

    team_tournaments = records[["team_id", "tournament_id"]].drop_duplicates()
    if not dim_tournaments.empty and {"tournament_id", "year"}.issubset(
        dim_tournaments.columns
    ):
        team_tournaments = team_tournaments.merge(
            dim_tournaments[["tournament_id", "year"]],
            on="tournament_id",
            how="left",
        )
    else:
        team_tournaments["year"] = None

    year_features = team_tournaments.groupby("team_id", dropna=False).agg(
        tournaments_played=("tournament_id", "nunique"),
        first_tournament_year=("year", "min"),
        last_tournament_year=("year", "max"),
    )
    return year_features.reset_index()[columns]


def _podium_features(
    dim_teams: pd.DataFrame,
    dim_tournaments: pd.DataFrame,
) -> pd.DataFrame:
    columns = [
        "team_id",
        "titles",
        "runner_up_finishes",
        "third_place_finishes",
        "fourth_place_finishes",
    ]
    if dim_teams.empty:
        return pd.DataFrame(columns=columns)

    podium = dim_teams[["team_id", "team_name"]].copy()
    tournament_columns = {
        "winner": "titles",
        "runner_up": "runner_up_finishes",
        "third_place": "third_place_finishes",
        "fourth_place": "fourth_place_finishes",
    }

    for tournament_column, output_column in tournament_columns.items():
        if tournament_column in dim_tournaments.columns:
            counts = dim_tournaments[tournament_column].value_counts(dropna=True)
            podium[output_column] = podium["team_name"].map(counts).fillna(0).astype(int)
        else:
            podium[output_column] = 0

    return podium.drop(columns=["team_name"])[columns]


def _penalty_kick_features(fact_penalty_kicks: pd.DataFrame) -> pd.DataFrame:
    columns = ["team_id", "penalty_kicks_taken", "penalty_kicks_converted"]
    if fact_penalty_kicks.empty or "team_id" not in fact_penalty_kicks.columns:
        return pd.DataFrame(columns=columns)

    penalties = fact_penalty_kicks.copy()
    penalties["converted_flag"] = penalties.get("converted", 0).map(_is_truthy_flag)
    grouped = penalties.groupby("team_id", dropna=False).agg(
        penalty_kicks_taken=("team_id", "size"),
        penalty_kicks_converted=("converted_flag", "sum"),
    )
    return grouped.reset_index()[columns]


def _base_team_table(
    dim_teams: pd.DataFrame,
    records: pd.DataFrame,
) -> pd.DataFrame:
    if not dim_teams.empty and {"team_id", "team_name"}.issubset(dim_teams.columns):
        base = dim_teams[["team_id", "team_name"]].copy()
    else:
        base = pd.DataFrame(columns=["team_id", "team_name"])

    if not records.empty:
        record_teams = records[["team_id", "team_name"]].drop_duplicates()
        base = pd.concat([base, record_teams], ignore_index=True)

    if base.empty:
        return pd.DataFrame(columns=["team_id", "team_name"])

    return base.drop_duplicates(subset=["team_id"], keep="first").reset_index(drop=True)


def build_team_historical_features(
    tables: dict[str, pd.DataFrame],
) -> pd.DataFrame:
    """Build aggregate historical team features from canonical tables."""
    dim_teams = _dataset(tables, "dim_teams")
    dim_tournaments = _dataset(tables, "dim_tournaments")
    fact_matches = _dataset(tables, "fact_matches")
    fact_penalty_kicks = _dataset(tables, "fact_penalty_kicks")

    records = build_team_match_records(fact_matches)
    base = _base_team_table(dim_teams, records)
    if base.empty:
        return _empty_table(TEAM_HISTORICAL_FEATURE_COLUMNS)

    if records.empty:
        aggregates = pd.DataFrame(columns=["team_id"])
    else:
        numeric_records = records.copy()
        for column in ("goals_for", "goals_against", "goal_difference"):
            numeric_records[column] = pd.to_numeric(
                numeric_records[column],
                errors="coerce",
            ).fillna(0)

        aggregates = numeric_records.groupby("team_id", dropna=False).agg(
            matches_played=("match_id", "count"),
            wins=("is_win", "sum"),
            draws=("is_draw", "sum"),
            losses=("is_loss", "sum"),
            goals_for=("goals_for", "sum"),
            goals_against=("goals_against", "sum"),
            goal_difference=("goal_difference", "sum"),
            penalty_shootouts=("went_to_penalties", "sum"),
            penalty_shootout_wins=(
                "is_win",
                lambda values: int(
                    values[
                        numeric_records.loc[values.index, "went_to_penalties"]
                    ].sum()
                ),
            ),
        ).reset_index()

    features = base.merge(aggregates, on="team_id", how="left")
    features = features.merge(
        _tournament_year_features(records, dim_tournaments),
        on="team_id",
        how="left",
    )
    features = features.merge(_stage_counts(records), on="team_id", how="left")
    features = features.merge(
        _podium_features(base, dim_tournaments),
        on="team_id",
        how="left",
    )
    features = features.merge(
        _penalty_kick_features(fact_penalty_kicks),
        on="team_id",
        how="left",
    )

    count_columns = [
        "matches_played",
        "wins",
        "draws",
        "losses",
        "goals_for",
        "goals_against",
        "goal_difference",
        "tournaments_played",
        "group_stage_matches",
        "knockout_matches",
        "final_matches",
        "titles",
        "runner_up_finishes",
        "third_place_finishes",
        "fourth_place_finishes",
        "penalty_shootouts",
        "penalty_shootout_wins",
        "penalty_kicks_taken",
        "penalty_kicks_converted",
    ]
    for column in count_columns:
        if column not in features.columns:
            features[column] = 0
        features[column] = features[column].fillna(0).astype(int)

    features["win_rate"] = _round_rate(features["wins"], features["matches_played"])
    features["draw_rate"] = _round_rate(features["draws"], features["matches_played"])
    features["loss_rate"] = _round_rate(features["losses"], features["matches_played"])
    features["avg_goals_for"] = _round_rate(
        features["goals_for"],
        features["matches_played"],
    )
    features["avg_goals_against"] = _round_rate(
        features["goals_against"],
        features["matches_played"],
    )
    features["penalty_conversion_rate"] = _round_rate(
        features["penalty_kicks_converted"],
        features["penalty_kicks_taken"],
    )

    features = _add_missing_columns(features, TEAM_HISTORICAL_FEATURE_COLUMNS)
    return features.sort_values(["matches_played", "team_name"], ascending=[False, True])


def save_team_features(
    features_df: pd.DataFrame,
    output_path: Path | None = None,
) -> Path:
    """Save team historical features and return the output path."""
    ensure_directories()
    resolved_output_path = output_path or (
        FEATURES_DATA_DIR / "team_historical_features.csv"
    )
    resolved_output_path.parent.mkdir(parents=True, exist_ok=True)
    features_df.to_csv(resolved_output_path, index=False, encoding=DEFAULT_ENCODING)
    return resolved_output_path
