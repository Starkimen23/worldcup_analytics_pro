"""Shared helpers for the v4 research pipeline.

The v4 layer is isolated from production v3.1 artifacts. Helpers in this file
write only under data/*/v4 or diagnostics/docs requested for research.
"""

from __future__ import annotations

import json
import math
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
DOCS_DIR = PROJECT_ROOT / "docs"
EXTERNAL_V4_DIR = DATA_DIR / "external" / "v4"
RAW_V4_DIR = DATA_DIR / "raw" / "v4"
PROCESSED_V4_DIR = DATA_DIR / "processed" / "v4"
FEATURES_V4_DIR = PROCESSED_V4_DIR / "features"
DIAGNOSTICS_V4_DIR = PROCESSED_V4_DIR / "diagnostics"
GLOBAL_DIAGNOSTICS_DIR = DATA_DIR / "processed" / "diagnostics"
DEFAULT_ENCODING = "utf-8"


def ensure_v4_dirs() -> None:
    for directory in (
        EXTERNAL_V4_DIR,
        RAW_V4_DIR,
        PROCESSED_V4_DIR,
        FEATURES_V4_DIR,
        DIAGNOSTICS_V4_DIR,
        GLOBAL_DIAGNOSTICS_DIR,
        DOCS_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)


def now_utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def rel(path: Path) -> str:
    try:
        return path.relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def write_csv(df: pd.DataFrame, path: Path, dry_run: bool = False) -> None:
    if dry_run:
        print(f"dry-run: would write {rel(path)} rows={len(df)}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding=DEFAULT_ENCODING)
    print(f"written: {rel(path)} rows={len(df)}")


def write_json(payload: dict[str, Any], path: Path, dry_run: bool = False) -> None:
    if dry_run:
        print(f"dry-run: would write {rel(path)}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=True), encoding=DEFAULT_ENCODING)
    print(f"written: {rel(path)}")


def write_metadata(
    dataset: str,
    output_path: Path,
    source: str,
    source_url: str,
    dry_run: bool,
    rows: int = 0,
    notes: str = "",
    extra: dict[str, Any] | None = None,
) -> None:
    metadata = {
        "dataset": dataset,
        "output_path": rel(output_path),
        "source": source,
        "source_url": source_url,
        "rows": rows,
        "generated_at": now_utc(),
        "dry_run": dry_run,
        "notes": notes,
    }
    if extra:
        metadata.update(extra)
    metadata_path = output_path.with_suffix(output_path.suffix + ".metadata.json")
    write_json(metadata, metadata_path, dry_run=dry_run)


def read_csv_if_exists(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, encoding=DEFAULT_ENCODING, low_memory=False)


def normalize_team(value: Any) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    text = str(value).strip().casefold()
    text = unicodedata.normalize("NFKD", text)
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = "".join(char if char.isalnum() else " " for char in text)
    return " ".join(text.split())


def classify_match_importance(tournament: Any) -> str:
    text = str(tournament or "").casefold()
    if "friendly" in text:
        return "friendly"
    if "qualif" in text:
        return "qualifier"
    if any(token in text for token in ("world cup", "euro", "copa america", "afcon", "asian cup", "gold cup")):
        return "major_tournament"
    if "nations league" in text:
        return "competitive"
    return "other"


def importance_k_factor(match_importance: str) -> float:
    if match_importance == "friendly":
        return 15.0
    if match_importance == "qualifier":
        return 30.0
    if match_importance == "major_tournament":
        return 45.0
    if match_importance == "competitive":
        return 35.0
    return 25.0


def result_label(home_score: Any, away_score: Any) -> str:
    home = int(home_score)
    away = int(away_score)
    if home > away:
        return "home_win"
    if home < away:
        return "away_win"
    return "draw"


def points_for(score_for: int, score_against: int) -> int:
    if score_for > score_against:
        return 3
    if score_for == score_against:
        return 1
    return 0


def safe_float(value: Any, default: float = 0.0) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return default
    if math.isnan(parsed):
        return default
    return parsed


def probability_metrics(rows: list[dict[str, Any]]) -> dict[str, float | int]:
    if not rows:
        return {
            "evaluated_matches": 0,
            "accuracy": 0.0,
            "balanced_accuracy": 0.0,
            "log_loss": 0.0,
            "brier_score": 0.0,
            "ranked_probability_score": 0.0,
            "ece": 0.0,
            "draw_f1": 0.0,
        }
    labels = ["home_win", "draw", "away_win"]
    eps = 1e-12
    correct = 0
    log_losses = []
    briers = []
    rps_values = []
    class_hits = {label: 0 for label in labels}
    class_counts = {label: 0 for label in labels}
    draw_tp = draw_fp = draw_fn = 0
    buckets: dict[int, list[tuple[float, int]]] = {}
    for row in rows:
        actual = str(row["actual_result"])
        probs = [safe_float(row[f"prob_{label}"]) for label in labels]
        total = sum(probs) or 1.0
        probs = [prob / total for prob in probs]
        pred_index = max(range(3), key=lambda idx: probs[idx])
        pred = labels[pred_index]
        is_correct = int(pred == actual)
        correct += is_correct
        class_counts[actual] += 1
        class_hits[actual] += is_correct
        actual_index = labels.index(actual)
        log_losses.append(-math.log(max(probs[actual_index], eps)))
        briers.append(sum((probs[idx] - (1.0 if idx == actual_index else 0.0)) ** 2 for idx in range(3)))
        cum_prob = 0.0
        cum_actual = 0.0
        rps = 0.0
        for idx in range(2):
            cum_prob += probs[idx]
            cum_actual += 1.0 if actual_index <= idx else 0.0
            rps += (cum_prob - cum_actual) ** 2
        rps_values.append(rps / 2.0)
        if pred == "draw" and actual == "draw":
            draw_tp += 1
        elif pred == "draw" and actual != "draw":
            draw_fp += 1
        elif pred != "draw" and actual == "draw":
            draw_fn += 1
        confidence = probs[pred_index]
        bucket = min(9, int(confidence * 10))
        buckets.setdefault(bucket, []).append((confidence, is_correct))
    recalls = [
        class_hits[label] / class_counts[label]
        for label in labels
        if class_counts[label] > 0
    ]
    ece = 0.0
    for items in buckets.values():
        avg_conf = sum(item[0] for item in items) / len(items)
        avg_acc = sum(item[1] for item in items) / len(items)
        ece += (len(items) / len(rows)) * abs(avg_conf - avg_acc)
    draw_precision = draw_tp / (draw_tp + draw_fp) if draw_tp + draw_fp else 0.0
    draw_recall = draw_tp / (draw_tp + draw_fn) if draw_tp + draw_fn else 0.0
    draw_f1 = 2 * draw_precision * draw_recall / (draw_precision + draw_recall) if draw_precision + draw_recall else 0.0
    return {
        "evaluated_matches": len(rows),
        "accuracy": round(correct / len(rows), 6),
        "balanced_accuracy": round(sum(recalls) / len(recalls), 6) if recalls else 0.0,
        "log_loss": round(sum(log_losses) / len(log_losses), 6),
        "brier_score": round(sum(briers) / len(briers), 6),
        "ranked_probability_score": round(sum(rps_values) / len(rps_values), 6),
        "ece": round(ece, 6),
        "draw_f1": round(draw_f1, 6),
    }


def md_table(headers: list[Any], rows: list[list[Any]]) -> str:
    if not rows:
        return "_No rows._"
    header = "| " + " | ".join(_escape_md(value) for value in headers) + " |"
    sep = "| " + " | ".join("---" for _ in headers) + " |"
    body = ["| " + " | ".join(_escape_md(value) for value in row) + " |" for row in rows]
    return "\n".join([header, sep, *body])


def _escape_md(value: Any) -> str:
    return str("" if value is None else value).replace("|", "\\|").replace("\n", " ")
