"""Shared helpers for responsible public odds acquisition."""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import requests
import pandas as pd


PUBLIC_ODDS_USER_AGENT = (
    "DraftAnalyticaPublicOddsResearch/0.1 "
    "(offline research; contact: local-user; no betting automation)"
)
DOWNLOAD_EXTENSIONS = (".csv", ".xlsx", ".xls", ".json")
BLOCK_MARKERS = (
    "captcha",
    "cloudflare",
    "access denied",
    "login",
    "sign in",
    "forbidden",
    "enable javascript",
)


@dataclass(frozen=True)
class PublicSource:
    """Config row for a candidate public odds source."""

    name: str
    base_url: str
    allowed_modes: tuple[str, ...]
    requires_login: bool
    requires_api_key: bool
    robots_required: bool
    notes: str
    enabled: bool = True


def load_public_sources_config(path: str | Path) -> list[PublicSource]:
    """Load the small YAML subset used by data/config/public_worldcup_odds_sources.yml."""

    config_path = Path(path)
    if not config_path.exists():
        return []
    rows: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    list_key: str | None = None
    for raw_line in config_path.read_text(encoding="utf-8").splitlines():
        if not raw_line.strip() or raw_line.strip().startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        line = raw_line.strip()
        if line == "sources:":
            continue
        if line.startswith("- ") and indent == 2:
            if current is not None:
                rows.append(current)
            current = {}
            list_key = None
            item = line[2:].strip()
            if item:
                key, value = _split_key_value(item)
                current[key] = _parse_scalar(value)
            continue
        if current is None:
            continue
        if line.startswith("- ") and list_key:
            current.setdefault(list_key, []).append(_parse_scalar(line[2:].strip()))
            continue
        key, value = _split_key_value(line)
        if value == "":
            current[key] = []
            list_key = key
        else:
            current[key] = _parse_scalar(value)
            list_key = None
    if current is not None:
        rows.append(current)
    return [
        PublicSource(
            name=str(row.get("name") or ""),
            base_url=str(row.get("base_url") or ""),
            allowed_modes=tuple(str(item) for item in row.get("allowed_modes") or ()),
            requires_login=_bool(row.get("requires_login")),
            requires_api_key=_bool(row.get("requires_api_key")),
            robots_required=_bool(row.get("robots_required")),
            notes=str(row.get("notes") or ""),
            enabled=_bool(row.get("enabled", True)),
        )
        for row in rows
        if row.get("name")
    ]


def check_robots_allowed(
    url: str,
    *,
    user_agent: str = PUBLIC_ODDS_USER_AGENT,
    timeout_seconds: float = 10.0,
) -> tuple[bool | None, str]:
    """Return robots permission and a reason. None means robots unavailable."""

    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        return True, "non_http_url"
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    parser = RobotFileParser()
    parser.set_url(robots_url)
    try:
        response = requests.get(
            robots_url,
            headers={"User-Agent": user_agent},
            timeout=timeout_seconds,
        )
        if response.status_code >= 400:
            return None, f"robots_unavailable_status_{response.status_code}"
        parser.parse(response.text.splitlines())
        return parser.can_fetch(user_agent, url), "robots_checked"
    except requests.RequestException as error:
        return None, f"robots_check_failed: {error}"


def fetch_public_url(
    url: str,
    *,
    output_dir: str | Path,
    method: str = "get",
    user_agent: str = PUBLIC_ODDS_USER_AGENT,
    timeout_seconds: float = 20.0,
    delay_seconds: float = 0.0,
    dry_run: bool = False,
    cache: bool = True,
) -> dict[str, Any]:
    """Fetch one public URL with cache/rate-limit metadata."""

    output_root = Path(output_dir)
    output_root.mkdir(parents=True, exist_ok=True)
    filename = safe_filename_from_url(url)
    target = output_root / filename
    if cache and target.exists() and not dry_run:
        return {
            "fetched_at_utc": _now(),
            "url": url,
            "method": "cache",
            "status_code": None,
            "content_type": _content_type_from_suffix(target.suffix),
            "output_file": str(target),
            "parser_used": "cache",
            "warnings": [],
        }
    if dry_run:
        return {
            "fetched_at_utc": _now(),
            "url": url,
            "method": method,
            "status_code": None,
            "content_type": None,
            "output_file": str(target),
            "parser_used": "dry_run",
            "warnings": ["dry_run_no_network_fetch"],
        }
    if delay_seconds > 0:
        time.sleep(float(delay_seconds))
    try:
        response = requests.request(
            method.upper(),
            url,
            headers={"User-Agent": user_agent, "Accept": "*/*"},
            timeout=timeout_seconds,
        )
    except requests.RequestException as error:
        return {
            "fetched_at_utc": _now(),
            "url": url,
            "method": method,
            "status_code": None,
            "content_type": None,
            "output_file": None,
            "parser_used": "requests",
            "warnings": [f"request_failed: {error}"],
        }
    content_type = response.headers.get("content-type", "")
    suffix = suffix_from_content_type_or_url(content_type, url)
    target = output_root / safe_filename_from_url(url, suffix=suffix)
    warnings = []
    text_sample = response.text[:2000] if "text" in content_type or "html" in content_type else ""
    if response.status_code >= 400:
        warnings.append(f"http_status_{response.status_code}")
    if _looks_blocked(text_sample):
        warnings.append("possible_login_captcha_or_antibot_block")
    target.write_bytes(response.content)
    return {
        "fetched_at_utc": _now(),
        "url": url,
        "method": method,
        "status_code": int(response.status_code),
        "content_type": content_type,
        "output_file": str(target),
        "parser_used": "requests",
        "warnings": warnings,
    }


def detect_download_links(html: str, base_url: str) -> list[str]:
    """Detect CSV/XLSX/JSON links in raw HTML."""

    links = []
    for match in re.finditer(r"href=[\"']([^\"']+)[\"']", html, flags=re.IGNORECASE):
        href = match.group(1).strip()
        lower = href.casefold().split("?", 1)[0]
        if lower.endswith(DOWNLOAD_EXTENSIONS):
            links.append(urljoin(base_url, href))
    return sorted(dict.fromkeys(links))


def read_html_tables(html: str) -> list[pd.DataFrame]:
    """Read HTML tables with pandas, falling back to a tiny stdlib parser."""

    try:
        return pd.read_html(html)
    except Exception:
        parser = _SimpleTableParser()
        parser.feed(html)
        return parser.frames()


def classify_discovery_result(result: dict[str, Any]) -> str:
    """Classify one source discovery result for reporting."""

    if result.get("requires_login") or result.get("requires_api_key"):
        return "paid_or_login_required"
    if result.get("robots_allowed") is False:
        return "blocked_or_disallowed"
    warnings = " ".join(str(item) for item in result.get("warnings") or ())
    if "possible_login_captcha_or_antibot_block" in warnings:
        return "blocked_or_disallowed"
    allowed_modes = tuple(result.get("allowed_modes") or ())
    if result.get("download_links") and "direct_download" in allowed_modes:
        return "usable_now"
    if int(result.get("html_table_count") or 0) > 0 and "html_table" in allowed_modes:
        return "usable_now"
    if "manual_export" in allowed_modes:
        return "manual_export_needed"
    return "unknown_needs_review"


def append_manifest_jsonl(path: str | Path, rows: list[dict[str, Any]]) -> None:
    """Append manifest rows as JSONL."""

    manifest_path = Path(path)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    with manifest_path.open("a", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def write_json(path: str | Path, payload: Any) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def safe_filename_from_url(url: str, *, suffix: str | None = None) -> str:
    parsed = urlparse(url)
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", f"{parsed.netloc}_{parsed.path}".strip("_"))
    if not stem:
        stem = "download"
    if suffix is None:
        suffix = Path(parsed.path).suffix or ".html"
    if not suffix.startswith("."):
        suffix = f".{suffix}"
    if not stem.casefold().endswith(suffix.casefold()):
        stem = f"{stem}{suffix}"
    return stem[:180]


def suffix_from_content_type_or_url(content_type: str, url: str) -> str:
    lower = content_type.casefold()
    url_suffix = Path(urlparse(url).path).suffix
    if url_suffix:
        return url_suffix
    if "spreadsheet" in lower or "excel" in lower:
        return ".xlsx"
    if "csv" in lower:
        return ".csv"
    if "json" in lower:
        return ".json"
    return ".html"


def _split_key_value(line: str) -> tuple[str, str]:
    if ":" not in line:
        return line.strip(), ""
    key, value = line.split(":", 1)
    return key.strip(), value.strip()


def _parse_scalar(value: Any) -> Any:
    text = str(value).strip()
    if len(text) >= 2 and text[0] in {"'", '"'} and text[-1] == text[0]:
        return text[1:-1]
    if text.casefold() == "true":
        return True
    if text.casefold() == "false":
        return False
    return text


def _bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().casefold() in {"1", "true", "yes", "y"}


def _looks_blocked(text: str) -> bool:
    lower = text.casefold()
    return any(marker in lower for marker in BLOCK_MARKERS)


def _content_type_from_suffix(suffix: str) -> str:
    suffix = suffix.casefold()
    if suffix == ".csv":
        return "text/csv"
    if suffix in {".xlsx", ".xls"}:
        return "application/vnd.ms-excel"
    if suffix == ".json":
        return "application/json"
    return "text/html"


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class _SimpleTableParser(HTMLParser):
    """Minimal table parser for simple public/mock HTML tables."""

    def __init__(self) -> None:
        super().__init__()
        self.tables: list[list[list[str]]] = []
        self._current_table: list[list[str]] | None = None
        self._current_row: list[str] | None = None
        self._current_cell: list[str] | None = None
        self._in_cell = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table":
            self._current_table = []
        elif tag == "tr" and self._current_table is not None:
            self._current_row = []
        elif tag in {"td", "th"} and self._current_row is not None:
            self._current_cell = []
            self._in_cell = True

    def handle_data(self, data: str) -> None:
        if self._in_cell and self._current_cell is not None:
            self._current_cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in {"td", "th"} and self._current_row is not None and self._current_cell is not None:
            self._current_row.append(" ".join("".join(self._current_cell).split()))
            self._current_cell = None
            self._in_cell = False
        elif tag == "tr" and self._current_table is not None and self._current_row is not None:
            if self._current_row:
                self._current_table.append(self._current_row)
            self._current_row = None
        elif tag == "table" and self._current_table is not None:
            if self._current_table:
                self.tables.append(self._current_table)
            self._current_table = None

    def frames(self) -> list[pd.DataFrame]:
        frames = []
        for table in self.tables:
            if not table:
                continue
            header = table[0]
            rows = table[1:]
            if rows and all(len(row) == len(header) for row in rows):
                frames.append(pd.DataFrame(rows, columns=header))
            else:
                frames.append(pd.DataFrame(table))
        return frames
