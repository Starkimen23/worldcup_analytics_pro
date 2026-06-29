"""Fetch or prepare Footiqo World Cup odds exports responsibly."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.odds.international.public_sources.common import (  # noqa: E402
    append_manifest_jsonl,
    check_robots_allowed,
    detect_download_links,
    fetch_public_url,
)
from src.odds.international.public_sources.footiqo_adapter import (  # noqa: E402
    load_footiqo_exports,
)


DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "raw" / "odds" / "international" / "footiqo"
DEFAULT_URL = "https://www.footiqo.com/"
DEFAULT_REPORT_INSTRUCTIONS = PROJECT_ROOT / "reports" / "footiqo_worldcup_manual_export_instructions.md"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch Footiqo World Cup odds exports.")
    parser.add_argument("--base-url", default=DEFAULT_URL)
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--max-pages", type=int, default=20)
    parser.add_argument("--delay-seconds", type=float, default=2.0)
    parser.add_argument("--dry-run", default="false")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    dry_run = str(args.dry_run).strip().casefold() in {"1", "true", "yes", "y"}
    output = _resolve(args.output)
    output.mkdir(parents=True, exist_ok=True)
    manifest_path = output / "footiqo_fetch_manifest.jsonl"
    instructions_path = output / "manual_export_instructions.md"
    report_instructions_path = DEFAULT_REPORT_INSTRUCTIONS
    manifest_rows = fetch_footiqo(
        args.base_url,
        output_dir=output,
        max_pages=args.max_pages,
        delay_seconds=args.delay_seconds,
        dry_run=dry_run,
    )
    append_manifest_jsonl(manifest_path, manifest_rows)
    normalized, warnings = load_footiqo_exports(output, project_root=PROJECT_ROOT)
    normalized_path = output / "footiqo_normalized_odds.csv"
    warnings_path = output / "footiqo_import_warnings.csv"
    normalized.to_csv(normalized_path, index=False, encoding="utf-8")
    warnings.to_csv(warnings_path, index=False, encoding="utf-8")
    instructions = _manual_instructions(args.base_url)
    instructions_path.write_text(instructions, encoding="utf-8")
    report_instructions_path.parent.mkdir(parents=True, exist_ok=True)
    report_instructions_path.write_text(instructions, encoding="utf-8")
    print(f"written: {manifest_path}")
    print(f"written: {normalized_path} rows={len(normalized)}")
    print(f"written: {warnings_path} rows={len(warnings)}")
    print(f"written: {instructions_path}")
    print(f"written: {report_instructions_path}")
    return 0


def fetch_footiqo(
    base_url: str,
    *,
    output_dir: Path,
    max_pages: int,
    delay_seconds: float,
    dry_run: bool,
) -> list[dict[str, object]]:
    """Fetch Footiqo base page and direct downloadable links when allowed."""

    rows: list[dict[str, object]] = []
    allowed, reason = check_robots_allowed(base_url)
    if allowed is False:
        return [
            {
                "url": base_url,
                "method": "robots",
                "parser_used": "robotparser",
                "warnings": ["robots_disallowed"],
                "robots_reason": reason,
            }
        ]
    if allowed is None and not dry_run:
        return [
            {
                "url": base_url,
                "method": "robots",
                "parser_used": "robotparser",
                "warnings": ["robots_unavailable_no_fetch_attempted"],
                "robots_reason": reason,
            }
        ]
    page_urls = _candidate_page_urls(base_url)
    downloaded_links: list[str] = []
    for page_url in page_urls[: max(1, int(max_pages))]:
        page_fetch = fetch_public_url(
            page_url,
            output_dir=output_dir / "raw",
            delay_seconds=delay_seconds,
            dry_run=dry_run,
        )
        page_fetch["parser_used"] = "footiqo_worldcup_page"
        rows.append(page_fetch)
        output_file = page_fetch.get("output_file")
        if not output_file or not Path(str(output_file)).exists():
            continue
        html = Path(str(output_file)).read_text(encoding="utf-8", errors="ignore")
        downloaded_links.extend(
            link
            for link in detect_download_links(html, page_url)
            if "world" in link.casefold() or "cup" in link.casefold() or "odds" in link.casefold()
        )
        linked_pages = _worldcup_page_links(html, page_url)
        for linked_page in linked_pages:
            if linked_page in page_urls or len(page_urls) >= max_pages:
                continue
            page_urls.append(linked_page)

    for link in sorted(dict.fromkeys(downloaded_links))[: max(0, int(max_pages))]:
        allowed_link, reason_link = check_robots_allowed(link)
        if allowed_link is False:
            rows.append(
                {
                    "url": link,
                    "method": "robots",
                    "parser_used": "robotparser",
                    "warnings": ["robots_disallowed"],
                    "robots_reason": reason_link,
                }
            )
            continue
        fetched = fetch_public_url(
            link,
            output_dir=output_dir / "raw",
            delay_seconds=delay_seconds,
            dry_run=dry_run,
        )
        fetched["parser_used"] = "footiqo_direct_download"
        rows.append(fetched)
    if not downloaded_links:
        rows.append(
            {
                "url": base_url,
                "method": "manual_export",
                "parser_used": "footiqo_manual_fallback",
                "warnings": ["no_direct_csv_xlsx_json_links_detected"],
            }
        )
    return rows


def _manual_instructions(base_url: str) -> str:
    return (
        "# Footiqo World Cup manual export fallback\n\n"
        "Use this only when the public page cannot be parsed cleanly without login, captcha, "
        "paywall, Cloudflare, or anti-bot bypass.\n\n"
        "1. Open the public Footiqo site in a normal browser:\n"
        f"   - `{base_url}`\n"
        "   - If search is available, search for `World Cup 2026` or `FIFA World Cup`.\n"
        "2. Select football, international/world, and the World Cup / World Cup 2026 competition.\n"
        "3. Open the Odds tab or the 1X2/Match Winner market view.\n"
        "4. If an export button exists, use Export CSV or Export Excel. Do not log in and do not bypass captcha/paywall/anti-bot controls.\n"
        "5. Save the exported file exactly here:\n"
        "   - `data/raw/odds/international/manual_exports/footiqo_worldcup_export.csv`\n"
        "6. Then run:\n"
        "   - `.venv\\Scripts\\python.exe scripts\\odds\\build_international_odds_feature_store.py --competition-scope international`\n"
    )


def _candidate_page_urls(base_url: str) -> list[str]:
    base = base_url.rstrip("/") + "/"
    return sorted(
        dict.fromkeys(
            [
                base_url,
                base + "football/",
                base + "football/world-cup-2026/",
                base + "football/world/world-cup-2026/",
                base + "football/world/fifa-world-cup/",
                base + "odds/football/world-cup-2026/",
            ]
        )
    )


def _worldcup_page_links(html: str, page_url: str) -> list[str]:
    import re
    from urllib.parse import urljoin

    links = []
    for match in re.finditer(r"href=[\"']([^\"']+)[\"']", html, flags=re.IGNORECASE):
        href = match.group(1).strip()
        lower = href.casefold()
        if "world" in lower and ("cup" in lower or "championship" in lower):
            links.append(urljoin(page_url, href))
    return sorted(dict.fromkeys(links))


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


if __name__ == "__main__":
    raise SystemExit(main())
