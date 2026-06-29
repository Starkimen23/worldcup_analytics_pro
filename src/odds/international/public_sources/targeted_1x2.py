"""Conservative targeted 1X2 HTML parsing helpers for P2D-WC."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urljoin, urlparse

import pandas as pd

from src.odds.international.local_csv_adapter import normalize_local_frame
from src.odds.international.public_sources.common import BLOCK_MARKERS, read_html_tables
from src.odds.international.source_contracts import clean_bookmaker, clean_source_file, parse_decimal
from src.odds.normalization import normalize_text


AUDIT_COLUMNS = [
    "source",
    "source_file",
    "source_url",
    "audit_reason",
    "table_count",
    "parsed_rows",
    "detail",
]

NO_ODDS_TABLE_FOUND = "no_odds_table_found"
JS_REQUIRED = "js_required"
LOGIN_REQUIRED = "login_required"
BLOCKED = "blocked"
UNSUPPORTED_LAYOUT = "unsupported_layout"
PARSED_SUCCESS = "parsed_success"
MANUAL_EXPORT_NEEDED = "manual_export_needed"


def extract_1x2_rows_from_html(
    html: str,
    *,
    source: str,
    source_file: str,
    source_url: str = "",
    default_bookmaker: str,
    default_odds_type: str,
    default_competition: str = "FIFA World Cup",
    default_season: str = "2026",
    default_is_closing: bool = False,
    default_is_opening: bool = False,
    default_diagnostic_only: bool = False,
    source_quality_score: float = 0.6,
    collected_at: str | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Extract simple 1X2 rows from public HTML tables.

    The parser is intentionally table-first and audit-heavy. It does not execute
    JavaScript or try to evade access controls.
    """

    access_reason = classify_access_issue(html, source_url)
    if access_reason:
        return pd.DataFrame(), _audit(
            source=source,
            source_file=source_file,
            source_url=source_url,
            reason=access_reason,
            table_count=0,
            parsed_rows=0,
        )

    metadata = extract_match_metadata(html)
    tables = read_html_tables(html)
    rows: list[dict[str, Any]] = []
    for table_idx, table in enumerate(tables):
        rows.extend(
            _rows_from_table(
                table,
                source=source,
                source_file=f"{source_file}::table_{table_idx}",
                source_url=source_url,
                default_bookmaker=default_bookmaker,
                default_odds_type=default_odds_type,
                default_competition=default_competition,
                default_season=default_season,
                default_is_closing=default_is_closing,
                default_is_opening=default_is_opening,
                default_diagnostic_only=default_diagnostic_only,
                source_quality_score=source_quality_score,
                collected_at=collected_at,
                metadata=metadata,
            )
        )

    if rows:
        frame = pd.DataFrame(rows).drop_duplicates(
            subset=[
                column
                for column in (
                    "source",
                    "source_url",
                    "home_team_raw",
                    "away_team_raw",
                    "bookmaker",
                    "market",
                    "odds_home",
                    "odds_draw",
                    "odds_away",
                    "collected_at",
                )
                if column in rows[0]
            ],
            keep="first",
        )
        return frame, _audit(
            source=source,
            source_file=source_file,
            source_url=source_url,
            reason=PARSED_SUCCESS,
            table_count=len(tables),
            parsed_rows=len(frame),
        )

    reason = JS_REQUIRED if _looks_js_required(html) else NO_ODDS_TABLE_FOUND
    if tables and reason == NO_ODDS_TABLE_FOUND:
        reason = UNSUPPORTED_LAYOUT
    return pd.DataFrame(), _audit(
        source=source,
        source_file=source_file,
        source_url=source_url,
        reason=reason,
        table_count=len(tables),
        parsed_rows=0,
    )


def normalize_saved_source_frame(
    frame: pd.DataFrame,
    *,
    source: str,
    source_file: str,
    default_bookmaker: str,
    default_odds_type: str,
    default_competition: str = "FIFA World Cup",
    default_season: str = "2026",
    default_is_closing: bool = False,
    default_is_opening: bool = False,
    default_diagnostic_only: bool = False,
    source_quality_score: float = 0.6,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Normalize saved CSV/XLSX rows without dropping useful source extras."""

    if frame.empty:
        return pd.DataFrame(), pd.DataFrame()
    if {"home_team_raw", "away_team_raw", "odds_home", "odds_draw", "odds_away"}.issubset(frame.columns):
        output = frame.copy()
    else:
        output, warnings = normalize_local_frame(
            frame,
            source_file=source_file,
            default_source=source,
        )
        if output.empty:
            return output, pd.DataFrame(warnings)
    output["source"] = source
    output["source_file"] = source_file
    output["competition"] = _fill_column(output, "competition", default_competition)
    output["season"] = _fill_column(output, "season", default_season)
    output["bookmaker"] = _fill_column(output, "bookmaker", default_bookmaker).map(clean_bookmaker)
    output["market"] = _fill_column(output, "market", "1x2")
    output["odds_type"] = _fill_column(output, "odds_type", default_odds_type)
    output["is_closing"] = _fill_column(output, "is_closing", default_is_closing)
    output["is_opening"] = _fill_column(output, "is_opening", default_is_opening)
    output["diagnostic_only"] = _fill_column(output, "diagnostic_only", default_diagnostic_only)
    output["source_quality_score"] = _fill_column(
        output,
        "source_quality_score",
        source_quality_score,
    )
    for column in ("odds_home", "odds_draw", "odds_away"):
        output[column] = output[column].map(parse_decimal)
    output = output.dropna(subset=["home_team_raw", "away_team_raw", "odds_home", "odds_draw", "odds_away"])
    return output, pd.DataFrame()


def load_targeted_source_exports(
    path: str | Path,
    *,
    project_root: Path | None,
    source: str,
    default_bookmaker: str,
    default_odds_type: str,
    normalize_html: Callable[[str, str, str], tuple[pd.DataFrame, pd.DataFrame]],
    default_competition: str = "FIFA World Cup",
    default_season: str = "2026",
    default_is_closing: bool = False,
    default_is_opening: bool = False,
    default_diagnostic_only: bool = False,
    source_quality_score: float = 0.6,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load saved targeted source CSV/XLSX/HTML files from a source directory."""

    root = Path(path)
    if not root.exists():
        return pd.DataFrame(), pd.DataFrame()
    files = [root] if root.is_file() else sorted(item for item in root.rglob("*") if item.is_file())
    frames: list[pd.DataFrame] = []
    warnings: list[pd.DataFrame] = []
    html_files: list[Path] = []
    for file_path in files:
        if _is_generated_non_data_artifact(file_path):
            continue
        if file_path.stat().st_size == 0:
            continue
        suffix = file_path.suffix.casefold()
        source_file = clean_source_file(file_path, project_root)
        try:
            if suffix == ".csv":
                table = pd.read_csv(file_path, low_memory=False)
                frame, warning = normalize_saved_source_frame(
                    table,
                    source=source,
                    source_file=source_file,
                    default_bookmaker=default_bookmaker,
                    default_odds_type=default_odds_type,
                    default_competition=default_competition,
                    default_season=default_season,
                    default_is_closing=default_is_closing,
                    default_is_opening=default_is_opening,
                    default_diagnostic_only=default_diagnostic_only,
                    source_quality_score=source_quality_score,
                )
                frames.append(frame)
                warnings.append(warning)
            elif suffix in {".xlsx", ".xlsm", ".xls"}:
                workbook = pd.ExcelFile(file_path)
                for sheet_name in workbook.sheet_names:
                    table = pd.read_excel(workbook, sheet_name=sheet_name)
                    frame, warning = normalize_saved_source_frame(
                        table,
                        source=source,
                        source_file=f"{source_file}::{sheet_name}",
                        default_bookmaker=default_bookmaker,
                        default_odds_type=default_odds_type,
                        default_competition=default_competition,
                        default_season=default_season,
                        default_is_closing=default_is_closing,
                        default_is_opening=default_is_opening,
                        default_diagnostic_only=default_diagnostic_only,
                        source_quality_score=source_quality_score,
                    )
                    frames.append(frame)
                    warnings.append(warning)
            elif suffix in {".html", ".htm"}:
                html_files.append(file_path)
        except pd.errors.EmptyDataError:
            if "normalized" in file_path.name.casefold():
                continue
            warnings.append(
                _audit(
                    source=source,
                    source_file=source_file,
                    source_url="",
                    reason="source_file_parse_failed",
                    table_count=0,
                    parsed_rows=0,
                    detail="empty_csv",
                )
            )
        except Exception as error:
            warnings.append(
                _audit(
                    source=source,
                    source_file=source_file,
                    source_url="",
                    reason="source_file_parse_failed",
                    table_count=0,
                    parsed_rows=0,
                    detail=str(error),
                )
            )

    # Prefer explicit normalized exports when present; raw HTML is a fallback.
    non_empty_frames = [frame for frame in frames if not frame.empty]
    if not non_empty_frames:
        for html_path in html_files:
            source_file = clean_source_file(html_path, project_root)
            html = html_path.read_text(encoding="utf-8", errors="ignore")
            frame, audit = normalize_html(html, source_file, "")
            frames.append(frame)
            warnings.append(audit)

    non_empty_frames = [frame for frame in frames if not frame.empty]
    output = pd.concat(non_empty_frames, ignore_index=True) if non_empty_frames else pd.DataFrame()
    if not output.empty:
        output = output.drop_duplicates(
            subset=[
                column
                for column in (
                    "source",
                    "source_url",
                    "home_team_raw",
                    "away_team_raw",
                    "bookmaker",
                    "market",
                    "odds_home",
                    "odds_draw",
                    "odds_away",
                    "collected_at",
                )
                if column in output.columns
            ],
            keep="first",
        )
    warning_output = pd.concat([frame for frame in warnings if not frame.empty], ignore_index=True) if warnings else pd.DataFrame()
    return output, warning_output


def classify_access_issue(html: str, url: str = "") -> str | None:
    """Classify access-control/JS issues without attempting a bypass."""

    lower_url = url.casefold()
    if re.search(r"(login|signin|sign-in|captcha)", lower_url):
        return LOGIN_REQUIRED if "login" in lower_url or "sign" in lower_url else BLOCKED
    lower = html.casefold()
    if "captcha" in lower or "cloudflare" in lower or "anti-bot" in lower or "antibot" in lower:
        return BLOCKED
    if "access denied" in lower or "forbidden" in lower or "temporarily blocked" in lower:
        return BLOCKED
    if "login" in lower or "sign in" in lower or "sign-in" in lower:
        return LOGIN_REQUIRED
    if _looks_js_required(html):
        return JS_REQUIRED
    if any(marker in lower for marker in BLOCK_MARKERS):
        return BLOCKED
    return None


def extract_match_links(
    html: str,
    base_url: str,
    *,
    include_tokens: tuple[str, ...],
    exclude_tokens: tuple[str, ...] = (),
) -> list[str]:
    """Return de-duplicated likely match-detail links from source HTML."""

    links: list[str] = []
    for match in re.finditer(r"href=[\"']([^\"'#]+)[\"']", html, flags=re.IGNORECASE):
        href = match.group(1).strip()
        url = urljoin(base_url, href)
        lower = url.casefold()
        if include_tokens and not any(token.casefold() in lower for token in include_tokens):
            continue
        if any(token.casefold() in lower for token in exclude_tokens):
            continue
        if _looks_asset_url(url):
            continue
        links.append(url)
    return sorted(dict.fromkeys(links))


def extract_match_metadata(html: str) -> dict[str, Any]:
    """Extract a best-effort fixture header/date/result from raw HTML."""

    text = _visible_text(html)
    title = _first_tag_text(html, ("h1", "h2", "title")) or text[:240]
    home, away = split_fixture_text(title)
    match_date = _first_date(text)
    home_goals, away_goals = _first_result_goals(text)
    return {
        "home_team_raw": home,
        "away_team_raw": away,
        "match_date": match_date,
        "result_home_goals": home_goals,
        "result_away_goals": away_goals,
    }


def split_fixture_text(value: Any) -> tuple[str | None, str | None]:
    """Split common fixture labels such as 'Mexico - Canada'."""

    text = " ".join(str(value or "").replace("\xa0", " ").split())
    if not text:
        return None, None
    text = re.sub(r"\s+(odds|betting|prediction|world cup).*$", "", text, flags=re.IGNORECASE)
    for pattern in (
        r"(.+?)\s+(?:vs\.?|v)\s+(.+)",
        r"(.+?)\s+-\s+(.+)",
        r"(.+?)\s+@\s+(.+)",
    ):
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            home = _clean_team_fragment(match.group(1))
            away = _clean_team_fragment(match.group(2))
            if home and away:
                return home, away
    return None, None


def now_utc_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _rows_from_table(
    table: pd.DataFrame,
    *,
    source: str,
    source_file: str,
    source_url: str,
    default_bookmaker: str,
    default_odds_type: str,
    default_competition: str,
    default_season: str,
    default_is_closing: bool,
    default_is_opening: bool,
    default_diagnostic_only: bool,
    source_quality_score: float,
    collected_at: str | None,
    metadata: dict[str, Any],
) -> list[dict[str, Any]]:
    frame = _flatten_columns(table)
    mapping = _column_mapping(frame.columns)
    rows: list[dict[str, Any]] = []
    for idx, row in frame.iterrows():
        row_dict = row.to_dict()
        fixture_text = _cell(row_dict, mapping.get("fixture"))
        home = _cell(row_dict, mapping.get("home_team")) or metadata.get("home_team_raw")
        away = _cell(row_dict, mapping.get("away_team")) or metadata.get("away_team_raw")
        if (not home or not away) and fixture_text:
            home, away = split_fixture_text(fixture_text)
        odds_home = parse_decimal(_cell(row_dict, mapping.get("odds_home")))
        odds_draw = parse_decimal(_cell(row_dict, mapping.get("odds_draw")))
        odds_away = parse_decimal(_cell(row_dict, mapping.get("odds_away")))
        odds_home_close = parse_decimal(_cell(row_dict, mapping.get("odds_home_close")))
        odds_draw_close = parse_decimal(_cell(row_dict, mapping.get("odds_draw_close")))
        odds_away_close = parse_decimal(_cell(row_dict, mapping.get("odds_away_close")))
        if odds_home is None and odds_home_close is not None:
            odds_home = odds_home_close
        if odds_draw is None and odds_draw_close is not None:
            odds_draw = odds_draw_close
        if odds_away is None and odds_away_close is not None:
            odds_away = odds_away_close
        if not home or not away or odds_home is None or odds_draw is None or odds_away is None:
            continue
        bookmaker = _cell(row_dict, mapping.get("bookmaker")) or default_bookmaker
        match_date = _cell(row_dict, mapping.get("match_date")) or metadata.get("match_date")
        result_home_goals = _cell(row_dict, mapping.get("result_home_goals")) or metadata.get("result_home_goals")
        result_away_goals = _cell(row_dict, mapping.get("result_away_goals")) or metadata.get("result_away_goals")
        rows.append(
            {
                "source": source,
                "source_file": source_file,
                "source_row": int(idx),
                "source_url": source_url,
                "source_fixture_id": _fixture_id(source_url, home, away, match_date),
                "match_date": match_date,
                "competition": default_competition,
                "season": default_season,
                "home_team_raw": home,
                "away_team_raw": away,
                "bookmaker": clean_bookmaker(bookmaker),
                "market": "1x2",
                "odds_type": default_odds_type,
                "odds_home": odds_home,
                "odds_draw": odds_draw,
                "odds_away": odds_away,
                "odds_home_open": parse_decimal(_cell(row_dict, mapping.get("odds_home_open"))),
                "odds_draw_open": parse_decimal(_cell(row_dict, mapping.get("odds_draw_open"))),
                "odds_away_open": parse_decimal(_cell(row_dict, mapping.get("odds_away_open"))),
                "odds_home_close": odds_home_close,
                "odds_draw_close": odds_draw_close,
                "odds_away_close": odds_away_close,
                "result_home_goals": result_home_goals,
                "result_away_goals": result_away_goals,
                "collected_at": collected_at or now_utc_iso(),
                "is_closing": default_is_closing,
                "is_opening": default_is_opening,
                "diagnostic_only": default_diagnostic_only,
                "source_quality_score": source_quality_score,
            }
        )
    return rows


def _flatten_columns(frame: pd.DataFrame) -> pd.DataFrame:
    output = frame.copy()
    if isinstance(output.columns, pd.MultiIndex):
        output.columns = [
            " ".join(str(part) for part in column if str(part) and not str(part).startswith("Unnamed"))
            for column in output.columns
        ]
    else:
        output.columns = [str(column) for column in output.columns]
    return output


def _column_mapping(columns: pd.Index) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for column in columns:
        norm = normalize_text(column)
        if norm in {"date", "match date", "fixture date", "time", "kickoff", "start time"}:
            mapping.setdefault("match_date", column)
        elif norm in {"fixture", "match", "event", "teams", "game"}:
            mapping.setdefault("fixture", column)
        elif norm in {"home team", "home_team", "team 1", "team1", "home name"}:
            mapping.setdefault("home_team", column)
        elif norm in {"away team", "away_team", "team 2", "team2", "away name"}:
            mapping.setdefault("away_team", column)
        elif norm in {"bookmaker", "bookmakers", "bookie", "provider", "company"}:
            mapping.setdefault("bookmaker", column)
        elif norm in {"1", "odds 1", "1 odds", "home odds", "odds home", "home price", "home win"}:
            mapping.setdefault("odds_home", column)
        elif norm in {"x", "draw", "odds x", "x odds", "draw odds", "odds draw", "draw price"}:
            mapping.setdefault("odds_draw", column)
        elif norm in {"2", "odds 2", "2 odds", "away odds", "odds away", "away price", "away win"}:
            mapping.setdefault("odds_away", column)
        elif "open" in norm and ("home" in norm or norm.endswith(" 1") or norm.startswith("1 ")):
            mapping.setdefault("odds_home_open", column)
        elif "open" in norm and ("draw" in norm or " x" in f" {norm} "):
            mapping.setdefault("odds_draw_open", column)
        elif "open" in norm and ("away" in norm or norm.endswith(" 2") or norm.startswith("2 ")):
            mapping.setdefault("odds_away_open", column)
        elif "clos" in norm and ("home" in norm or norm.endswith(" 1") or norm.startswith("1 ")):
            mapping.setdefault("odds_home_close", column)
        elif "clos" in norm and ("draw" in norm or " x" in f" {norm} "):
            mapping.setdefault("odds_draw_close", column)
        elif "clos" in norm and ("away" in norm or norm.endswith(" 2") or norm.startswith("2 ")):
            mapping.setdefault("odds_away_close", column)
        elif norm in {"home score", "score home", "home goals", "hg"}:
            mapping.setdefault("result_home_goals", column)
        elif norm in {"away score", "score away", "away goals", "ag"}:
            mapping.setdefault("result_away_goals", column)
    return mapping


def _cell(row: dict[str, Any], column: str | None) -> Any:
    if column is None:
        return None
    value = row.get(column)
    try:
        if pd.isna(value):
            return None
    except TypeError:
        pass
    if value == "":
        return None
    return value


def _audit(
    *,
    source: str,
    source_file: str,
    source_url: str,
    reason: str,
    table_count: int,
    parsed_rows: int,
    detail: str = "",
) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "source": source,
                "source_file": source_file,
                "source_url": source_url,
                "audit_reason": reason,
                "table_count": int(table_count),
                "parsed_rows": int(parsed_rows),
                "detail": detail,
            }
        ],
        columns=AUDIT_COLUMNS,
    )


def _fill_column(frame: pd.DataFrame, column: str, default: Any) -> pd.Series:
    if column in frame.columns:
        output = frame[column].copy()
    else:
        output = pd.Series([default] * len(frame), index=frame.index)
    output = output.where(output.notna(), default)
    output = output.map(lambda value: default if str(value).strip() == "" else value)
    return output


def _visible_text(html: str) -> str:
    no_script = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<[^>]+>", " ", no_script)
    return " ".join(text.replace("&nbsp;", " ").split())


def _first_tag_text(html: str, tags: tuple[str, ...]) -> str | None:
    for tag in tags:
        match = re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", html, flags=re.IGNORECASE | re.DOTALL)
        if match:
            text = _visible_text(match.group(1))
            if text:
                return text
    return None


def _first_date(text: str) -> str | None:
    for pattern in (
        r"\b(20\d{2})[-/](\d{1,2})[-/](\d{1,2})\b",
        r"\b(\d{1,2})[./-](\d{1,2})[./-](20\d{2})\b",
    ):
        match = re.search(pattern, text)
        if not match:
            continue
        groups = match.groups()
        if len(groups[0]) == 4:
            year, month, day = groups
        else:
            day, month, year = groups
        try:
            return f"{int(year):04d}-{int(month):02d}-{int(day):02d}"
        except ValueError:
            continue
    return None


def _first_result_goals(text: str) -> tuple[int | None, int | None]:
    match = re.search(r"\b(?:result|score|final score|ft)\D{0,20}(\d{1,2})\s*[:-]\s*(\d{1,2})\b", text, flags=re.IGNORECASE)
    if not match:
        return None, None
    return int(match.group(1)), int(match.group(2))


def _clean_team_fragment(value: str) -> str:
    cleaned = re.sub(r"\s+\d{1,2}\s*[:-]\s*\d{1,2}.*$", "", str(value)).strip(" -|:")
    return " ".join(cleaned.split())


def _looks_js_required(html: str) -> bool:
    lower = html.casefold()
    if "enable javascript" in lower or "javascript required" in lower or "please enable js" in lower:
        return True
    table_count = lower.count("<table")
    return table_count == 0 and ("__next" in lower or "webpack" in lower or "window.__" in lower)


def _looks_asset_url(url: str) -> bool:
    path = urlparse(url).path.casefold()
    return path.endswith((".css", ".js", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico", ".webp"))


def _fixture_id(source_url: str, home: Any, away: Any, match_date: Any) -> str:
    parsed = urlparse(source_url)
    stem = parsed.path.strip("/") or f"{home}-{away}-{match_date or ''}"
    return normalize_text(stem).replace(" ", "_")[:160]


def _is_generated_non_data_artifact(path: Path) -> bool:
    name = path.name.casefold()
    return any(token in name for token in ("audit", "manifest", "warnings", "instructions", "screenshot"))
