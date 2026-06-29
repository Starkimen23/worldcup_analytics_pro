"""Capture a public read-only 1xBet World Cup 2026 1X2 snapshot."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.odds.international.public_sources.common import (  # noqa: E402
    append_manifest_jsonl,
    check_robots_allowed,
    fetch_public_url,
    safe_filename_from_url,
)
from src.odds.international.public_sources.onexbet_adapter import normalize_onexbet_html  # noqa: E402
from src.odds.international.public_sources.targeted_1x2 import (  # noqa: E402
    BLOCKED,
    JS_REQUIRED,
    LOGIN_REQUIRED,
    classify_access_issue,
)


DEFAULT_URL = "https://1xbet.com/en/line/football/2708736-world-cup-2026"
DEFAULT_OUTPUT = (
    PROJECT_ROOT / "data" / "raw" / "odds" / "international" / "1xbet_worldcup_2026"
)
DEFAULT_AUDIT = PROJECT_ROOT / "data" / "processed" / "odds" / "1xbet_worldcup_2026_audit.csv"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch 1xBet World Cup 2026 public 1X2 snapshot.")
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--delay-seconds", type=float, default=2.0)
    parser.add_argument("--dry-run", default="false")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    output = _resolve(args.output)
    output.mkdir(parents=True, exist_ok=True)
    normalized, audit, manifest = fetch_onexbet_worldcup_2026_snapshot(
        args.url,
        output_dir=output,
        delay_seconds=args.delay_seconds,
        dry_run=_bool(args.dry_run),
    )
    manifest_path = output / "1xbet_worldcup_2026_fetch_manifest.jsonl"
    normalized_path = output / "1xbet_worldcup_2026_normalized.csv"
    audit_path = DEFAULT_AUDIT
    append_manifest_jsonl(manifest_path, manifest)
    normalized.to_csv(normalized_path, index=False, encoding="utf-8")
    audit_path.parent.mkdir(parents=True, exist_ok=True)
    audit.to_csv(audit_path, index=False, encoding="utf-8")
    print(f"written: {manifest_path}")
    print(f"written: {normalized_path} rows={len(normalized)}")
    print(f"written: {audit_path} rows={len(audit)}")
    return 0


def fetch_onexbet_worldcup_2026_snapshot(
    url: str,
    *,
    output_dir: Path,
    delay_seconds: float,
    dry_run: bool,
) -> tuple[pd.DataFrame, pd.DataFrame, list[dict[str, object]]]:
    manifest: list[dict[str, object]] = []
    fetch = _safe_fetch(url, output_dir=output_dir / "raw", delay_seconds=delay_seconds, dry_run=dry_run)
    fetch["parser_used"] = "1xbet_public_snapshot"
    manifest.append(fetch)
    html = _read_fetch_html(fetch)
    if html:
        access_issue = classify_access_issue(html, url)
        if access_issue == JS_REQUIRED and not dry_run:
            rendered = _try_public_playwright_render(url, output_dir=output_dir / "raw")
            manifest.append(rendered)
            rendered_file = rendered.get("output_file")
            if rendered_file and Path(str(rendered_file)).exists():
                html = Path(str(rendered_file)).read_text(encoding="utf-8", errors="ignore")
                fetch = rendered
        elif access_issue in {LOGIN_REQUIRED, BLOCKED}:
            frame, audit = normalize_onexbet_html(html, source_file=str(fetch.get("output_file") or url), source_url=url)
            return frame, audit, manifest
    frame, audit = normalize_onexbet_html(html, source_file=str(fetch.get("output_file") or url), source_url=url)
    return frame, audit, manifest


def _try_public_playwright_render(url: str, *, output_dir: Path) -> dict[str, object]:
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / safe_filename_from_url(url, suffix=".rendered.html")
    try:
        from playwright.sync_api import sync_playwright  # type: ignore
    except Exception as error:
        return {
            "url": url,
            "method": "playwright",
            "parser_used": "playwright_unavailable",
            "output_file": None,
            "warnings": [f"playwright_unavailable: {error}"],
        }
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(2500)
            html = page.content()
            browser.close()
        if classify_access_issue(html, url) in {LOGIN_REQUIRED, BLOCKED}:
            return {
                "url": url,
                "method": "playwright",
                "parser_used": "playwright_public_render",
                "output_file": None,
                "warnings": ["login_captcha_or_antibot_detected"],
            }
        target.write_text(html, encoding="utf-8")
        return {
            "url": url,
            "method": "playwright",
            "parser_used": "playwright_public_render",
            "output_file": str(target),
            "warnings": [],
        }
    except Exception as error:
        return {
            "url": url,
            "method": "playwright",
            "parser_used": "playwright_public_render",
            "output_file": None,
            "warnings": [f"playwright_render_failed: {error}"],
        }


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
