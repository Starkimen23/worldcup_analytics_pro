"""Transfermarkt CC0 dataset ingestion for real market values."""

from __future__ import annotations

import gzip
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from src.config import DEFAULT_ENCODING
from src.data_provenance import build_provenance_record, save_provenance
from src.enrichment_features.market_value_features import (
    build_market_value_features,
    save_market_value_features,
    save_player_market_values,
)
from src.paths import ENRICHMENT_DATA_DIR, TRANSFERMARKT_EXTERNAL_DIR

BASE_URL = "https://pub-e682421888d945d684bcae8890b0ec20.r2.dev/data"
SOURCE_NAME = "dcaribou/transfermarkt-datasets"
SOURCE_URL = "https://github.com/dcaribou/transfermarkt-datasets"


@dataclass(frozen=True)
class TransfermarktIngestionSummary:
    players_downloaded: int
    valuations_downloaded: int
    national_teams_downloaded: int
    player_market_value_rows: int
    team_market_value_rows: int
    national_teams_with_values: int


def ingest_transfermarkt_market_values(refresh: bool = False) -> TransfermarktIngestionSummary:
    """Download CC0 Transfermarkt dataset tables and normalize market values."""
    TRANSFERMARKT_EXTERNAL_DIR.mkdir(parents=True, exist_ok=True)
    ENRICHMENT_DATA_DIR.mkdir(parents=True, exist_ok=True)
    players = _read_table("players", refresh=refresh)
    valuations = _read_table("player_valuations", refresh=refresh)
    national_teams = _read_table("national_teams", refresh=refresh)
    clubs = _read_table("clubs", refresh=refresh)

    player_values = normalize_transfermarkt_player_values(players, valuations, national_teams, clubs)
    team_values_input = _combine_direct_and_player_market_values(
        _national_team_market_value_rows(national_teams),
        _player_market_value_squad_rows(player_values),
    )
    team_values = build_market_value_features(None, team_values_input)
    save_player_market_values(player_values)
    save_market_value_features(team_values)
    save_provenance(
        [
            build_provenance_record(
                dataset="player_market_value",
                source=SOURCE_NAME,
                source_detail=SOURCE_URL,
                df=player_values,
                value_column="market_value_eur",
                limitations="CC0 prepared dataset derived from Transfermarkt pages; national_team uses current_national_team_id when present and country_of_citizenship fallback otherwise.",
            ),
            build_provenance_record(
                dataset="team_market_value_features",
                source=SOURCE_NAME,
                source_detail=SOURCE_URL,
                df=team_values,
                value_column="market_value_score",
                limitations="Team value uses national_teams.total_market_value when available; otherwise top-26 player market values by national_team are aggregated.",
            ),
        ]
    )
    return TransfermarktIngestionSummary(
        players_downloaded=len(players),
        valuations_downloaded=len(valuations),
        national_teams_downloaded=len(national_teams),
        player_market_value_rows=len(player_values),
        team_market_value_rows=len(team_values),
        national_teams_with_values=int(player_values["national_team"].nunique()) if not player_values.empty else 0,
    )


def normalize_transfermarkt_player_values(
    players: pd.DataFrame,
    valuations: pd.DataFrame,
    national_teams: pd.DataFrame,
    clubs: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Normalize current player market values and national-team links."""
    if players.empty:
        return pd.DataFrame(columns=["player_id", "player_name", "team", "national_team", "market_value_eur", "source", "as_of_date"])
    df = players.copy()
    player_id_col = _first_column(df, ["player_id"])
    name_col = _first_column(df, ["name", "player_name", "pretty_name"])
    value_col = _first_column(df, ["market_value_in_eur", "market_value_eur", "highest_market_value_in_eur"])
    national_team_col = _first_column(df, ["current_national_team_id", "national_team_id"])
    club_col = _first_column(df, ["current_club_id", "club_id"])
    if not all([player_id_col, name_col, national_team_col]):
        return pd.DataFrame(columns=["player_id", "player_name", "team", "national_team", "market_value_eur", "source", "as_of_date"])

    latest = _latest_valuations(valuations)
    df["_player_id"] = _clean_id_series(df[player_id_col])
    if not latest.empty:
        df = df.merge(latest, left_on="_player_id", right_on="player_id", how="left", suffixes=("", "_latest"))
    if value_col:
        df["market_value_eur"] = pd.to_numeric(df.get("market_value_in_eur_latest"), errors="coerce").combine_first(
            pd.to_numeric(df[value_col], errors="coerce")
        )
    else:
        df["market_value_eur"] = pd.to_numeric(df.get("market_value_in_eur_latest"), errors="coerce")

    team_names = _national_team_names(national_teams)
    team_names_by_country = _national_team_names_by_country(national_teams)
    club_names = _club_names(clubs)
    national_team = _clean_id_series(df[national_team_col]).map(team_names)
    citizenship_col = _first_column(df, ["country_of_citizenship", "country_of_birth"])
    if citizenship_col:
        citizenship = df[citizenship_col].astype(str).str.strip().map(team_names_by_country)
        national_team = national_team.combine_first(citizenship)
    df["national_team"] = national_team
    team = _clean_id_series(df[club_col]).map(club_names) if club_col else pd.Series(pd.NA, index=df.index)
    if "current_club_name" in df.columns:
        team = team.combine_first(df["current_club_name"])
    if "current_club_name_latest" in df.columns:
        team = team.combine_first(df["current_club_name_latest"])
    df["team"] = team
    df["as_of_date"] = df.get("date_latest", pd.Series(pd.NA, index=df.index))
    df["as_of_date"] = df["as_of_date"].fillna(pd.Timestamp.now(tz="UTC").date().isoformat())
    normalized = pd.DataFrame(
        {
            "player_id": df["_player_id"],
            "player_name": df[name_col],
            "team": df["team"],
            "national_team": df["national_team"],
            "market_value_eur": pd.to_numeric(df["market_value_eur"], errors="coerce"),
            "source": SOURCE_NAME,
            "as_of_date": df["as_of_date"],
        }
    )
    normalized = normalized[normalized["national_team"].notna() & normalized["market_value_eur"].notna()].copy()
    normalized["market_value_eur"] = normalized["market_value_eur"].astype(int)
    return normalized.drop_duplicates("player_id", keep="last").sort_values("market_value_eur", ascending=False).reset_index(drop=True)


def _read_table(table_name: str, refresh: bool) -> pd.DataFrame:
    path = TRANSFERMARKT_EXTERNAL_DIR / f"{table_name}.csv"
    if not path.exists() or refresh:
        _download_gzip_csv(table_name, path)
    return pd.read_csv(path, encoding=DEFAULT_ENCODING, low_memory=False)


def _download_gzip_csv(table_name: str, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    url = f"{BASE_URL}/{table_name}.csv.gz"
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "WC2026-Analytics/1.0 (+https://github.com/dcaribou/transfermarkt-datasets)",
            "Accept": "application/gzip,text/csv,*/*",
        },
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        compressed = response.read()
    output_path.write_bytes(gzip.decompress(compressed))


def _latest_valuations(valuations: pd.DataFrame) -> pd.DataFrame:
    if valuations.empty or "player_id" not in valuations.columns:
        return pd.DataFrame()
    df = valuations.copy()
    value_col = _first_column(df, ["market_value_in_eur", "market_value_eur"])
    date_col = _first_column(df, ["date", "datetime"])
    if not value_col:
        return pd.DataFrame()
    df["player_id"] = _clean_id_series(df["player_id"])
    df["market_value_in_eur_latest"] = pd.to_numeric(df[value_col], errors="coerce")
    df["date_latest"] = df[date_col] if date_col else pd.NA
    if date_col:
        df["_date"] = pd.to_datetime(df[date_col], errors="coerce")
        df = df.sort_values(["player_id", "_date"])
    output_columns = ["player_id", "market_value_in_eur_latest", "date_latest"]
    if "current_club_name" in df.columns:
        df["current_club_name_latest"] = df["current_club_name"]
        output_columns.append("current_club_name_latest")
    return df.dropna(subset=["market_value_in_eur_latest"]).drop_duplicates("player_id", keep="last")[output_columns]


def _national_team_names(national_teams: pd.DataFrame) -> dict[str, str]:
    if national_teams.empty:
        return {}
    id_col = _first_column(national_teams, ["national_team_id", "club_id"])
    name_col = _first_column(national_teams, ["name", "national_team_name", "country_name"])
    if not id_col or not name_col:
        return {}
    return dict(zip(_clean_id_series(national_teams[id_col]), national_teams[name_col].astype(str), strict=False))


def _national_team_names_by_country(national_teams: pd.DataFrame) -> dict[str, str]:
    if national_teams.empty:
        return {}
    name_col = _first_column(national_teams, ["name", "national_team_name", "country_name"])
    country_col = _first_column(national_teams, ["country_name", "name"])
    if not name_col or not country_col:
        return {}
    return dict(
        zip(
            national_teams[country_col].astype(str).str.strip(),
            national_teams[name_col].astype(str).str.strip(),
            strict=False,
        )
    )


def _national_team_market_value_rows(national_teams: pd.DataFrame) -> pd.DataFrame:
    if national_teams.empty or "total_market_value" not in national_teams.columns:
        return pd.DataFrame()
    name_col = _first_column(national_teams, ["name", "country_name"])
    if not name_col:
        return pd.DataFrame()
    df = national_teams.copy()
    df["squad_total_market_value"] = pd.to_numeric(df["total_market_value"], errors="coerce")
    df["player_count"] = pd.to_numeric(df.get("squad_size"), errors="coerce")
    df["squad_avg_market_value"] = df["squad_total_market_value"] / df["player_count"].replace(0, pd.NA)
    return pd.DataFrame(
        {
            "team_name": df[name_col],
            "squad_total_market_value": df["squad_total_market_value"],
            "squad_avg_market_value": df["squad_avg_market_value"],
            "player_count": df["player_count"],
        }
    ).dropna(subset=["team_name", "squad_total_market_value"])


def _player_market_value_squad_rows(player_values: pd.DataFrame, max_players: int = 26) -> pd.DataFrame:
    if player_values.empty:
        return pd.DataFrame()
    df = player_values.copy()
    df["market_value_eur"] = pd.to_numeric(df["market_value_eur"], errors="coerce")
    df = df.dropna(subset=["national_team", "market_value_eur"])
    if df.empty:
        return pd.DataFrame()
    df = df.sort_values(["national_team", "market_value_eur"], ascending=[True, False])
    top_players = df.groupby("national_team", dropna=False).head(max_players)
    grouped = (
        top_players.groupby("national_team", dropna=False)
        .agg(
            squad_total_market_value=("market_value_eur", "sum"),
            squad_avg_market_value=("market_value_eur", "mean"),
            player_count=("market_value_eur", "count"),
        )
        .reset_index()
        .rename(columns={"national_team": "team_name"})
    )
    return grouped


def _combine_direct_and_player_market_values(direct: pd.DataFrame, fallback: pd.DataFrame) -> pd.DataFrame:
    if direct.empty:
        return fallback
    if fallback.empty:
        return direct
    direct_teams = set(direct["team_name"].dropna().astype(str))
    missing_direct = fallback[~fallback["team_name"].astype(str).isin(direct_teams)]
    return pd.concat([direct, missing_direct], ignore_index=True)


def _club_names(clubs: pd.DataFrame | None) -> dict[str, str]:
    if clubs is None or clubs.empty:
        return {}
    id_col = _first_column(clubs, ["club_id"])
    name_col = _first_column(clubs, ["name", "club_name"])
    if not id_col or not name_col:
        return {}
    return dict(zip(_clean_id_series(clubs[id_col]), clubs[name_col].astype(str), strict=False))


def _first_column(df: pd.DataFrame, candidates: list[str]) -> str | None:
    for column in candidates:
        if column in df.columns:
            return column
    return None


def _clean_id_series(series: pd.Series) -> pd.Series:
    ids = pd.to_numeric(series, errors="coerce").astype("Int64").astype(str)
    return ids.replace("<NA>", pd.NA)
