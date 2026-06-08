"""Player-level analytical summaries from historical World Cup CSVs."""

from __future__ import annotations

import pandas as pd

from src.worldcup_data_loader import load_worldcup_csv
from src.enrichment_features.market_value_features import PLAYER_MARKET_VALUE_NORMALIZED_PATH

RAW_POSITION_COLUMNS = {"female", "goal_keeper", "defender", "midfielder", "forward"}

PLAYER_SUMMARY_COLUMNS = [
    "player_id",
    "display_name",
    "given_name",
    "family_name",
    "teams",
    "position",
    "age",
    "birth_date",
    "tournaments_played",
    "tournament_list",
    "matches_played",
    "starts",
    "substitute_appearances",
    "goals",
    "yellow_cards",
    "red_cards",
    "minutes",
    "market_value_eur",
    "market_value_source",
    "market_value_as_of_date",
    "data_coverage_status",
]


def map_player_position(row: pd.Series | dict) -> str:
    """Map raw binary position flags to one user-facing field."""
    getter = row.get if hasattr(row, "get") else lambda key, default=None: default
    if _is_true(getter("goal_keeper")):
        return "Portero"
    if _is_true(getter("defender")):
        return "Defensa"
    if _is_true(getter("midfielder")):
        return "Mediocampista"
    if _is_true(getter("forward")):
        return "Delantero"
    position_name = getter("position_name")
    if position_name:
        return _position_label(position_name)
    return "Sin posicion"


def build_player_summary(
    players_df: pd.DataFrame | None = None,
    appearances_df: pd.DataFrame | None = None,
    goals_df: pd.DataFrame | None = None,
    bookings_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Build a player summary table with real available metrics."""
    players = players_df.copy() if players_df is not None else _safe_load("players")
    appearances = appearances_df.copy() if appearances_df is not None else _safe_load("player_appearances")
    goals = goals_df.copy() if goals_df is not None else _safe_load("goals")
    bookings = bookings_df.copy() if bookings_df is not None else _safe_load("bookings")
    market_values = _safe_market_values()
    if players.empty:
        return pd.DataFrame(columns=PLAYER_SUMMARY_COLUMNS)

    # Men's World Cup product: keep female flag out of the public output and filter
    # it when the source provides that column.
    if "female" in players.columns:
        players = players[pd.to_numeric(players["female"], errors="coerce").fillna(0).astype(int) == 0]

    base = players.copy()
    base["display_name"] = base.apply(_display_name, axis=1)
    base["position"] = base.apply(map_player_position, axis=1)
    base["tournaments_played"] = pd.to_numeric(base.get("count_tournaments"), errors="coerce")
    base["tournament_list"] = base.get("list_tournaments")

    appearance_summary = _appearance_summary(appearances)
    goals_summary = _goals_summary(goals)
    bookings_summary = _bookings_summary(bookings)
    summary = base.merge(appearance_summary, on="player_id", how="left")
    summary = summary.merge(goals_summary, on="player_id", how="left")
    summary = summary.merge(bookings_summary, on="player_id", how="left")
    summary = _merge_market_values(summary, market_values)
    for column in ["matches_played", "starts", "substitute_appearances", "goals", "yellow_cards", "red_cards"]:
        summary[column] = pd.to_numeric(summary.get(column), errors="coerce").fillna(0).astype(int)
    summary["teams"] = summary["teams"].fillna("No disponible")
    today = pd.Timestamp.now(tz="UTC")
    summary["age"] = summary["birth_date"].map(lambda value: _age_from_birth_date(value, today))
    summary["minutes"] = pd.NA
    summary["data_coverage_status"] = summary.apply(_coverage_status, axis=1)
    for column in PLAYER_SUMMARY_COLUMNS:
        if column not in summary.columns:
            summary[column] = pd.NA
    return summary[PLAYER_SUMMARY_COLUMNS].sort_values(["goals", "matches_played", "display_name"], ascending=[False, False, True])


def filter_player_summary(
    df: pd.DataFrame,
    *,
    search: str | None = None,
    team: str | None = None,
    position: str | None = None,
    tournament: str | None = None,
) -> pd.DataFrame:
    """Apply player summary filters."""
    filtered = df.copy()
    if team:
        filtered = filtered[filtered["teams"].astype(str).str.contains(team, case=False, na=False)]
    if position:
        filtered = filtered[filtered["position"].astype(str).str.contains(position, case=False, na=False)]
    if tournament:
        filtered = filtered[filtered["tournament_list"].astype(str).str.contains(tournament, case=False, na=False)]
    if search:
        text = search.strip().lower()
        if text:
            mask = (
                filtered["display_name"].astype(str).str.lower().str.contains(text, na=False)
                | filtered["teams"].astype(str).str.lower().str.contains(text, na=False)
            )
            filtered = filtered[mask]
    return filtered


def build_player_detail(player_id: str) -> dict:
    """Build a compact player detail payload."""
    summary = build_player_summary()
    row = summary[summary["player_id"].astype(str) == str(player_id)]
    if row.empty:
        return {}
    goals = _safe_load("goals")
    appearances = _safe_load("player_appearances")
    return {
        "player": _records(row.head(1))[0],
        "goals": _records(goals[goals.get("player_id", pd.Series()).astype(str) == str(player_id)].head(100)) if not goals.empty else [],
        "matches": _records(appearances[appearances.get("player_id", pd.Series()).astype(str) == str(player_id)].head(100)) if not appearances.empty else [],
        "coverage_note": "Minutos jugados no estan disponibles como total en los CSV actuales." ,
    }


def _appearance_summary(appearances: pd.DataFrame) -> pd.DataFrame:
    if appearances.empty or "player_id" not in appearances.columns:
        return pd.DataFrame(columns=["player_id", "teams", "matches_played", "starts", "substitute_appearances"])
    df = appearances.copy()
    df["starter"] = pd.to_numeric(df.get("starter"), errors="coerce").fillna(0)
    df["substitute"] = pd.to_numeric(df.get("substitute"), errors="coerce").fillna(0)
    return (
        df.groupby("player_id")
        .agg(
            teams=("team_name", lambda values: ", ".join(sorted(set(values.dropna().astype(str))))),
            matches_played=("match_id", "nunique"),
            starts=("starter", "sum"),
            substitute_appearances=("substitute", "sum"),
        )
        .reset_index()
    )


def _goals_summary(goals: pd.DataFrame) -> pd.DataFrame:
    if goals.empty or "player_id" not in goals.columns:
        return pd.DataFrame(columns=["player_id", "goals"])
    return goals.groupby("player_id").size().reset_index(name="goals")


def _bookings_summary(bookings: pd.DataFrame) -> pd.DataFrame:
    if bookings.empty or "player_id" not in bookings.columns:
        return pd.DataFrame(columns=["player_id", "yellow_cards", "red_cards"])
    df = bookings.copy()
    df["yellow_card"] = pd.to_numeric(df.get("yellow_card"), errors="coerce").fillna(0)
    df["red_card"] = pd.to_numeric(df.get("red_card"), errors="coerce").fillna(0)
    return df.groupby("player_id").agg(yellow_cards=("yellow_card", "sum"), red_cards=("red_card", "sum")).reset_index()


def _merge_market_values(summary: pd.DataFrame, market_values: pd.DataFrame) -> pd.DataFrame:
    if market_values.empty:
        summary["market_value_eur"] = pd.NA
        summary["market_value_source"] = pd.NA
        summary["market_value_as_of_date"] = pd.NA
        return summary
    values = market_values.copy()
    values["player_id"] = values["player_id"].astype(str)
    summary["player_id"] = summary["player_id"].astype(str)
    values = values.rename(columns={"source": "market_value_source", "as_of_date": "market_value_as_of_date"})
    keep = ["player_id", "market_value_eur", "market_value_source", "market_value_as_of_date"]
    merged = summary.merge(values[[column for column in keep if column in values.columns]], on="player_id", how="left")
    return merged


def _safe_market_values() -> pd.DataFrame:
    if not PLAYER_MARKET_VALUE_NORMALIZED_PATH.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(PLAYER_MARKET_VALUE_NORMALIZED_PATH)
    except Exception:
        return pd.DataFrame()


def _display_name(row: pd.Series) -> str:
    given = "" if pd.isna(row.get("given_name")) else str(row.get("given_name")).strip()
    family = "" if pd.isna(row.get("family_name")) else str(row.get("family_name")).strip()
    return " ".join(part for part in [given, family] if part) or "Jugador sin nombre"


def _coverage_status(row: pd.Series) -> str:
    parts = ["bio"]
    if int(row.get("matches_played") or 0) > 0:
        parts.append("apariciones")
    if int(row.get("goals") or 0) > 0:
        parts.append("goles")
    if int(row.get("yellow_cards") or 0) > 0 or int(row.get("red_cards") or 0) > 0:
        parts.append("tarjetas")
    if pd.notna(row.get("market_value_eur")):
        parts.append("valor mercado")
    return " + ".join(parts)


def _age_from_birth_date(value: object, today: pd.Timestamp) -> int | None:
    parsed = pd.to_datetime(value, errors="coerce", utc=True)
    if pd.isna(parsed):
        return None
    age = today.year - parsed.year - int((today.month, today.day) < (parsed.month, parsed.day))
    return int(age) if age >= 0 else None


def _position_label(value: object) -> str:
    mapping = {
        "goal keeper": "Portero",
        "defender": "Defensa",
        "midfielder": "Mediocampista",
        "forward": "Delantero",
    }
    return mapping.get(str(value).strip().lower(), str(value))


def _is_true(value: object) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "si", "sí"}


def _safe_load(name: str) -> pd.DataFrame:
    try:
        return load_worldcup_csv(name)
    except FileNotFoundError:
        return pd.DataFrame()


def _records(df: pd.DataFrame) -> list[dict]:
    return df.where(pd.notna(df), None).to_dict("records")
