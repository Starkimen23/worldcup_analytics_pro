"""Local TheStatsAPI JSON adapter for international odds exports."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from src.odds.international.local_csv_adapter import normalize_local_frame
from src.odds.international.source_contracts import (
    clean_source_file,
    first_value,
    iter_payload_records,
    json_export_files,
    load_json_payload,
    parse_decimal,
    validate_normalized_source_frame,
)


def load_thestatsapi_exports(
    path: str | Path,
    *,
    project_root: Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load local TheStatsAPI JSON exports without requiring credentials."""

    frames: list[pd.DataFrame] = []
    warnings: list[dict[str, Any]] = []
    for json_path in json_export_files(path):
        source_file = clean_source_file(json_path, project_root)
        try:
            payload = load_json_payload(json_path)
        except Exception as error:
            warnings.append(
                {
                    "source": "thestatsapi",
                    "source_file": source_file,
                    "warning": "json_read_failed",
                    "detail": str(error),
                }
            )
            continue
        rows: list[dict[str, Any]] = []
        for record in iter_payload_records(payload):
            rows.extend(_rows_from_record(record, source_file=source_file))
        if rows:
            frame, frame_warnings = normalize_local_frame(
                pd.DataFrame(rows),
                source_file=source_file,
                default_source="thestatsapi",
            )
            frames.append(frame)
            warnings.extend(frame_warnings)
    output = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    warnings.extend(validate_normalized_source_frame(output, source="thestatsapi"))
    return output, pd.DataFrame(warnings)


def _rows_from_record(record: dict[str, Any], *, source_file: str) -> list[dict[str, Any]]:
    base = {
        "source": "thestatsapi",
        "source_file": source_file,
        "source_fixture_id": first_value(record, ("match_id", "fixture_id", "id")),
        "competition": first_value(record, ("competition", "league", "league_name")),
        "competition_id": record.get("competition_id"),
        "season": first_value(record, ("season_id", "season")),
        "home_team_raw": first_value(record, ("home_team", "home_name")),
        "away_team_raw": first_value(record, ("away_team", "away_name")),
        "bookmaker": first_value(record, ("bookmaker", "bookmaker_name")),
        "market": first_value(record, ("market", "market_key"), "1x2"),
        "collected_at": first_value(record, ("timestamp", "last_update", "collected_at")),
    }
    if any(key in record for key in ("odds_home", "home_price", "opening_home", "last_home")):
        return [
            {
                **base,
                "odds_home": first_value(record, ("odds_home", "home_price", "last_home")),
                "odds_draw": first_value(record, ("odds_draw", "draw_price", "last_draw")),
                "odds_away": first_value(record, ("odds_away", "away_price", "last_away")),
                "odds_home_open": first_value(record, ("odds_home_open", "opening_home")),
                "odds_draw_open": first_value(record, ("odds_draw_open", "opening_draw")),
                "odds_away_open": first_value(record, ("odds_away_open", "opening_away")),
                "odds_home_close": first_value(record, ("odds_home_close", "closing_home")),
                "odds_draw_close": first_value(record, ("odds_draw_close", "closing_draw")),
                "odds_away_close": first_value(record, ("odds_away_close", "closing_away")),
            }
        ]
    odds_items = record.get("odds") or record.get("markets") or []
    if isinstance(odds_items, dict):
        odds_items = [odds_items]
    grouped: dict[tuple[str, str], dict[str, Any]] = {}
    for item in odds_items:
        if not isinstance(item, dict):
            continue
        bookmaker = str(first_value(item, ("bookmaker", "bookmaker_name"), base["bookmaker"]))
        market = str(first_value(item, ("market", "market_key"), base["market"]))
        row = grouped.setdefault(
            (bookmaker, market),
            {**base, "bookmaker": bookmaker, "market": market},
        )
        outcome = str(first_value(item, ("outcome", "label", "name"), "")).casefold()
        price = parse_decimal(first_value(item, ("last_price", "price", "odds")))
        opening = parse_decimal(first_value(item, ("opening_price", "open_price")))
        if outcome in {"home", "1", str(base["home_team_raw"]).casefold()}:
            row["odds_home"] = price
            row["odds_home_open"] = opening
        elif outcome in {"draw", "x", "tie"}:
            row["odds_draw"] = price
            row["odds_draw_open"] = opening
        elif outcome in {"away", "2", str(base["away_team_raw"]).casefold()}:
            row["odds_away"] = price
            row["odds_away_open"] = opening
    return list(grouped.values())
