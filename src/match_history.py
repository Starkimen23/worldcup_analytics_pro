"""User-facing match history summaries built from historical World Cup CSVs."""

from __future__ import annotations

import pandas as pd

from src.worldcup_data_loader import load_worldcup_csv

MATCH_HISTORY_COLUMNS = [
    "tournament",
    "year",
    "date",
    "phase",
    "group",
    "match",
    "home_team",
    "away_team",
    "scoreline",
    "home_goals",
    "away_goals",
    "result",
    "winner",
    "knockout_match",
    "stadium",
    "city",
    "country",
    "match_id",
]


def build_match_history_summary(matches_df: pd.DataFrame | None = None) -> pd.DataFrame:
    """Create an analytical, user-facing match history table."""
    matches = matches_df.copy() if matches_df is not None else load_worldcup_csv("matches")
    if matches.empty:
        return pd.DataFrame(columns=MATCH_HISTORY_COLUMNS)
    rows = []
    for row in matches.itertuples(index=False):
        home = _get(row, "home_team_name")
        away = _get(row, "away_team_name")
        scoreline = _scoreline(row)
        winner = _winner(row)
        rows.append(
            {
                "tournament": _get(row, "tournament_name"),
                "year": _year(row),
                "date": _get(row, "match_date"),
                "phase": _phase_label(_get(row, "stage_name")),
                "group": _get(row, "group_name"),
                "match": f"{home} vs {away}",
                "home_team": home,
                "away_team": away,
                "scoreline": scoreline,
                "home_goals": _get(row, "home_team_score"),
                "away_goals": _get(row, "away_team_score"),
                "result": _result_label(_get(row, "result")),
                "winner": winner,
                "knockout_match": _bool_label(_get(row, "knockout_stage")),
                "stadium": _get(row, "stadium_name"),
                "city": _get(row, "city_name"),
                "country": _get(row, "country_name"),
                "match_id": _get(row, "match_id"),
            }
        )
    return pd.DataFrame(rows, columns=MATCH_HISTORY_COLUMNS)


def filter_match_history(
    df: pd.DataFrame,
    *,
    search: str | None = None,
    tournament: str | None = None,
    team: str | None = None,
    phase: str | None = None,
    result: str | None = None,
    venue: str | None = None,
    year: int | None = None,
) -> pd.DataFrame:
    """Apply user-facing match filters."""
    filtered = df.copy()
    if tournament:
        filtered = filtered[filtered["tournament"].astype(str).str.contains(tournament, case=False, na=False)]
    if team:
        mask = (
            filtered["home_team"].astype(str).str.contains(team, case=False, na=False)
            | filtered["away_team"].astype(str).str.contains(team, case=False, na=False)
        )
        filtered = filtered[mask]
    if phase:
        filtered = filtered[filtered["phase"].astype(str).str.contains(phase, case=False, na=False)]
    if result:
        filtered = filtered[filtered["result"].astype(str).str.contains(result, case=False, na=False)]
    if venue and team:
        venue_text = venue.strip().lower()
        if venue_text in {"home", "local"}:
            filtered = filtered[filtered["home_team"].astype(str).str.contains(team, case=False, na=False)]
        elif venue_text in {"away", "visitante"}:
            filtered = filtered[filtered["away_team"].astype(str).str.contains(team, case=False, na=False)]
    if year is not None:
        filtered = filtered[pd.to_numeric(filtered["year"], errors="coerce") == year]
    if search:
        text = search.strip().lower()
        if text:
            searchable = ["tournament", "phase", "group", "match", "home_team", "away_team", "result", "winner", "stadium", "city", "country"]
            mask = pd.Series(False, index=filtered.index)
            for column in [column for column in searchable if column in filtered.columns]:
                mask = mask | filtered[column].astype(str).str.lower().str.contains(text, na=False)
            filtered = filtered[mask]
    return filtered


def _scoreline(row: object) -> str:
    score = _get(row, "score")
    if score and score != "nan":
        return str(score)
    home = _get(row, "home_team_score")
    away = _get(row, "away_team_score")
    if home is None or away is None or str(home) == "nan" or str(away) == "nan":
        return "Sin marcador disponible"
    return f"{int(float(home))}-{int(float(away))}"


def _winner(row: object) -> str:
    result = str(_get(row, "result") or "").lower()
    if "home" in result:
        return str(_get(row, "home_team_name"))
    if "away" in result:
        return str(_get(row, "away_team_name"))
    if "draw" in result:
        return "Empate"
    return "Pendiente"


def _result_label(value: object) -> str:
    text = str(value or "").lower()
    if "home" in text:
        return "Gana local"
    if "away" in text:
        return "Gana visitante"
    if "draw" in text:
        return "Empate"
    return "Pendiente"


def _phase_label(value: object) -> str:
    text = "" if value is None else str(value)
    labels = {
        "group stage": "Fase de grupos",
        "round of 16": "Octavos",
        "quarter-finals": "Cuartos",
        "semi-finals": "Semifinal",
        "final": "Final",
        "third-place match": "Tercer lugar",
    }
    return labels.get(text.lower(), text or "No disponible")


def _bool_label(value: object) -> str:
    return "Si" if str(value).strip().lower() in {"1", "true", "yes"} else "No"


def _year(row: object) -> int | None:
    date = _get(row, "match_date")
    parsed = pd.to_datetime(date, errors="coerce")
    if pd.notna(parsed):
        return int(parsed.year)
    tournament = str(_get(row, "tournament_name") or "")
    year = pd.to_numeric(tournament[:4], errors="coerce")
    return int(year) if pd.notna(year) else None


def _get(row: object, attr: str) -> object:
    value = getattr(row, attr, None)
    if pd.isna(value):
        return None
    return value
