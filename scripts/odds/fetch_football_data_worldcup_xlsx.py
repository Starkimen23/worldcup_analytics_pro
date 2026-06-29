"""Fetch public Football-Data World Cup XLSX/CSV files when available."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.odds.international.public_sources.common import (  # noqa: E402
    append_manifest_jsonl,
    check_robots_allowed,
    detect_download_links,
    fetch_public_url,
)
from src.odds.international.public_sources.football_data_worldcup_adapter import (  # noqa: E402
    load_football_data_worldcup_exports,
)


DEFAULT_OUTPUT = (
    PROJECT_ROOT / "data" / "raw" / "odds" / "international" / "football_data_worldcup"
)
DEFAULT_URL = "https://www.football-data.co.uk/"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch Football-Data World Cup XLSX/CSV.")
    parser.add_argument("--base-url", default=DEFAULT_URL)
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--dry-run", default="false")
    parser.add_argument("--delay-seconds", type=float, default=2.0)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    dry_run = str(args.dry_run).strip().casefold() in {"1", "true", "yes", "y"}
    output = _resolve(args.output)
    output.mkdir(parents=True, exist_ok=True)
    rows = fetch_football_data_worldcup(
        args.base_url,
        output_dir=output,
        dry_run=dry_run,
        delay_seconds=args.delay_seconds,
    )
    manifest_path = output / "football_data_worldcup_fetch_manifest.jsonl"
    append_manifest_jsonl(manifest_path, rows)
    normalized, warnings = load_football_data_worldcup_exports(output, project_root=PROJECT_ROOT)
    normalized_path = output / "football_data_worldcup_normalized.csv"
    warnings_path = output / "football_data_worldcup_import_warnings.csv"
    normalized.to_csv(normalized_path, index=False, encoding="utf-8")
    warnings.to_csv(warnings_path, index=False, encoding="utf-8")
    print(f"written: {manifest_path}")
    print(f"written: {normalized_path} rows={len(normalized)}")
    print(f"written: {warnings_path} rows={len(warnings)}")
    return 0


def fetch_football_data_worldcup(
    base_url: str,
    *,
    output_dir: Path,
    dry_run: bool,
    delay_seconds: float,
) -> list[dict[str, object]]:
    """Fetch Football-Data base page and World Cup-like file links."""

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
    rows = [
        fetch_public_url(
            base_url,
            output_dir=output_dir / "raw",
            delay_seconds=delay_seconds,
            dry_run=dry_run,
        )
    ]
    rows[0]["parser_used"] = "football_data_base"
    output_file = rows[0].get("output_file")
    if not output_file or not Path(str(output_file)).exists():
        return rows
    html = Path(str(output_file)).read_text(encoding="utf-8", errors="ignore")
    links = [
        link
        for link in detect_download_links(html, base_url)
        if any(token in link.casefold() for token in ("world", "wc", "fifa", "international"))
    ]
    if not links:
        rows.append(
            {
                "url": base_url,
                "method": "manual_export",
                "parser_used": "football_data_worldcup_manual_fallback",
                "warnings": ["no_worldcup_xlsx_csv_links_detected"],
            }
        )
        return rows
    for link in links:
        fetched = fetch_public_url(
            link,
            output_dir=output_dir / "raw",
            delay_seconds=delay_seconds,
            dry_run=dry_run,
        )
        fetched["parser_used"] = "football_data_worldcup_direct_download"
        rows.append(fetched)
    return rows


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


if __name__ == "__main__":
    raise SystemExit(main())
