"""Local The Odds API JSON adapter."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from src.odds.international.source_contracts import (
    canonical_market,
    clean_bookmaker,
    clean_source_file,
    iter_payload_records,
    json_export_files,
    load_json_payload,
    parse_decimal,
    validate_normalized_source_frame,
)


def load_theoddsapi_exports(
    path: str | Path,
    *,
    project_root: Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load local The Odds API JSON exports without requiring credentials."""

    rows: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    for json_path in json_export_files(path):
        source_file = clean_source_file(json_path, project_root)
        try:
            payload = load_json_payload(json_path)
        except Exception as error:
            warnings.append(
                {
                    "source": "theoddsapi",
                    "source_file": source_file,
                    "warning": "json_read_failed",
                    "detail": str(error),
                }
            )
            continue
        for record in iter_payload_records(payload):
            rows.extend(_rows_from_event(record, source_file=source_file))
    output = pd.DataFrame(rows)
    warnings.extend(validate_normalized_source_frame(output, source="theoddsapi"))
    return output, pd.DataFrame(warnings)


def _rows_from_event(record: dict[str, Any], *, source_file: str) -> list[dict[str, Any]]:
    base = {
        "source": "theoddsapi",
        "source_file": source_file,
        "source_fixture_id": record.get("id"),
        "sport_key": record.get("sport_key"),
        "competition": record.get("sport_title") or record.get("sport_key"),
        "kickoff_utc": record.get("commence_time"),
        "home_team_raw": record.get("home_team"),
        "away_team_raw": record.get("away_team"),
    }
    if all(key in record for key in ("odds_home", "odds_draw", "odds_away")):
        return [
            {
                **base,
                "bookmaker": clean_bookmaker(record.get("bookmaker")),
                "market": canonical_market(record.get("market") or "1x2"),
                "odds_home": parse_decimal(record.get("odds_home")),
                "odds_draw": parse_decimal(record.get("odds_draw")),
                "odds_away": parse_decimal(record.get("odds_away")),
                "collected_at": record.get("last_update") or record.get("collected_at"),
            }
        ]
    rows: list[dict[str, Any]] = []
    for bookmaker in record.get("bookmakers") or []:
        if not isinstance(bookmaker, dict):
            continue
        bookmaker_name = bookmaker.get("key") or bookmaker.get("title")
        for market in bookmaker.get("markets") or []:
            if not isinstance(market, dict):
                continue
            market_name = canonical_market(market.get("key") or market.get("market"))
            outcome_prices = _outcome_prices(
                market.get("outcomes") or [],
                home_team=base["home_team_raw"],
                away_team=base["away_team_raw"],
            )
            rows.append(
                {
                    **base,
                    "bookmaker": clean_bookmaker(bookmaker_name),
                    "market": market_name,
                    "odds_home": outcome_prices.get("home"),
                    "odds_draw": outcome_prices.get("draw"),
                    "odds_away": outcome_prices.get("away"),
                    "collected_at": bookmaker.get("last_update")
                    or market.get("last_update")
                    or record.get("last_update"),
                }
            )
    return rows


def _outcome_prices(
    outcomes: list[Any],
    *,
    home_team: Any,
    away_team: Any,
) -> dict[str, float | None]:
    prices: dict[str, float | None] = {"home": None, "draw": None, "away": None}
    home = str(home_team or "").casefold()
    away = str(away_team or "").casefold()
    for outcome in outcomes:
        if not isinstance(outcome, dict):
            continue
        name = str(outcome.get("name") or outcome.get("label") or "").casefold()
        price = parse_decimal(outcome.get("price") or outcome.get("odds"))
        if name == home:
            prices["home"] = price
        elif name == away:
            prices["away"] = price
        elif name in {"draw", "tie", "x"}:
            prices["draw"] = price
    return prices
