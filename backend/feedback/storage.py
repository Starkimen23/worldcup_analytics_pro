"""JSONL storage for beta feedback."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.paths import DATA_DIR

FEEDBACK_PATH = DATA_DIR / "feedback" / "beta_feedback.jsonl"


def append_feedback(feedback: dict[str, Any], path: Path | None = None) -> Path:
    """Append one feedback event to JSONL."""
    path = path or FEEDBACK_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **feedback,
    }
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
    return path


def read_feedback(limit: int = 100, path: Path | None = None) -> list[dict[str, Any]]:
    """Read latest feedback events."""
    path = path or FEEDBACK_PATH
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows[-limit:]
