"""Controlled public HTML table scraper for P2C-WC."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import pandas as pd

from src.odds.international.local_csv_adapter import normalize_local_frame
from src.odds.international.public_sources.common import (
    BLOCK_MARKERS,
    check_robots_allowed,
    fetch_public_url,
    read_html_tables,
    safe_filename_from_url,
)


def scrape_public_odds_table(
    url: str,
    *,
    source_name: str,
    output_dir: str | Path,
    competition_scope: str = "worldcup",
    delay_seconds: float = 2.0,
    dry_run: bool = False,
    robots_required: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Fetch one public page and normalize candidate odds tables."""

    output_root = Path(output_dir)
    raw_dir = output_root / "raw_html"
    raw_dir.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, Any] = {
        "url": url,
        "source_name": source_name,
        "competition_scope": competition_scope,
        "warnings": [],
        "raw_html_file": None,
        "table_count": 0,
        "normalized_rows": 0,
    }
    if _looks_like_login_or_captcha_url(url):
        manifest["warnings"].append("login_or_captcha_url_not_scraped")
        return pd.DataFrame(), pd.DataFrame([manifest]), manifest
    if robots_required and _is_http_url(url):
        allowed, reason = check_robots_allowed(url)
        manifest["robots_allowed"] = allowed
        manifest["robots_reason"] = reason
        if allowed is False:
            manifest["warnings"].append("robots_disallowed")
            return pd.DataFrame(), pd.DataFrame([manifest]), manifest
        if allowed is None and not dry_run:
            manifest["warnings"].append("robots_unavailable_no_fetch_attempted")
            return pd.DataFrame(), pd.DataFrame([manifest]), manifest

    html = ""
    if _is_http_url(url):
        fetch = fetch_public_url(
            url,
            output_dir=raw_dir,
            delay_seconds=delay_seconds,
            dry_run=dry_run,
        )
        manifest.update(fetch)
        raw_file = fetch.get("output_file")
        if raw_file and Path(raw_file).exists():
            html = Path(raw_file).read_text(encoding="utf-8", errors="ignore")
            manifest["raw_html_file"] = raw_file
    else:
        path = _local_path(url)
        if not path.exists():
            manifest["warnings"].append("local_html_missing")
            return pd.DataFrame(), pd.DataFrame([manifest]), manifest
        html = path.read_text(encoding="utf-8", errors="ignore")
        raw_file = raw_dir / safe_filename_from_url(path.as_uri() if path.is_absolute() else str(path))
        raw_file.write_text(html, encoding="utf-8")
        manifest["raw_html_file"] = str(raw_file)

    if _contains_block_marker(html):
        manifest["warnings"].append("possible_login_captcha_or_antibot_block")
        return pd.DataFrame(), pd.DataFrame([manifest]), manifest

    tables = _read_html_tables(html)
    manifest["table_count"] = len(tables)
    frames: list[pd.DataFrame] = []
    warnings: list[dict[str, Any]] = []
    for idx, table in enumerate(tables):
        normalized, table_warnings = normalize_local_frame(
            table,
            source_file=f"{url}::table_{idx}",
            default_source=source_name,
        )
        if not normalized.empty:
            normalized["source"] = source_name
            normalized["source_table_index"] = idx
            normalized["competition_scope_requested"] = competition_scope
            frames.append(normalized)
        warnings.extend(table_warnings)
    output = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    manifest["normalized_rows"] = int(len(output))
    sample_path = output_root / f"{source_name}_normalized_sample.csv"
    output.head(100).to_csv(sample_path, index=False, encoding="utf-8")
    manifest["normalized_sample_file"] = str(sample_path)
    warning_frame = pd.DataFrame(warnings + [manifest])
    return output, warning_frame, manifest


def _read_html_tables(html: str) -> list[pd.DataFrame]:
    return read_html_tables(html)


def _contains_block_marker(html: str) -> bool:
    lower = html.casefold()
    return any(marker in lower for marker in BLOCK_MARKERS)


def _looks_like_login_or_captcha_url(url: str) -> bool:
    lower = url.casefold()
    return bool(re.search(r"(login|signin|captcha)", lower))


def _is_http_url(url: str) -> bool:
    return urlparse(url).scheme in {"http", "https"}


def _local_path(url: str) -> Path:
    parsed = urlparse(url)
    if parsed.scheme == "file":
        return Path(parsed.path)
    return Path(url)
