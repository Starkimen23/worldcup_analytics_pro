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
from html import unescape
from html.parser import HTMLParser
from itertools import combinations
from pathlib import Path
from typing import Any

import pandas as pd
import requests

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.v4.common import normalize_team  # noqa: E402
from src.config import DEFAULT_ENCODING  # noqa: E402
from src.paths import FIFA_EXTERNAL_DIR, LIVE_DATA_DIR, RAW_DATA_DIR, ensure_directories  # noqa: E402

WIKIPEDIA_WC2026_URL = "https://en.wikipedia.org/wiki/2026_FIFA_World_Cup"
WIKIPEDIA_WC2026_GROUP_URLS = [
    f"https://en.wikipedia.org/wiki/2026_FIFA_World_Cup_Group_{group}"
    for group in "ABCDEFGHIJKL"
]
OFFICIAL_GROUPS_PATH = FIFA_EXTERNAL_DIR / "world_cup_2026_groups_official.csv"
OUTPUT_PATH = LIVE_DATA_DIR / "live_worldcup_open_results.csv"
STATUS_PATH = LIVE_DATA_DIR / "live_open_data_status.csv"
REFRESH_INTERVAL_HOURS = 24
MAX_GROUP_STAGE_MATCHES = 72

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
    "home_scorers",
    "away_scorers",
    "source",
    "source_url",
    "updated_at",
]

TEAM_ALIASES = {
    "czechia": ["czech republic"],
    "czech republic": ["czechia"],
    "cote d ivoire": ["ivory coast"],
    "ivory coast": ["cote d'ivoire", "côte d'ivoire"],
    "dr congo": ["congo dr", "democratic republic of the congo"],
    "congo dr": ["dr congo", "democratic republic of the congo"],
    "south korea": ["korea republic"],
    "korea republic": ["south korea"],
    "united states": ["usa", "u s a"],
    "usa": ["united states"],
    "turkiye": ["turkey"],
    "turkey": ["turkiye"],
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


class TextParser(HTMLParser):
    """Extract visible text from small HTML fragments."""

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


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

    result = update_open_results(source=args.source, source_path=args.source_path, include_pending=args.include_pending)
    print(f"written: {result['output_path']} rows={result['rows']}")
    print(f"written: {result['status_path']}")


def update_open_results(
    source: str = "wikipedia",
    source_path: Path | None = None,
    include_pending: bool = False,
) -> dict[str, Any]:
    ensure_directories()
    pages = _load_html_pages(source, source_path)
    rows_by_match: dict[str, dict[str, Any]] = {}
    for html, source_url in pages:
        for row in parse_wikipedia_worldcup_html(html, include_pending=include_pending, source_url=source_url):
            match_id = str(row.get("match_id") or "")
            if match_id not in rows_by_match or _row_completeness(row) > _row_completeness(rows_by_match[match_id]):
                rows_by_match[match_id] = row
    rows = sorted(rows_by_match.values(), key=lambda item: str(item.get("match_id") or ""))
    df = pd.DataFrame(rows, columns=OUTPUT_COLUMNS)
    validate_open_results(df, existing_path=OUTPUT_PATH)
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUTPUT_PATH, index=False, encoding=DEFAULT_ENCODING)
    source_urls = [source_url for _, source_url in pages]
    status = pd.DataFrame(
        [
            {
                "checked_at": datetime.now(timezone.utc).isoformat(),
                "source": source,
                "source_url": ";".join(source_urls),
                "rows": len(df),
                "include_pending": include_pending,
                "refresh_interval_hours": REFRESH_INTERVAL_HOURS,
                "license_note": "Wikipedia content is CC BY-SA; preserve attribution in downstream product surfaces.",
                "limitation": "HTML tables can change; only rows matched to official group fixtures are accepted.",
            }
        ]
    )
    status.to_csv(STATUS_PATH, index=False, encoding=DEFAULT_ENCODING)
    return {
        "output_path": OUTPUT_PATH.as_posix(),
        "status_path": STATUS_PATH.as_posix(),
        "rows": len(df),
        "source_url": ";".join(source_urls),
        "refresh_interval_hours": REFRESH_INTERVAL_HOURS,
    }


def parse_wikipedia_worldcup_html(
    html: str,
    include_pending: bool = False,
    source_url: str = WIKIPEDIA_WC2026_URL,
) -> list[dict[str, Any]]:
    tables = _parse_tables(html)
    official = _official_group_pairs()
    rows: dict[str, dict[str, Any]] = {}
    now = datetime.now(timezone.utc).isoformat()
    for row in _parse_footballbox_rows(html, official, source_url, now):
        rows[row["match_id"]] = row
    for table in tables:
        for cells in table:
            if len(cells) > 4:
                continue
            text = _clean_text(" | ".join(cells))
            normalized_text = normalize_team(text)
            for match in official:
                if not _row_contains_match(normalized_text, match):
                    continue
                score = _score_from_cells(cells)
                if score is None and not include_pending:
                    continue
                home_score, away_score = score if score else (None, None)
                if score and _row_team_order_is_reversed(text, match):
                    home_score, away_score = away_score, home_score
                row = {
                    "match_id": match["match_id"],
                    "match_date": _date_from_text(text) or match.get("match_date"),
                    "status": "FT" if score else "NS",
                    "home_team": match["home_team"],
                    "away_team": match["away_team"],
                    "home_score": home_score,
                    "away_score": away_score,
                    "tournament": "FIFA World Cup",
                    "phase": "Fase de grupos",
                    "group_name": match.get("group_name"),
                    "venue": _venue_from_cells(cells),
                    "home_scorers": None,
                    "away_scorers": None,
                    "source": "wikipedia_open_data",
                    "source_url": source_url,
                    "updated_at": now,
                }
                if row["match_id"] not in rows:
                    rows[row["match_id"]] = row
    return sorted(rows.values(), key=lambda item: str(item.get("match_id") or ""))


def validate_open_results(df: pd.DataFrame, existing_path: Path = OUTPUT_PATH) -> None:
    missing = [column for column in OUTPUT_COLUMNS if column not in df.columns]
    if missing:
        raise ValueError(f"Wikipedia open-data output missing columns: {missing}")
    if df["match_id"].duplicated().any():
        duplicates = sorted(df.loc[df["match_id"].duplicated(), "match_id"].astype(str).unique())
        raise ValueError(f"Wikipedia open-data output has duplicate match_id values: {duplicates}")
    if len(df) > MAX_GROUP_STAGE_MATCHES:
        raise ValueError(f"Wikipedia open-data output has {len(df)} rows; expected at most {MAX_GROUP_STAGE_MATCHES}.")

    official_ids = {str(match["match_id"]) for match in _official_group_pairs()}
    unknown_ids = sorted(set(df["match_id"].dropna().astype(str)) - official_ids)
    if unknown_ids:
        raise ValueError(f"Wikipedia open-data output has unknown match_id values: {unknown_ids[:10]}")

    completed = df[df["status"].astype(str).eq("FT")].copy()
    for column in ("home_score", "away_score"):
        scores = pd.to_numeric(completed[column], errors="coerce")
        if scores.isna().any():
            raise ValueError(f"Wikipedia open-data completed rows have invalid {column} values.")
        if (scores < 0).any():
            raise ValueError(f"Wikipedia open-data completed rows have negative {column} values.")
    if pd.to_datetime(df["match_date"], errors="coerce").isna().any():
        raise ValueError("Wikipedia open-data output has invalid match_date values.")

    existing_completed = _existing_completed_count(existing_path)
    current_completed = len(completed)
    if existing_completed > 0 and current_completed < existing_completed:
        raise ValueError(
            "Wikipedia parse regression: "
            f"current completed rows={current_completed} below existing rows={existing_completed}. "
            "Keeping the previous production artifact."
        )


def _existing_completed_count(path: Path) -> int:
    if not path.exists() or path.stat().st_size == 0:
        return 0
    try:
        existing = pd.read_csv(path, encoding=DEFAULT_ENCODING, low_memory=False)
    except Exception:
        return 0
    if existing.empty or "status" not in existing.columns:
        return 0
    return int(existing["status"].astype(str).eq("FT").sum())


def _load_html_pages(source: str, source_path: Path | None) -> list[tuple[str, str]]:
    if source == "local_html":
        if not source_path:
            raise SystemExit("--source-path is required for --source=local_html")
        source_url = WIKIPEDIA_WC2026_URL if "wikipedia_wc2026" in source_path.name else source_path.as_posix()
        return [(source_path.read_text(encoding=DEFAULT_ENCODING), source_url)]
    pages = [WIKIPEDIA_WC2026_URL, *WIKIPEDIA_WC2026_GROUP_URLS]
    raw_dir = RAW_DATA_DIR / "v4"
    raw_dir.mkdir(parents=True, exist_ok=True)
    loaded = []
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for url in pages:
        response = requests.get(url, timeout=30, headers={"User-Agent": "DraftAnalytica/0.1"})
        response.raise_for_status()
        slug = url.rstrip("/").rsplit("/", 1)[-1].lower()
        raw_path = raw_dir / f"wikipedia_{slug}_{timestamp}.html"
        raw_path.write_text(response.text, encoding=DEFAULT_ENCODING)
        loaded.append((response.text, url))
    return loaded


def _row_completeness(row: dict[str, Any]) -> int:
    keys = ("venue", "home_scorers", "away_scorers", "home_score", "away_score")
    return sum(1 for key in keys if row.get(key) not in (None, ""))


def _parse_tables(html: str) -> list[list[list[str]]]:
    parser = TableParser()
    parser.feed(html)
    return parser.tables


def _parse_footballbox_rows(
    html: str,
    official: list[dict[str, Any]],
    source_url: str,
    now: str,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    starts = [html.rfind("<div", 0, match.start()) for match in re.finditer(r'class="[^"]*\bfootballbox\b', html)]
    starts = [start for start in starts if start >= 0]
    for index, start in enumerate(starts):
        end = starts[index + 1] if index + 1 < len(starts) else html.find("</body>", start)
        block = html[start : end if end > start else len(html)]
        text = _text_from_html(block)
        home_label = _text_from_html(_class_fragment(block, "th", "fhome"))
        away_label = _text_from_html(_class_fragment(block, "th", "faway"))
        match_text = f"{home_label} {away_label}".strip() or text
        normalized_text = normalize_team(match_text)
        match = next((candidate for candidate in official if _row_contains_match(normalized_text, candidate)), None)
        if not match:
            continue
        score = _score_from_text(_text_from_html(_class_fragment(block, "th", "fscore")))
        if score is None:
            continue
        home_score, away_score = score
        home_scorers = _scorers_from_fragment(_class_fragment(block, "td", "fhgoal"))
        away_scorers = _scorers_from_fragment(_class_fragment(block, "td", "fagoal"))
        if _row_team_order_is_reversed(match_text, match):
            home_score, away_score = away_score, home_score
            home_scorers, away_scorers = away_scorers, home_scorers
        rows.append(
            {
                "match_id": match["match_id"],
                "match_date": _date_from_block(block) or _date_from_text(text) or match.get("match_date"),
                "status": "FT",
                "home_team": match["home_team"],
                "away_team": match["away_team"],
                "home_score": home_score,
                "away_score": away_score,
                "tournament": "FIFA World Cup",
                "phase": "Fase de grupos",
                "group_name": match.get("group_name"),
                "venue": _venue_from_block(block),
                "home_scorers": home_scorers,
                "away_scorers": away_scorers,
                "source": "wikipedia_open_data",
                "source_url": source_url,
                "updated_at": now,
            }
        )
    return rows


def _official_group_pairs() -> list[dict[str, Any]]:
    rows = []
    if not OFFICIAL_GROUPS_PATH.exists():
        raise FileNotFoundError(f"Official WC2026 groups file not found: {OFFICIAL_GROUPS_PATH}")
    groups = pd.read_csv(OFFICIAL_GROUPS_PATH, encoding=DEFAULT_ENCODING)
    required = {"group_name", "team_name", "seed"}
    missing = required - set(groups.columns)
    if missing:
        raise ValueError(f"Official groups file missing columns: {sorted(missing)}")
    groups["_group_order"] = groups["group_name"].map(_group_order)
    groups["_seed"] = pd.to_numeric(groups["seed"], errors="coerce").fillna(99).astype(int)
    global_index = 1
    for group_name, group_df in groups.sort_values(["_group_order", "_seed", "team_name"]).groupby("group_name", sort=False):
        teams = [str(value).strip() for value in group_df["team_name"].tolist() if str(value).strip()]
        for match_number, (home, away) in enumerate(combinations(teams, 2), start=1):
            rows.append(
                {
                    "match_id": f"WC2026-G{str(group_name).replace('Group ', '')}-{global_index:03d}",
                    "home_team": home,
                    "away_team": away,
                    "home_candidates": _team_candidates(home),
                    "away_candidates": _team_candidates(away),
                    "group_name": group_name,
                    "match_number_in_group": match_number,
                    "match_date": None,
                }
            )
            global_index += 1
    return rows


def _group_order(group_name: object) -> int:
    text = str(group_name or "")
    match = re.search(r"Group\s+([A-L])", text)
    return ord(match.group(1)) - ord("A") if match else 99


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
    for match in re.finditer(r"(?<![\d:])(\d{1,2})\s*(?:-|\u2013|\u2212)\s*(\d{1,2})(?![\d:])", text):
        left, right = int(match.group(1)), int(match.group(2))
        if left <= 30 and right <= 30:
            return left, right
    return None


def _score_from_cells(cells: list[str]) -> tuple[int, int] | None:
    for cell in cells:
        score = _score_from_text(cell)
        if score is not None:
            return score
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


def _venue_from_block(block: str) -> str | None:
    location = re.search(r'<div[^>]*itemprop="location"[^>]*>(.*?)</div>', block, flags=re.S)
    if not location:
        return None
    return _clean_text(_text_from_html(location.group(1)))


def _date_from_block(block: str) -> str | None:
    match = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", block)
    return match.group(1) if match else None


def _class_fragment(block: str, tag: str, class_name: str) -> str:
    match = re.search(
        rf'<{tag}\b[^>]*class="[^"]*\b{re.escape(class_name)}\b[^"]*"[^>]*>(.*?)</{tag}>',
        block,
        flags=re.S,
    )
    return match.group(1) if match else ""


def _scorers_from_fragment(fragment: str) -> str | None:
    scorers = []
    items = re.findall(r"<li\b[^>]*>(.*?)</li>", fragment, flags=re.S) or [fragment]
    for item in items:
        scorer = _clean_text(_text_from_html(item))
        if scorer:
            scorers.append(scorer)
    return "; ".join(scorers) if scorers else None


def _text_from_html(fragment: str) -> str:
    parser = TextParser()
    parser.feed(unescape(fragment))
    return _clean_text(" ".join(parser.parts))


def _clean_text(value: str) -> str:
    text = " ".join(str(value or "").replace("\xa0", " ").split())
    text = re.sub(r"\s+([,.;:])", r"\1", text)
    text = re.sub(r"\(\s+", "(", text)
    return re.sub(r"\s+\)", ")", text)


if __name__ == "__main__":
    main()
