"""Stage daily pipeline artifacts for the GitHub Actions commit step.

This script is intentionally conservative: it stages only the known daily data
paths, prints a concise summary, and fails if a forbidden backup/cache/temp path
is staged.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

ALLOWED_STAGE_PATHS = [
    "data/external/fifa/fifa_mens_ranking_latest.csv",
    "data/processed/live",
    "data/processed/v4",
    "data/raw/v4/martj42_results.csv",
]

FORBIDDEN_COMMIT_PATTERNS = [
    re.compile(r"(^|/)__pycache__/"),
    re.compile(r"(^|/)\.pytest_cache/"),
    re.compile(r"(^|/)\.tmp/"),
    re.compile(r"(^|/)tmp/"),
    re.compile(r"(^|/)data/processed/v4/snapshots/"),
    re.compile(r"(^|/)data/processed/v4/diagnostics/daily_update_.*\.log$"),
    re.compile(r"\.pyc$"),
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Stage safe daily update artifacts.")
    parser.add_argument("--check-only", action="store_true", help="Do not run git add; only validate current staged files.")
    args = parser.parse_args()

    if not args.check_only:
        run_git(["add", "-A", *ALLOWED_STAGE_PATHS])
    staged = staged_changes()
    forbidden = forbidden_staged_paths([path for _, path in staged])
    print_summary(staged)
    if forbidden:
        print("Forbidden paths staged for commit:", file=sys.stderr)
        for path in forbidden:
            print(f"  {path}", file=sys.stderr)
        raise SystemExit(1)


def staged_changes() -> list[tuple[str, str]]:
    result = run_git(["diff", "--cached", "--name-status"], capture=True)
    rows: list[tuple[str, str]] = []
    for line in result.stdout.splitlines():
        if not line.strip():
            continue
        status, path = parse_name_status_line(line)
        rows.append((status, path))
    return rows


def parse_name_status_line(line: str) -> tuple[str, str]:
    parts = line.split("\t")
    if len(parts) >= 3 and (parts[0].startswith("R") or parts[0].startswith("C")):
        return parts[0], parts[2].replace("\\", "/")
    if len(parts) >= 2:
        return parts[0], parts[1].replace("\\", "/")
    return "?", line.replace("\\", "/")


def forbidden_staged_paths(paths: list[str]) -> list[str]:
    return [path for path in paths if is_forbidden_commit_path(path)]


def is_forbidden_commit_path(path: str) -> bool:
    normalized = path.replace("\\", "/")
    return any(pattern.search(normalized) for pattern in FORBIDDEN_COMMIT_PATTERNS)


def print_summary(staged: list[tuple[str, str]]) -> None:
    print("Daily update staged file summary")
    if not staged:
        print("No staged daily artifact changes.")
        return
    counts: dict[str, int] = {}
    for status, _ in staged:
        counts[status] = counts.get(status, 0) + 1
    print("Counts: " + ", ".join(f"{status}={count}" for status, count in sorted(counts.items())))
    for status, path in staged:
        print(f"{status}\t{path}")


def run_git(args: list[str], capture: bool = False) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=PROJECT_ROOT,
        text=True,
        capture_output=capture,
        check=True,
    )


if __name__ == "__main__":
    main()
