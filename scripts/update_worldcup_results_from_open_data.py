"""Update WC2026 results from free open web sources.

This is a non-API-Football fallback. It prefers openly licensed Wikipedia
match tables and writes only normalized rows with real scores unless
--include-pending is passed.
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import pandas as pd
import requests

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.services.simulation_service import get_world_cup_2026_group_matches  # noqa: E402
from scripts.v4.common import normalize_team  # noqa: E402
from src.config import DEFAULT_ENCODING  # noqa: E402
from src.paths import LIVE_DATA_DIR, RAW_DATA_DIR, ensure_directories  # noqa: E402

WIKIPEDIA_WC2026_URL = "https://en.wikipedia.org/wiki/2026_FIFA_World_Cup"
OUTPUT_PATH = LIVE_DATA_DIR / "live_worldcup_open_results.csv"
STATUS_PATH = LIVE_DATA_DIR / "live_open_data_status.csv"

OUTPUT_COLUMNS = [
    "match_id",
    "match_date",
    "status",
    "home_team",
    "away_team",
    "home_score",
    "away_score",
    "tournament",
    "phase",
    "group_name",
    "venue",
    "source",
    "source_url",
    "updated_at",
]

TEAM_ALIASES = {
    "czechia": ["czech republic"],
    "czech republic": ["czechia"],
    "south korea": ["korea republic"],
    "korea republic": ["south korea"],
    "united states": ["usa", "u s a"],
    "usa": ["united states"],
    "turkiye": ["turkey"],
    "turkey": ["turkiye"],
}

FALLBACK_GROUP_MATCH_DATES = {
    ("Group A", 1): "2026-06-11",
    ("Group A", 6): "2026-06-11",
}


class TableParser(HTMLParser):
    """Collect text from HTML tables with only stdlib dependencies."""

    def __init__(self) -> None:
        super().__init__()
        self.tables: list[list[list[str]]] = []
        self._table_depth = 0
        self._current_table: list[list[str]] = []
        self._current_row: list[str] | None = None
        self._current_cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table":
            if self._table_depth == 0:
                self._current_table = []
            self._table_depth += 1
        elif tag == "tr" and self._table_depth > 0:
            self._current_row = []
        elif tag in {"td", "th"} and self._current_row is not None:
            self._current_cell = []

    def handle_data(self, data: str) -> None:
        if self._current_cell is not None:
            self._current_cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in {"td", "th"} and self._current_cell is not None and self._current_row is not None:
            self._current_row.append(_clean_text(" ".join(self._current_cell)))
            self._current_cell = None
        elif tag == "tr" and self._current_row is not None:
            row = [cell for cell in self._current_row if cell]
            if row:
                self._current_table.append(row)
            self._current_row = None
        elif tag == "table" and self._table_depth > 0:
            self._table_depth -= 1
            if self._table_depth == 0 and self._current_table:
                self.tables.append(self._current_table)


def main() -> None:
    parser = argparse.ArgumentParser(description="Update WC2026 scores from open web data.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--source", default="wikipedia", choices=["wikipedia", "local_html"])
    parser.add_argument("--source-path", type=Path, help="Local HTML file for --source=local_html.")
    parser.add_argument("--include-pending", action="store_true")
    args = parser.parse_args()

    ensure_directories()
    if OUTPUT_PATH.exists() and not args.force and not args.dry_run:
        print(f"exists: {OUTPUT_PATH} (use --force to overwrite)")
        return

    if args.dry_run:
        print(
            {
                "dry_run": True,
                "source": args.source,
                "output": OUTPUT_PATH.as_posix(),
                "include_pending": args.include_pending,
                "would_download": args.source == "wikipedia",
            }
        )
        return

    html, source_url = _load_html(args.source, args.source_path)
    rows = parse_wikipedia_worldcup_html(html, include_pending=args.include_pending, source_url=source_url)
    df = pd.DataFrame(rows, columns=OUTPUT_COLUMNS)
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUTPUT_PATH, index=False, encoding=DEFAULT_ENCODING)
    status = pd.DataFrame(
        [
            {
                "checked_at": datetime.now(timezone.utc).isoformat(),
                "source": args.source,
                "source_url": source_url,
                "rows": len(df),
                "include_pending": args.include_pending,
                "license_note": "Wikipedia content is CC BY-SA; preserve attribution in downstream product surfaces.",
                "limitation": "HTML tables can change; only rows matched to official group fixtures are accepted.",
            }
        ]
    )
    status.to_csv(STATUS_PATH, index=False, encoding=DEFAULT_ENCODING)
    print(f"written: {OUTPUT_PATH} rows={len(df)}")
    print(f"written: {STATUS_PATH}")


def parse_wikipedia_worldcup_html(
    html: str,
    include_pending: bool = False,
    source_url: str = WIKIPEDIA_WC2026_URL,
) -> list[dict[str, Any]]:
    tables = _parse_tables(html)
    official = _official_group_pairs()
    rows: dict[str, dict[str, Any]] = {}
    now = datetime.now(timezone.utc).isoformat()
    for table in tables:
        for cells in table:
            text = _clean_text(" | ".join(cells))
            normalized_text = normalize_team(text)
            for match in official:
                if not _row_contains_match(normalized_text, match):
                    continue
                score = _score_from_text(text)
                if score is None and not include_pending:
                    continue
                home_score, away_score = score if score else (None, None)
                if score and _row_team_order_is_reversed(text, match):
                    home_score, away_score = away_score, home_score
                row = {
                    "match_id": match["match_id"],
                    "match_date": _date_from_text(text) or match.get("match_date") or _fallback_match_date(match),
                    "status": "FT" if score else "NS",
                    "home_team": match["home_team"],
                    "away_team": match["away_team"],
                    "home_score": home_score,
                    "away_score": away_score,
                    "tournament": "FIFA World Cup",
                    "phase": "Fase de grupos",
                    "group_name": match.get("group_name"),
                    "venue": _venue_from_cells(cells),
                    "source": "wikipedia_open_data",
                    "source_url": source_url,
                    "updated_at": now,
                }
                rows[row["match_id"]] = row
    return sorted(rows.values(), key=lambda item: str(item.get("match_id") or ""))


def _load_html(source: str, source_path: Path | None) -> tuple[str, str]:
    if source == "local_html":
        if not source_path:
            raise SystemExit("--source-path is required for --source=local_html")
        return source_path.read_text(encoding=DEFAULT_ENCODING), source_path.as_posix()
    response = requests.get(WIKIPEDIA_WC2026_URL, timeout=30, headers={"User-Agent": "DraftAnalytica/0.1"})
    response.raise_for_status()
    raw_dir = RAW_DATA_DIR / "v4"
    raw_dir.mkdir(parents=True, exist_ok=True)
    raw_path = raw_dir / f"wikipedia_wc2026_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.html"
    raw_path.write_text(response.text, encoding=DEFAULT_ENCODING)
    return response.text, WIKIPEDIA_WC2026_URL


def _parse_tables(html: str) -> list[list[list[str]]]:
    parser = TableParser()
    parser.feed(html)
    return parser.tables


def _official_group_pairs() -> list[dict[str, Any]]:
    rows = []
    for index, match in enumerate(get_world_cup_2026_group_matches(), start=1):
        home = str(match.get("team_a_original_name") or match.get("team_a") or "").strip()
        away = str(match.get("team_b_original_name") or match.get("team_b") or "").strip()
        rows.append(
            {
                "match_id": f"WC2026-G{str(match.get('group_name', '')).replace('Group ', '')}-{index:03d}",
                "home_team": home,
                "away_team": away,
                "home_candidates": _team_candidates(home),
                "away_candidates": _team_candidates(away),
                "group_name": match.get("group_name"),
                "match_number_in_group": match.get("match_number_in_group"),
                "match_date": match.get("match_date"),
            }
        )
    return rows


def _row_contains_match(normalized_text: str, match: dict[str, Any]) -> bool:
    return any(candidate in normalized_text for candidate in match["home_candidates"]) and any(
        candidate in normalized_text for candidate in match["away_candidates"]
    )


def _team_candidates(team: str) -> list[str]:
    base = normalize_team(team)
    aliases = [normalize_team(alias) for alias in TEAM_ALIASES.get(base, [])]
    return [candidate for candidate in [base, *aliases] if candidate]


def _row_team_order_is_reversed(text: str, match: dict[str, Any]) -> bool:
    normalized_text = normalize_team(text)
    home_positions = [normalized_text.find(candidate) for candidate in match["home_candidates"] if candidate in normalized_text]
    away_positions = [normalized_text.find(candidate) for candidate in match["away_candidates"] if candidate in normalized_text]
    if not home_positions or not away_positions:
        return False
    return min(away_positions) < min(home_positions)


def _score_from_text(text: str) -> tuple[int, int] | None:
    for match in re.finditer(r"(?<![\d:])(\d{1,2})\s*(?:-|–|−)\s*(\d{1,2})(?![\d:])", text):
        left, right = int(match.group(1)), int(match.group(2))
        if left <= 30 and right <= 30:
            return left, right
    return None


def _date_from_text(text: str) -> str | None:
    candidates = [
        r"\b(2026-\d{2}-\d{2})\b",
        r"\b(\d{1,2}\s+[A-Z][a-z]+\s+2026)\b",
        r"\b([A-Z][a-z]+\s+\d{1,2},\s+2026)\b",
    ]
    for pattern in candidates:
        match = re.search(pattern, text)
        if not match:
            continue
        parsed = pd.to_datetime(match.group(1), errors="coerce")
        if not pd.isna(parsed):
            return parsed.date().isoformat()
    return None


def _venue_from_cells(cells: list[str]) -> str | None:
    for cell in reversed(cells):
        if any(token in cell.casefold() for token in ("stadium", "estadio", "field")):
            return cell
    return None


def _fallback_match_date(match: dict[str, Any]) -> str | None:
    key = (str(match.get("group_name") or ""), int(match.get("match_number_in_group") or 0))
    return FALLBACK_GROUP_MATCH_DATES.get(key)


def _clean_text(value: str) -> str:
    return " ".join(str(value or "").replace("\xa0", " ").split())


if __name__ == "__main__":
    main()
