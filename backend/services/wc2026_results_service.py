"""User-facing WC2026 results aggregation.

The public Results view never fabricates scores. It prefers provider/live rows
when available and falls back to official group-pair fixtures marked pending.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
from pandas.errors import EmptyDataError

from backend.services.simulation_service import get_world_cup_2026_group_matches
from src.config import DEFAULT_ENCODING
from src.paths import LIVE_DATA_DIR, PROCESSED_DATA_DIR

LIVE_MATCHES_PATH = LIVE_DATA_DIR / "live_matches.csv"
LIVE_OPEN_RESULTS_PATH = LIVE_DATA_DIR / "live_worldcup_open_results.csv"
LIVE_PROVIDER_STATUS_PATH = LIVE_DATA_DIR / "live_provider_status.csv"
LIVE_OPEN_STATUS_PATH = LIVE_DATA_DIR / "live_open_data_status.csv"
V4_FIXTURES_PATH = PROCESSED_DATA_DIR / "v4" / "fixtures_latest.csv"

FINAL_STATUS_CODES = {"FT", "AET", "PEN"}
LIVE_STATUS_CODES = {"1H", "2H", "HT", "ET", "BT", "P", "LIVE", "INT"}
PENDING_STATUS_CODES = {"NS", "TBD", "PST", "CANC", "POSTPONED", "SCHEDULED", "PENDING", ""}


def get_wc2026_results() -> dict[str, Any]:
    """Return WC2026 matches/results with pending fallback rows."""
    provider_rows = _provider_result_rows()
    provider_keys = {_match_key(row) for row in provider_rows}
    pending_rows = [row for row in _official_pending_rows() if _match_key(row) not in provider_keys]
    rows = sorted(provider_rows + pending_rows, key=_sort_key)
    return {
        "matches": rows,
        "count": len(rows),
        "sources": _sources(provider_rows, pending_rows),
        "disclaimer": _disclaimer(),
    }


def _provider_result_rows() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    rows.extend(_normalize_provider_table(_read_csv(LIVE_MATCHES_PATH), source="live_matches"))
    rows.extend(_normalize_provider_table(_read_csv(LIVE_OPEN_RESULTS_PATH), source="wikipedia_open_data"))
    rows.extend(_normalize_provider_table(_read_csv(V4_FIXTURES_PATH), source="v4_fixtures"))
    deduped: dict[tuple[str, str], dict[str, Any]] = {}
    for row in rows:
        key = _match_key(row)
        if key not in deduped or _status_priority(row) < _status_priority(deduped[key]):
            deduped[key] = row
    return list(deduped.values())


def _official_pending_rows() -> list[dict[str, Any]]:
    rows = []
    for idx, match in enumerate(get_world_cup_2026_group_matches(), start=1):
        home = str(match.get("team_a_original_name") or match.get("team_a") or "")
        away = str(match.get("team_b_original_name") or match.get("team_b") or "")
        rows.append(
            {
                "match_id": f"WC2026-G{str(match.get('group_name', '')).replace('Group ', '')}-{idx:03d}",
                "fixture_id": None,
                "datetime": None,
                "date": None,
                "time": None,
                "home_team": home,
                "away_team": away,
                "home_score": None,
                "away_score": None,
                "score": None,
                "status": "pending",
                "status_label": "Pendiente",
                "phase": "Fase de grupos",
                "group_name": match.get("group_name"),
                "venue": None,
                "stadium": None,
                "source": "official_group_pairs",
                "updated_at": None,
                "advanced_stats": {},
            }
        )
    return rows


def _normalize_provider_table(df: pd.DataFrame, source: str) -> list[dict[str, Any]]:
    if df.empty:
        return []
    records = []
    for idx, raw in enumerate(df.where(pd.notna(df), None).to_dict("records"), start=1):
        home = _first(raw, "home_team", "team_a", "home")
        away = _first(raw, "away_team", "team_b", "away")
        if not home or not away:
            continue
        home_score = _first(raw, "home_score", "team_a_goals", "goals_home", "home_goals")
        away_score = _first(raw, "away_score", "team_b_goals", "goals_away", "away_goals")
        status = str(_first(raw, "status", "status_short", default="pending") or "pending")
        match_dt = _first(raw, "match_date", "datetime", "date")
        records.append(
            {
                "match_id": _first(raw, "match_id", default=f"{source}-{idx}"),
                "fixture_id": _first(raw, "fixture_id", "id"),
                "datetime": match_dt,
                "date": _date_part(match_dt),
                "time": _time_part(match_dt),
                "home_team": str(home),
                "away_team": str(away),
                "home_score": _score_value(home_score),
                "away_score": _score_value(away_score),
                "score": _score_label(home_score, away_score),
                "status": _public_status(status, home_score, away_score),
                "status_label": _status_label(status, home_score, away_score),
                "phase": _first(raw, "phase", "stage", default="Fase de grupos"),
                "group_name": _first(raw, "group_name", "group"),
                "venue": _first(raw, "venue", "stadium"),
                "stadium": _first(raw, "stadium", "venue"),
                "source": source,
                "updated_at": _first(raw, "updated_at", "source_updated_at"),
                "advanced_stats": _advanced_stats(raw),
            }
        )
    return records


def _read_csv(path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path, encoding=DEFAULT_ENCODING, low_memory=False)
    except EmptyDataError:
        return pd.DataFrame()


def _first(raw: dict[str, Any], *keys: str, default: Any = None) -> Any:
    for key in keys:
        value = raw.get(key)
        if value not in (None, ""):
            return value
    return default


def _score_value(value: Any) -> int | None:
    if value in (None, ""):
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _score_label(home_score: Any, away_score: Any) -> str | None:
    home = _score_value(home_score)
    away = _score_value(away_score)
    if home is None or away is None:
        return None
    return f"{home}-{away}"


def _public_status(status: str, home_score: Any, away_score: Any) -> str:
    code = status.strip().upper()
    if code in FINAL_STATUS_CODES or _score_label(home_score, away_score):
        return "final"
    if code in LIVE_STATUS_CODES:
        return "live"
    if code in PENDING_STATUS_CODES:
        return "pending"
    return "pending"


def _status_label(status: str, home_score: Any, away_score: Any) -> str:
    public_status = _public_status(status, home_score, away_score)
    if public_status == "final":
        return "Final"
    if public_status == "live":
        return "En vivo"
    return "Pendiente"


def _date_part(value: Any) -> str | None:
    parsed = pd.to_datetime(value, errors="coerce")
    return str(parsed.date()) if not pd.isna(parsed) else None


def _time_part(value: Any) -> str | None:
    parsed = pd.to_datetime(value, errors="coerce")
    return parsed.strftime("%H:%M") if not pd.isna(parsed) else None


def _advanced_stats(raw: dict[str, Any]) -> dict[str, Any]:
    keys = {
        "xg_home",
        "xg_away",
        "home_xg",
        "away_xg",
        "possession_home",
        "possession_away",
        "shots_home",
        "shots_away",
    }
    return {key: raw.get(key) for key in keys if raw.get(key) not in (None, "")}


def _match_key(row: dict[str, Any]) -> tuple[str, str]:
    return (str(row.get("home_team", "")).casefold(), str(row.get("away_team", "")).casefold())


def _status_priority(row: dict[str, Any]) -> int:
    return {"live": 0, "final": 1, "pending": 2}.get(str(row.get("status")), 3)


def _sort_key(row: dict[str, Any]) -> tuple[int, str, str]:
    date = str(row.get("datetime") or row.get("date") or "9999-12-31")
    return (_status_priority(row), date, str(row.get("match_id") or ""))


def _sources(provider_rows: list[dict[str, Any]], pending_rows: list[dict[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in provider_rows + pending_rows:
        source = str(row.get("source") or "unknown")
        counts[source] = counts.get(source, 0) + 1
    return counts


def _disclaimer() -> str:
    base = "Scores are shown only when supplied by live/provider data. Pending rows do not contain invented dates, venues or results."
    open_status = _read_csv(LIVE_OPEN_STATUS_PATH)
    open_note = ""
    if not open_status.empty:
        latest_open = open_status.tail(1).to_dict("records")[0]
        open_note = f" Open-data fallback rows={latest_open.get('rows')} source={latest_open.get('source_url')}."
    status = _read_csv(LIVE_PROVIDER_STATUS_PATH)
    if status.empty:
        return base + open_note
    latest = status.tail(1).to_dict("records")[0]
    errors = str(latest.get("fixtures_errors") or latest.get("standings_errors") or "").strip()
    if errors and errors not in {"{}", "nan", "None"}:
        return f"{base} Provider status: {errors}.{open_note}"
    results = latest.get("fixtures_results")
    if str(results) in {"0", "0.0"}:
        return f"{base} Provider status: no live fixtures returned for the configured World Cup date.{open_note}"
    return base + open_note
