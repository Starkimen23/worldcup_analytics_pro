"""Generate offline v4.1 predictions from frozen weights and feature store."""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.v4.common import result_label, safe_float  # noqa: E402


MODEL_VERSION = "v4_1_weighted_softmax_elo_form"
MODEL_NAME = "WeightedSoftmaxEloFormModel"
DEFAULT_FEATURE_STORE = PROJECT_ROOT / "data" / "processed" / "v4" / "match_feature_store_asof.csv"
DEFAULT_WEIGHTS = PROJECT_ROOT / "data" / "processed" / "v4" / "diagnostics" / "v4_1_weighted_softmax_weights.csv"
DEFAULT_METADATA = PROJECT_ROOT / "data" / "processed" / "v4" / "diagnostics" / "v4_1_weighted_softmax_metrics.csv.metadata.json"
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "processed" / "predictions" / "v4_1_predictions_asof.csv"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate offline v4.1 prediction CSV.")
    parser.add_argument("--feature-store", default=str(DEFAULT_FEATURE_STORE))
    parser.add_argument("--weights", default=str(DEFAULT_WEIGHTS))
    parser.add_argument("--metadata", default=str(DEFAULT_METADATA))
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--temperature", type=float, default=None)
    parser.add_argument(
        "--competition-scope",
        default="all",
        choices=["worldcup", "international", "all"],
        help="Optional research filter; does not change the production model.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    feature_store = pd.read_csv(_resolve(args.feature_store), low_memory=False)
    weights = pd.read_csv(_resolve(args.weights))
    metadata = _read_json(_resolve(args.metadata))
    temperature = float(args.temperature or metadata.get("best_temperature") or 0.8)
    feature_store = _filter_feature_store_scope(feature_store, args.competition_scope)
    predictions = generate_predictions(feature_store, weights, temperature=temperature)
    output = _resolve(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    predictions.to_csv(output, index=False, encoding="utf-8")
    metadata_path = output.with_suffix(output.suffix + ".metadata.json")
    metadata_path.write_text(
        json.dumps(
            {
                "dataset": "v4_1_predictions_asof",
                "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
                "model_name": MODEL_NAME,
                "model_version": MODEL_VERSION,
                "source": str(_resolve(args.feature_store).relative_to(PROJECT_ROOT)),
                "weights": str(_resolve(args.weights).relative_to(PROJECT_ROOT)),
                "temperature": temperature,
                "competition_scope": args.competition_scope,
                "rows": len(predictions),
                "notes": "Offline research predictions from frozen v4.1 weights; no production endpoint changes.",
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"written: {output} rows={len(predictions)}")
    return 0


def generate_predictions(
    feature_store: pd.DataFrame,
    weights_frame: pd.DataFrame,
    *,
    temperature: float,
) -> pd.DataFrame:
    """Generate one prediction row per feature-store match."""
    frame = feature_store.copy()
    if "match_id" not in frame.columns:
        frame["match_id"] = range(1, len(frame) + 1)
    frame["match_date_parsed"] = pd.to_datetime(frame["match_date"], errors="coerce")
    frame = frame.dropna(subset=["match_date_parsed"]).copy()
    feature_rows = [_features_for_row(row) for row in frame.to_dict("records")]
    features = pd.DataFrame(feature_rows)
    ordered_features = [
        feature
        for feature in weights_frame["feature"].astype(str).tolist()
        if feature != "intercept"
    ]
    raw_x = features[ordered_features].fillna(0.0).to_numpy(dtype=float)
    means = weights_frame[weights_frame["feature"] != "intercept"]["train_mean"].astype(float).to_numpy()
    stds = weights_frame[weights_frame["feature"] != "intercept"]["train_std"].astype(float).replace(0, 1.0).to_numpy()
    x = (raw_x - means) / stds
    x = np.concatenate([np.ones((len(x), 1)), x], axis=1)
    weights = weights_frame[["home_win", "draw", "away_win"]].astype(float).to_numpy()
    logits = x @ weights
    probs = _softmax(logits / max(float(temperature), 1e-6))
    output = frame[
        [
            "match_id",
            "match_date",
            *([] if "kickoff_utc" not in frame.columns else ["kickoff_utc"]),
            *([] if "competition" not in frame.columns else ["competition"]),
            "home_team",
            "away_team",
            "home_score",
            "away_score",
            "match_importance",
            "neutral",
            "elo_diff_pre",
        ]
    ].copy()
    output["split"] = output["match_date"].map(_split_for_date)
    output["p_home_model"] = probs[:, 0]
    output["p_draw_model"] = probs[:, 1]
    output["p_away_model"] = probs[:, 2]
    output["y_true"] = [
        result_label(row["home_score"], row["away_score"])
        for row in output.to_dict("records")
    ]
    output["model_name"] = MODEL_NAME
    output["model_version"] = MODEL_VERSION
    output["feature_asof_date"] = datetime.now(timezone.utc).date().isoformat()
    output = output.rename(columns={"elo_diff_pre": "elo_diff"})
    columns = [
        "match_id",
        "match_date",
        "kickoff_utc",
        "competition",
        "home_team",
        "away_team",
        "neutral",
        "split",
        "p_home_model",
        "p_draw_model",
        "p_away_model",
        "y_true",
        "model_name",
        "model_version",
        "feature_asof_date",
        "elo_diff",
        "match_importance",
    ]
    for column in ("kickoff_utc", "competition"):
        if column not in output.columns:
            output[column] = pd.NA
    return output[columns]


def _features_for_row(row: dict[str, Any]) -> dict[str, float]:
    days_home = safe_float(row.get("days_since_last_match_home"), 30.0)
    days_away = safe_float(row.get("days_since_last_match_away"), 30.0)
    importance = str(row.get("match_importance", "other"))
    return {
        "elo_diff": safe_float(row.get("elo_diff_pre")) / 400.0,
        "form_points_diff": (
            safe_float(row.get("last_10_points_home"))
            - safe_float(row.get("last_10_points_away"))
        )
        / 30.0,
        "form_goal_diff": (
            safe_float(row.get("goal_diff_last_10_home"))
            - safe_float(row.get("goal_diff_last_10_away"))
        )
        / 30.0,
        "opponent_elo_diff": (
            safe_float(row.get("average_opponent_elo_last_10_home"), 1500.0)
            - safe_float(row.get("average_opponent_elo_last_10_away"), 1500.0)
        )
        / 400.0,
        "rest_diff": (math.log1p(max(days_home, 0.0)) - math.log1p(max(days_away, 0.0)))
        / 4.0,
        "is_neutral": 1.0 if str(row.get("neutral")).casefold() == "true" else 0.0,
        "is_friendly": 1.0 if importance == "friendly" else 0.0,
        "is_qualifier": 1.0 if importance == "qualifier" else 0.0,
        "is_major_tournament": 1.0 if importance == "major_tournament" else 0.0,
    }


def _softmax(logits: np.ndarray) -> np.ndarray:
    shifted = logits - logits.max(axis=1, keepdims=True)
    exps = np.exp(shifted)
    return exps / exps.sum(axis=1, keepdims=True)


def _split_for_date(value: Any) -> str:
    date = pd.to_datetime(value, errors="coerce")
    if pd.isna(date):
        return "unknown"
    year = int(date.year)
    if year < 2010:
        return "train"
    if year < 2018:
        return "validation"
    return "test"


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _filter_feature_store_scope(feature_store: pd.DataFrame, scope: str) -> pd.DataFrame:
    """Apply a conservative offline scope filter for generated prediction files."""

    if scope == "all":
        return feature_store.copy()
    frame = feature_store.copy()
    if scope == "worldcup":
        if "competition" in frame.columns:
            mask = frame["competition"].astype(str).str.casefold().str.contains("world cup", na=False)
            mask &= ~frame["competition"].astype(str).str.casefold().str.contains("qual", na=False)
            return frame[mask].copy()
        if "match_importance" in frame.columns:
            return frame[frame["match_importance"].astype(str) == "major_tournament"].copy()
        return frame.iloc[0:0].copy()
    if "source" in frame.columns:
        domestic = frame["source"].astype(str).str.casefold().str.contains("football-data|domestic", na=False)
        return frame[~domestic].copy()
    return frame.copy()


def _resolve(path: str) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


if __name__ == "__main__":
    raise SystemExit(main())
