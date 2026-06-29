"""Fetch BetExplorer World Championship 2026 public 1X2 odds pages."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.odds.international.public_sources.betexplorer_adapter import (  # noqa: E402
    detect_betexplorer_match_links,
    normalize_betexplorer_html,
)
from src.odds.international.public_sources.common import (  # noqa: E402
    append_manifest_jsonl,
    check_robots_allowed,
    fetch_public_url,
)


DEFAULT_URL = "https://www.betexplorer.com/football/world/world-championship-2026/"
DEFAULT_OUTPUT = (
    PROJECT_ROOT / "data" / "raw" / "odds" / "international" / "betexplorer_worldcup_2026"
)
DEFAULT_AUDIT = PROJECT_ROOT / "data" / "processed" / "odds" / "betexplorer_worldcup_2026_audit.csv"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch BetExplorer World Cup 2026 1X2 odds.")
    parser.add_argument("--base-url", default=DEFAULT_URL)
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--max-matches", type=int, default=80)
    parser.add_argument("--delay-seconds", type=float, default=2.0)
    parser.add_argument("--dry-run", default="false")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    dry_run = _bool(args.dry_run)
    output = _resolve(args.output)
    output.mkdir(parents=True, exist_ok=True)
    normalized, audit, manifest = fetch_betexplorer_worldcup_2026(
        args.base_url,
        output_dir=output,
        max_matches=args.max_matches,
        delay_seconds=args.delay_seconds,
        dry_run=dry_run,
    )
    manifest_path = output / "betexplorer_worldcup_2026_fetch_manifest.jsonl"
    normalized_path = output / "betexplorer_worldcup_2026_normalized.csv"
    audit_path = DEFAULT_AUDIT
    append_manifest_jsonl(manifest_path, manifest)
    normalized.to_csv(normalized_path, index=False, encoding="utf-8")
    audit_path.parent.mkdir(parents=True, exist_ok=True)
    audit.to_csv(audit_path, index=False, encoding="utf-8")
    print(f"written: {manifest_path}")
    print(f"written: {normalized_path} rows={len(normalized)}")
    print(f"written: {audit_path} rows={len(audit)}")
    return 0


def fetch_betexplorer_worldcup_2026(
    base_url: str,
    *,
    output_dir: Path,
    max_matches: int,
    delay_seconds: float,
    dry_run: bool,
) -> tuple[pd.DataFrame, pd.DataFrame, list[dict[str, object]]]:
    """Fetch the competition page, results page, and public match detail pages."""

    manifest: list[dict[str, object]] = []
    frames: list[pd.DataFrame] = []
    audits: list[pd.DataFrame] = []
    seed_urls = [base_url, urljoin(base_url.rstrip("/") + "/", "results/")]
    detail_links: list[str] = []

    for url in seed_urls:
        fetch = _safe_fetch(url, output_dir=output_dir / "raw", delay_seconds=delay_seconds, dry_run=dry_run)
        fetch["parser_used"] = "betexplorer_seed"
        manifest.append(fetch)
        html = _read_fetch_html(fetch)
        if not html:
            continue
        frame, audit = normalize_betexplorer_html(html, source_file=str(fetch.get("output_file") or url), source_url=url)
        frames.append(frame)
        audits.append(audit)
        detail_links.extend(detect_betexplorer_match_links(html, url))

    for url in sorted(dict.fromkeys(detail_links))[: max(0, int(max_matches))]:
        fetch = _safe_fetch(url, output_dir=output_dir / "raw", delay_seconds=delay_seconds, dry_run=dry_run)
        fetch["parser_used"] = "betexplorer_match_detail"
        manifest.append(fetch)
        html = _read_fetch_html(fetch)
        if not html:
            continue
        frame, audit = normalize_betexplorer_html(html, source_file=str(fetch.get("output_file") or url), source_url=url)
        frames.append(frame)
        audits.append(audit)

    non_empty_frames = [frame for frame in frames if not frame.empty]
    non_empty_audits = [frame for frame in audits if not frame.empty]
    normalized = pd.concat(non_empty_frames, ignore_index=True) if non_empty_frames else pd.DataFrame()
    audit = pd.concat(non_empty_audits, ignore_index=True) if non_empty_audits else pd.DataFrame()
    return normalized, audit, manifest


def _safe_fetch(
    url: str,
    *,
    output_dir: Path,
    delay_seconds: float,
    dry_run: bool,
) -> dict[str, object]:
    allowed, reason = check_robots_allowed(url)
    if allowed is False:
        return {
            "url": url,
            "method": "robots",
            "parser_used": "robotparser",
            "warnings": ["robots_disallowed"],
            "robots_reason": reason,
        }
    if allowed is None and not dry_run:
        return {
            "url": url,
            "method": "robots",
            "parser_used": "robotparser",
            "warnings": ["robots_unavailable_no_fetch_attempted"],
            "robots_reason": reason,
        }
    return fetch_public_url(
        url,
        output_dir=output_dir,
        delay_seconds=delay_seconds,
        dry_run=dry_run,
    )


def _read_fetch_html(fetch: dict[str, object]) -> str:
    output_file = fetch.get("output_file")
    if not output_file:
        return ""
    path = Path(str(output_file))
    if not path.exists() or path.suffix.casefold() not in {".html", ".htm"}:
        return ""
    return path.read_text(encoding="utf-8", errors="ignore")


def _bool(value: object) -> bool:
    return str(value or "").strip().casefold() in {"1", "true", "yes", "y"}


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


if __name__ == "__main__":
    raise SystemExit(main())
