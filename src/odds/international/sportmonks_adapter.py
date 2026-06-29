"""Local Sportmonks JSON adapter for international odds exports."""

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


def load_sportmonks_exports(
    path: str | Path,
    *,
    project_root: Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load local Sportmonks JSON exports without requiring API keys."""

    frames: list[pd.DataFrame] = []
    warnings: list[dict[str, Any]] = []
    for json_path in json_export_files(path):
        source_file = clean_source_file(json_path, project_root)
        try:
            payload = load_json_payload(json_path)
        except Exception as error:
            warnings.append(
                {
                    "source": "sportmonks",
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
                default_source="sportmonks",
            )
            frames.append(frame)
            warnings.extend(frame_warnings)
    output = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    warnings.extend(validate_normalized_source_frame(output, source="sportmonks"))
    return output, pd.DataFrame(warnings)


def _rows_from_record(record: dict[str, Any], *, source_file: str) -> list[dict[str, Any]]:
    base = {
        "source": "sportmonks",
        "source_file": source_file,
        "source_fixture_id": first_value(record, ("fixture_id", "id")),
        "kickoff_utc": first_value(record, ("starting_at", "start_time", "kickoff_utc")),
        "competition": first_value(record, ("league_name", "competition", "league")),
        "competition_id": record.get("competition_id") or record.get("league_id"),
        "season": first_value(record, ("season_id", "season")),
        "home_team_raw": first_value(record, ("home_team", "home_name", "localteam")),
        "away_team_raw": first_value(record, ("away_team", "away_name", "visitorteam")),
        "latest_bookmaker_update": first_value(
            record,
            ("latest_bookmaker_update", "last_update", "updated_at"),
        ),
        "collected_at": first_value(record, ("collected_at", "latest_bookmaker_update", "updated_at")),
    }
    if all(key in record for key in ("odds_home", "odds_draw", "odds_away")):
        return [{**base, **record}]
    nested = record.get("odds") or record.get("markets") or record.get("bookmakers") or []
    rows: list[dict[str, Any]] = []
    if isinstance(nested, dict):
        nested = [nested]
    grouped: dict[tuple[str, str], dict[str, Any]] = {}
    for item in nested:
        if not isinstance(item, dict):
            continue
        bookmaker = str(first_value(item, ("bookmaker", "bookmaker_name", "bookmaker_id"), "unknown"))
        market = str(first_value(item, ("market", "market_name", "name"), "1x2"))
        key = (bookmaker, market)
        row = grouped.setdefault(
            key,
            {
                **base,
                "bookmaker": bookmaker,
                "market": market,
                "is_opening": item.get("is_opening"),
                "is_closing": item.get("is_closing"),
            },
        )
        label = str(first_value(item, ("label", "outcome", "name"), "")).casefold()
        price = parse_decimal(first_value(item, ("value", "odds", "price")))
        if label in {"home", "1", str(base["home_team_raw"]).casefold()}:
            row["odds_home"] = price
        elif label in {"draw", "x", "tie"}:
            row["odds_draw"] = price
        elif label in {"away", "2", str(base["away_team_raw"]).casefold()}:
            row["odds_away"] = price
    rows.extend(grouped.values())
    return rows
