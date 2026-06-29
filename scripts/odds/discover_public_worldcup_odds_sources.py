"""Discover public World Cup / international odds source candidates.

This script is intentionally conservative: if a source requires login/API keys,
robots disallows access, or a page looks like captcha/login/anti-bot, it is not
treated as scrapeable.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import pandas as pd
from urllib.parse import urlparse

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.odds.international.public_sources.common import (  # noqa: E402
    PUBLIC_ODDS_USER_AGENT,
    check_robots_allowed,
    classify_discovery_result,
    detect_download_links,
    fetch_public_url,
    load_public_sources_config,
    read_html_tables,
    write_json,
)


DEFAULT_CONFIG = PROJECT_ROOT / "data" / "config" / "public_worldcup_odds_sources.yml"
DEFAULT_OUTPUT_DIR = (
    PROJECT_ROOT / "data" / "processed" / "odds" / "public_source_discovery"
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Discover public World Cup odds sources.")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--timeout-seconds", type=float, default=12.0)
    parser.add_argument("--dry-run", default="false")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    dry_run = str(args.dry_run).strip().casefold() in {"1", "true", "yes", "y"}
    output_dir = _resolve(args.output_dir)
    results = discover_sources(
        _resolve(args.config),
        output_dir=output_dir / "raw",
        timeout_seconds=args.timeout_seconds,
        dry_run=dry_run,
    )
    payload = {
        "sources": results,
        "summary": _summary(results),
    }
    json_path = output_dir / "worldcup_public_sources_report.json"
    md_path = output_dir / "worldcup_public_sources_report.md"
    write_json(json_path, payload)
    md_path.write_text(render_markdown_report(payload), encoding="utf-8")
    print(f"written: {json_path}")
    print(f"written: {md_path}")
    return 0


def discover_sources(
    config_path: str | Path,
    *,
    output_dir: str | Path,
    timeout_seconds: float = 12.0,
    dry_run: bool = False,
) -> list[dict[str, Any]]:
    """Run public-source discovery and return source records."""

    sources = load_public_sources_config(config_path)
    rows: list[dict[str, Any]] = []
    for source in sources:
        row: dict[str, Any] = {
            "name": source.name,
            "base_url": source.base_url,
            "allowed_modes": list(source.allowed_modes),
            "requires_login": source.requires_login,
            "requires_api_key": source.requires_api_key,
            "robots_required": source.robots_required,
            "enabled": source.enabled,
            "notes": source.notes,
            "robots_allowed": None,
            "robots_reason": "",
            "status_code": None,
            "content_type": None,
            "download_links": [],
            "html_table_count": 0,
            "warnings": [],
        }
        if not source.enabled:
            row["warnings"].append("source_disabled")
            row["status"] = "unknown_needs_review"
            rows.append(row)
            continue
        if source.requires_login or source.requires_api_key:
            row["status"] = "paid_or_login_required"
            rows.append(row)
            continue
        if source.robots_required:
            allowed, reason = check_robots_allowed(
                source.base_url,
                user_agent=PUBLIC_ODDS_USER_AGENT,
                timeout_seconds=timeout_seconds,
            )
            row["robots_allowed"] = allowed
            row["robots_reason"] = reason
            if allowed is False:
                row["status"] = "blocked_or_disallowed"
                rows.append(row)
                continue
            if allowed is None and not dry_run:
                row["warnings"].append("robots_unavailable_no_fetch_attempted")
                row["status"] = "unknown_needs_review"
                rows.append(row)
                continue
        if _is_local_source(source.base_url):
            output_file = _local_source_path(source.base_url)
            row["status_code"] = 200 if output_file.exists() else None
            row["content_type"] = "text/html"
            row["output_file"] = str(output_file)
            if output_file.exists():
                html = output_file.read_text(encoding="utf-8", errors="ignore")
                row["download_links"] = detect_download_links(html, source.base_url)
                row["html_table_count"] = _count_html_tables(html)
            else:
                row["warnings"].append("local_source_missing")
        else:
            manifest = fetch_public_url(
                source.base_url,
                output_dir=Path(output_dir) / source.name,
                timeout_seconds=timeout_seconds,
                dry_run=dry_run,
            )
            row["status_code"] = manifest.get("status_code")
            row["content_type"] = manifest.get("content_type")
            row["output_file"] = manifest.get("output_file")
            row["warnings"].extend(manifest.get("warnings") or [])
            output_file = manifest.get("output_file")
            if output_file and Path(output_file).exists():
                html = _read_text_if_html(Path(output_file), str(row.get("content_type") or ""))
                if html:
                    row["download_links"] = detect_download_links(html, source.base_url)
                    row["html_table_count"] = _count_html_tables(html)
        row["status"] = classify_discovery_result(row)
        rows.append(row)
    return rows


def render_markdown_report(payload: dict[str, Any]) -> str:
    """Render the discovery report."""

    lines = [
        "# World Cup Public Odds Source Discovery",
        "",
        "This report classifies public-source candidates without bypassing login, paywalls, captcha, Cloudflare, robots.txt, or anti-bot controls.",
        "",
        "## Summary",
        "",
        _dict_table(payload.get("summary", {}), "status"),
        "",
        "## Sources",
        "",
    ]
    for row in payload.get("sources", []):
        lines.extend(
            [
                f"### {row.get('name')}",
                "",
                _kv_table(
                    {
                        "status": row.get("status"),
                        "base_url": row.get("base_url"),
                        "robots_allowed": row.get("robots_allowed"),
                        "status_code": row.get("status_code"),
                        "content_type": row.get("content_type"),
                        "download_links": len(row.get("download_links") or []),
                        "html_table_count": row.get("html_table_count"),
                        "warnings": "; ".join(row.get("warnings") or []),
                        "notes": row.get("notes"),
                    }
                ),
                "",
            ]
        )
    return "\n".join(lines) + "\n"


def _summary(rows: list[dict[str, Any]]) -> dict[str, int]:
    summary = {
        "usable_now": 0,
        "manual_export_needed": 0,
        "blocked_or_disallowed": 0,
        "paid_or_login_required": 0,
        "unknown_needs_review": 0,
    }
    for row in rows:
        status = str(row.get("status") or "unknown_needs_review")
        summary[status] = summary.get(status, 0) + 1
    return summary


def _count_html_tables(html: str) -> int:
    return len(read_html_tables(html))


def _read_text_if_html(path: Path, content_type: str) -> str:
    if path.suffix.casefold() not in {".html", ".htm"} and "html" not in content_type.casefold():
        return ""
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def _is_local_source(value: str) -> bool:
    if len(value) >= 3 and value[1] == ":" and value[2] in {"\\", "/"}:
        return True
    parsed = urlparse(value)
    return parsed.scheme in {"", "file"}


def _local_source_path(value: str) -> Path:
    if len(value) >= 3 and value[1] == ":" and value[2] in {"\\", "/"}:
        return Path(value)
    parsed = urlparse(value)
    if parsed.scheme == "file":
        return Path(parsed.path)
    return Path(value)


def _kv_table(values: dict[str, Any]) -> str:
    return _markdown_table(
        [{"metric": key, "value": value} for key, value in values.items()],
        ["metric", "value"],
    )


def _dict_table(values: dict[str, Any], key_name: str) -> str:
    return _markdown_table(
        [{key_name: key, "count": value} for key, value in values.items()],
        [key_name, "count"],
    )


def _markdown_table(rows: list[dict[str, Any]], columns: list[str]) -> str:
    if not rows:
        return "_No rows._"
    header = "| " + " | ".join(columns) + " |"
    separator = "| " + " | ".join("---" for _ in columns) + " |"
    body = []
    for row in rows:
        body.append(
            "| "
            + " | ".join(str(row.get(column, "")).replace("|", "\\|") for column in columns)
            + " |"
        )
    return "\n".join([header, separator, *body])


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


if __name__ == "__main__":
    raise SystemExit(main())
