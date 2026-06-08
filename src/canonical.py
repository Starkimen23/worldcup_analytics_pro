"""Build canonical dimension and fact tables from processed World Cup data."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

import pandas as pd

from src.config import DEFAULT_ENCODING
from src.competition_scope import filter_datasets_by_scope
from src.data_loader import load_all_available_csvs
from src.entities import (
    coalesce_columns,
    make_slug,
    normalize_person_name,
    normalize_team_name,
    normalize_tournament_name,
)
from src.paths import PROCESSED_DATA_DIR, ensure_directories

CANONICAL_DATA_DIR = PROCESSED_DATA_DIR / "canonical"

DIM_TEAMS_COLUMNS = [
    "team_id",
    "team_name",
    "team_slug",
    "region",
    "confederation_id",
    "confederation_name",
    "is_host_country_available",
    "source_files",
]

DIM_TOURNAMENTS_COLUMNS = [
    "tournament_id",
    "tournament_name",
    "year",
    "host_country",
    "winner",
    "runner_up",
    "third_place",
    "fourth_place",
    "start_date",
    "end_date",
    "tournament_slug",
    "source_files",
]

DIM_PLAYERS_COLUMNS = [
    "player_id",
    "player_name",
    "player_slug",
    "family_name",
    "given_name",
    "birth_date",
    "position",
    "source_files",
]

DIM_MANAGERS_COLUMNS = [
    "manager_id",
    "manager_name",
    "manager_slug",
    "country_name",
    "source_files",
]

DIM_REFEREES_COLUMNS = [
    "referee_id",
    "referee_name",
    "referee_slug",
    "country_name",
    "source_files",
]

FACT_MATCHES_COLUMNS = [
    "match_id",
    "tournament_id",
    "tournament_name",
    "match_date",
    "stage_name",
    "group_name",
    "home_team_id",
    "home_team_name",
    "away_team_id",
    "away_team_name",
    "home_team_score",
    "away_team_score",
    "extra_time",
    "penalty_shootout",
    "home_team_score_penalties",
    "away_team_score_penalties",
    "result",
    "winning_team_id",
    "winning_team_name",
    "stadium_id",
    "stadium_name",
    "city_name",
    "country_name",
    "source_file",
]

FACT_GOALS_COLUMNS = [
    "goal_id",
    "match_id",
    "tournament_id",
    "team_id",
    "team_name",
    "player_id",
    "player_name",
    "minute_label",
    "minute_regulation",
    "own_goal",
    "penalty",
    "source_file",
]

FACT_PENALTY_KICKS_COLUMNS = [
    "penalty_kick_id",
    "match_id",
    "tournament_id",
    "team_id",
    "team_name",
    "player_id",
    "player_name",
    "converted",
    "source_file",
]


def _empty_table(columns: list[str]) -> pd.DataFrame:
    return pd.DataFrame(columns=columns)


def _dataset(datasets: dict[str, pd.DataFrame], filename: str) -> pd.DataFrame:
    return datasets.get(filename, pd.DataFrame()).copy()


def _series(
    df: pd.DataFrame,
    candidates: list[str],
    default: object = None,
) -> pd.Series:
    values = coalesce_columns(df, candidates)
    if values is not None:
        return values

    return pd.Series([default] * len(df), index=df.index, dtype="object")


def _constant_series(df: pd.DataFrame, value: object) -> pd.Series:
    return pd.Series([value] * len(df), index=df.index, dtype="object")


def _normalize_series(
    series: pd.Series,
    normalizer: Callable[[object], str | None],
) -> pd.Series:
    return series.map(normalizer)


def _is_truthy_flag(value: object) -> bool:
    if pd.isna(value):
        return False

    try:
        return int(float(value)) == 1
    except (TypeError, ValueError):
        return False


def _person_name_from_parts(df: pd.DataFrame) -> pd.Series:
    given_names = _series(df, ["given_name"])
    family_names = _series(df, ["family_name"])
    full_names = []

    for given_name, family_name in zip(given_names, family_names):
        parts = [
            str(part)
            for part in (given_name, family_name)
            if pd.notna(part) and str(part).strip()
        ]
        full_names.append(normalize_person_name(" ".join(parts)) if parts else None)

    return pd.Series(full_names, index=df.index, dtype="object")


def _derive_player_position(df: pd.DataFrame) -> pd.Series:
    positions_by_flag = [
        ("goal_keeper", "goalkeeper"),
        ("defender", "defender"),
        ("midfielder", "midfielder"),
        ("forward", "forward"),
    ]
    positions: list[str | None] = []

    for _, row in df.iterrows():
        row_positions = [
            position
            for column, position in positions_by_flag
            if column in df.columns and _is_truthy_flag(row[column])
        ]
        positions.append(", ".join(row_positions) if row_positions else None)

    return pd.Series(positions, index=df.index, dtype="object")


def _deduplicate_table(
    table: pd.DataFrame,
    id_column: str,
    slug_column: str,
) -> pd.DataFrame:
    if table.empty:
        return table

    deduped = table.copy()
    deduped["_dedupe_key"] = deduped[id_column].where(
        deduped[id_column].notna(),
        deduped[slug_column],
    )
    deduped = deduped[deduped["_dedupe_key"].notna()]
    deduped = deduped.drop_duplicates(subset=["_dedupe_key"], keep="first")
    return deduped.drop(columns=["_dedupe_key"]).reset_index(drop=True)


def _add_missing_columns(table: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    result = table.copy()
    for column in columns:
        if column not in result.columns:
            result[column] = None

    return result[columns]


def _source_files(*filenames: str) -> str:
    return ";".join(filename for filename in filenames if filename)


def _load_processed_datasets() -> dict[str, pd.DataFrame]:
    if not PROCESSED_DATA_DIR.exists():
        return {}

    datasets: dict[str, pd.DataFrame] = {}
    for file_path in sorted(PROCESSED_DATA_DIR.glob("*.csv")):
        if file_path.is_file():
            datasets[file_path.name] = pd.read_csv(
                file_path,
                encoding=DEFAULT_ENCODING,
            )

    return datasets


def _load_preferred_datasets() -> dict[str, pd.DataFrame]:
    processed_datasets = _load_processed_datasets()
    if processed_datasets:
        return processed_datasets

    return load_all_available_csvs()


def build_dim_teams(datasets: dict[str, pd.DataFrame]) -> pd.DataFrame:
    teams = _dataset(datasets, "teams.csv")
    if teams.empty:
        return _empty_table(DIM_TEAMS_COLUMNS)

    matches = _dataset(datasets, "matches.csv")
    if not matches.empty and "team_id" in teams.columns:
        active_team_ids: set[str] = set()
        for column in ("home_team_id", "away_team_id", "team_id"):
            if column in matches.columns:
                active_team_ids.update(matches[column].dropna().astype(str))
        if active_team_ids:
            teams = teams[teams["team_id"].astype(str).isin(active_team_ids)].copy()

    host_countries = _dataset(datasets, "host_countries.csv")
    host_team_ids = set(_series(host_countries, ["team_id"]).dropna().astype(str))
    host_team_names = {
        normalize_team_name(value)
        for value in _series(host_countries, ["team_name"]).dropna()
    }

    table = pd.DataFrame(
        {
            "team_id": _series(teams, ["team_id"]),
            "team_name": _normalize_series(_series(teams, ["team_name"]), normalize_team_name),
            "region": _series(teams, ["region_name", "region"]),
            "confederation_id": _series(teams, ["confederation_id"]),
            "confederation_name": _series(teams, ["confederation_name"]),
        }
    )
    table["team_slug"] = table["team_name"].map(make_slug)

    if host_countries.empty:
        table["is_host_country_available"] = None
        source_files = "teams.csv"
    else:
        table["is_host_country_available"] = table.apply(
            lambda row: row["team_id"] in host_team_ids
            or row["team_name"] in host_team_names,
            axis=1,
        )
        source_files = _source_files("teams.csv", "host_countries.csv")

    table["source_files"] = source_files
    table = _add_missing_columns(table, DIM_TEAMS_COLUMNS)
    return _deduplicate_table(table, "team_id", "team_slug")


def build_dim_tournaments(datasets: dict[str, pd.DataFrame]) -> pd.DataFrame:
    tournaments = _dataset(datasets, "tournaments.csv")
    if tournaments.empty:
        return _empty_table(DIM_TOURNAMENTS_COLUMNS)

    table = pd.DataFrame(
        {
            "tournament_id": _series(tournaments, ["tournament_id"]),
            "tournament_name": _normalize_series(
                _series(tournaments, ["tournament_name"]),
                normalize_tournament_name,
            ),
            "year": _series(tournaments, ["year"]),
            "host_country": _normalize_series(
                _series(tournaments, ["host_country"]),
                normalize_team_name,
            ),
            "winner": _normalize_series(_series(tournaments, ["winner"]), normalize_team_name),
            "start_date": _series(tournaments, ["start_date"]),
            "end_date": _series(tournaments, ["end_date"]),
        }
    )

    standings = _dataset(datasets, "tournament_standings.csv")
    source_files = "tournaments.csv"
    if not standings.empty and {"tournament_id", "position", "team_name"}.issubset(
        standings.columns
    ):
        podium = standings[standings["position"].isin([1, 2, 3, 4])].copy()
        podium["team_name"] = podium["team_name"].map(normalize_team_name)
        podium = podium.pivot_table(
            index="tournament_id",
            columns="position",
            values="team_name",
            aggfunc="first",
        ).reset_index()
        podium = podium.rename(
            columns={
                1: "winner_from_standings",
                2: "runner_up",
                3: "third_place",
                4: "fourth_place",
            }
        )
        table = table.merge(podium, on="tournament_id", how="left")
        table["winner"] = table["winner"].where(
            table["winner"].notna(),
            table.get("winner_from_standings"),
        )
        table = table.drop(
            columns=[column for column in ["winner_from_standings"] if column in table],
        )
        source_files = _source_files("tournaments.csv", "tournament_standings.csv")

    table["tournament_slug"] = table["tournament_name"].map(make_slug)
    table["source_files"] = source_files
    table = _add_missing_columns(table, DIM_TOURNAMENTS_COLUMNS)
    return _deduplicate_table(table, "tournament_id", "tournament_slug")


def build_dim_players(datasets: dict[str, pd.DataFrame]) -> pd.DataFrame:
    players = _dataset(datasets, "players.csv")
    if players.empty:
        return _empty_table(DIM_PLAYERS_COLUMNS)

    table = pd.DataFrame(
        {
            "player_id": _series(players, ["player_id"]),
            "family_name": _normalize_series(
                _series(players, ["family_name"]),
                normalize_person_name,
            ),
            "given_name": _normalize_series(
                _series(players, ["given_name"]),
                normalize_person_name,
            ),
            "birth_date": _series(players, ["birth_date"]),
        }
    )
    table["player_name"] = _person_name_from_parts(table)
    table["player_slug"] = table["player_name"].map(make_slug)
    table["position"] = _derive_player_position(players)
    table["source_files"] = "players.csv"
    table = _add_missing_columns(table, DIM_PLAYERS_COLUMNS)
    return _deduplicate_table(table, "player_id", "player_slug")


def build_dim_managers(datasets: dict[str, pd.DataFrame]) -> pd.DataFrame:
    managers = _dataset(datasets, "managers.csv")
    if managers.empty:
        return _empty_table(DIM_MANAGERS_COLUMNS)

    table = pd.DataFrame(
        {
            "manager_id": _series(managers, ["manager_id"]),
            "country_name": _normalize_series(
                _series(managers, ["country_name"]),
                normalize_team_name,
            ),
        }
    )
    table["manager_name"] = _person_name_from_parts(managers)
    table["manager_slug"] = table["manager_name"].map(make_slug)
    table["source_files"] = "managers.csv"
    table = _add_missing_columns(table, DIM_MANAGERS_COLUMNS)
    return _deduplicate_table(table, "manager_id", "manager_slug")


def build_dim_referees(datasets: dict[str, pd.DataFrame]) -> pd.DataFrame:
    referees = _dataset(datasets, "referees.csv")
    if referees.empty:
        return _empty_table(DIM_REFEREES_COLUMNS)

    table = pd.DataFrame(
        {
            "referee_id": _series(referees, ["referee_id"]),
            "country_name": _normalize_series(
                _series(referees, ["country_name"]),
                normalize_team_name,
            ),
        }
    )
    table["referee_name"] = _person_name_from_parts(referees)
    table["referee_slug"] = table["referee_name"].map(make_slug)
    table["source_files"] = "referees.csv"
    table = _add_missing_columns(table, DIM_REFEREES_COLUMNS)
    return _deduplicate_table(table, "referee_id", "referee_slug")


def build_fact_matches(datasets: dict[str, pd.DataFrame]) -> pd.DataFrame:
    matches = _dataset(datasets, "matches.csv")
    if matches.empty:
        return _empty_table(FACT_MATCHES_COLUMNS)

    table = pd.DataFrame(
        {
            "match_id": _series(matches, ["match_id"]),
            "tournament_id": _series(matches, ["tournament_id"]),
            "tournament_name": _normalize_series(
                _series(matches, ["tournament_name"]),
                normalize_tournament_name,
            ),
            "match_date": _series(matches, ["match_date"]),
            "stage_name": _series(matches, ["stage_name"]),
            "group_name": _series(matches, ["group_name"]),
            "home_team_id": _series(matches, ["home_team_id"]),
            "home_team_name": _normalize_series(
                _series(matches, ["home_team_name"]),
                normalize_team_name,
            ),
            "away_team_id": _series(matches, ["away_team_id"]),
            "away_team_name": _normalize_series(
                _series(matches, ["away_team_name"]),
                normalize_team_name,
            ),
            "home_team_score": _series(matches, ["home_team_score"]),
            "away_team_score": _series(matches, ["away_team_score"]),
            "extra_time": _series(matches, ["extra_time"]),
            "penalty_shootout": _series(matches, ["penalty_shootout"]),
            "home_team_score_penalties": _series(matches, ["home_team_score_penalties"]),
            "away_team_score_penalties": _series(matches, ["away_team_score_penalties"]),
            "result": _series(matches, ["result"]),
            "stadium_id": _series(matches, ["stadium_id"]),
            "stadium_name": _series(matches, ["stadium_name"]),
            "city_name": _series(matches, ["city_name"]),
            "country_name": _series(matches, ["country_name"]),
        }
    )
    table["winning_team_id"] = None
    table["winning_team_name"] = None

    home_wins = _series(matches, ["home_team_win"], default=0).map(_is_truthy_flag)
    away_wins = _series(matches, ["away_team_win"], default=0).map(_is_truthy_flag)
    table.loc[home_wins, "winning_team_id"] = table.loc[home_wins, "home_team_id"]
    table.loc[home_wins, "winning_team_name"] = table.loc[home_wins, "home_team_name"]
    table.loc[away_wins, "winning_team_id"] = table.loc[away_wins, "away_team_id"]
    table.loc[away_wins, "winning_team_name"] = table.loc[away_wins, "away_team_name"]

    table["source_file"] = "matches.csv"
    return _add_missing_columns(table, FACT_MATCHES_COLUMNS)


def build_fact_goals(datasets: dict[str, pd.DataFrame]) -> pd.DataFrame:
    goals = _dataset(datasets, "goals.csv")
    if goals.empty:
        return _empty_table(FACT_GOALS_COLUMNS)

    table = pd.DataFrame(
        {
            "goal_id": _series(goals, ["goal_id"]),
            "match_id": _series(goals, ["match_id"]),
            "tournament_id": _series(goals, ["tournament_id"]),
            "team_id": _series(goals, ["team_id"]),
            "team_name": _normalize_series(_series(goals, ["team_name"]), normalize_team_name),
            "player_id": _series(goals, ["player_id"]),
            "minute_label": _series(goals, ["minute_label"]),
            "minute_regulation": _series(goals, ["minute_regulation"]),
            "own_goal": _series(goals, ["own_goal"]),
            "penalty": _series(goals, ["penalty"]),
        }
    )
    table["player_name"] = _person_name_from_parts(goals)
    table["source_file"] = "goals.csv"
    return _add_missing_columns(table, FACT_GOALS_COLUMNS)


def build_fact_penalty_kicks(datasets: dict[str, pd.DataFrame]) -> pd.DataFrame:
    penalty_kicks = _dataset(datasets, "penalty_kicks.csv")
    if penalty_kicks.empty:
        return _empty_table(FACT_PENALTY_KICKS_COLUMNS)

    table = pd.DataFrame(
        {
            "penalty_kick_id": _series(penalty_kicks, ["penalty_kick_id"]),
            "match_id": _series(penalty_kicks, ["match_id"]),
            "tournament_id": _series(penalty_kicks, ["tournament_id"]),
            "team_id": _series(penalty_kicks, ["team_id"]),
            "team_name": _normalize_series(
                _series(penalty_kicks, ["team_name"]),
                normalize_team_name,
            ),
            "player_id": _series(penalty_kicks, ["player_id"]),
            "converted": _series(penalty_kicks, ["converted"]),
        }
    )
    table["player_name"] = _person_name_from_parts(penalty_kicks)
    table["source_file"] = "penalty_kicks.csv"
    return _add_missing_columns(table, FACT_PENALTY_KICKS_COLUMNS)


def build_all_canonical_tables(
    scope: str = "mens_world_cup",
) -> dict[str, pd.DataFrame]:
    """Build all canonical tables from processed data, with raw fallback."""
    datasets = filter_datasets_by_scope(_load_preferred_datasets(), scope)
    return {
        "dim_teams": build_dim_teams(datasets),
        "dim_tournaments": build_dim_tournaments(datasets),
        "dim_players": build_dim_players(datasets),
        "dim_managers": build_dim_managers(datasets),
        "dim_referees": build_dim_referees(datasets),
        "fact_matches": build_fact_matches(datasets),
        "fact_goals": build_fact_goals(datasets),
        "fact_penalty_kicks": build_fact_penalty_kicks(datasets),
    }


def save_canonical_tables(
    tables: dict[str, pd.DataFrame],
    output_dir: Path | None = None,
) -> dict[str, Path]:
    """Save canonical tables as CSV files and return their output paths."""
    ensure_directories()
    resolved_output_dir = output_dir or CANONICAL_DATA_DIR
    resolved_output_dir.mkdir(parents=True, exist_ok=True)

    output_paths: dict[str, Path] = {}
    for table_name, table in tables.items():
        output_path = resolved_output_dir / f"{table_name}.csv"
        table.to_csv(output_path, index=False, encoding=DEFAULT_ENCODING)
        output_paths[table_name] = output_path

    return output_paths
