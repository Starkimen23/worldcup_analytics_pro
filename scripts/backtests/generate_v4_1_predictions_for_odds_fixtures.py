"""Generate v4.1 predictions for odds-sourced future fixtures."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.backtests.generate_v4_1_predictions_asof import (  # noqa: E402
    DEFAULT_METADATA,
    DEFAULT_WEIGHTS,
    MODEL_NAME,
    MODEL_VERSION,
)


DEFAULT_FEATURES = PROJECT_ROOT / "data" / "processed" / "features" / "v4_1_future_features_from_odds.csv"
DEFAULT_OUTPUT = (
    PROJECT_ROOT / "data" / "processed" / "predictions" / "v4_1_predictions_worldcup_odds_fixtures_asof.csv"
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate v4.1 predictions for odds fixtures.")
    parser.add_argument("--features", default=str(DEFAULT_FEATURES))
    parser.add_argument("--weights", default=str(DEFAULT_WEIGHTS))
    parser.add_argument("--metadata", default=str(DEFAULT_METADATA))
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--temperature", type=float, default=None)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    features = pd.read_csv(_resolve(args.features), low_memory=False)
    weights = pd.read_csv(_resolve(args.weights))
    metadata = _read_json(_resolve(args.metadata))
    temperature = float(args.temperature or metadata.get("best_temperature") or 0.8)
    predictions = generate_future_predictions(features, weights, temperature=temperature)
    output = _resolve(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    predictions.to_csv(output, index=False, encoding="utf-8")
    output.with_suffix(output.suffix + ".metadata.json").write_text(
        json.dumps(
            {
                "dataset": "v4_1_predictions_worldcup_odds_fixtures_asof",
                "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
                "model_name": MODEL_NAME,
                "model_version": MODEL_VERSION,
                "source": str(_resolve(args.features).relative_to(PROJECT_ROOT)),
                "weights": str(_resolve(args.weights).relative_to(PROJECT_ROOT)),
                "temperature": temperature,
                "rows": len(predictions),
                "notes": "Offline research predictions for odds-sourced future fixtures; y_true is unavailable.",
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"written: {output} rows={len(predictions)}")
    return 0


def generate_future_predictions(
    features: pd.DataFrame,
    weights_frame: pd.DataFrame,
    *,
    temperature: float,
) -> pd.DataFrame:
    """Generate v4.1 probabilities without requiring y_true or match_id."""

    ordered_features = [
        feature
        for feature in weights_frame["feature"].astype(str).tolist()
        if feature != "intercept"
    ]
    columns = [
        "research_fixture_id",
        "source_fixture_id",
        "internal_match_id",
        "match_date",
        "kickoff_utc",
        "home_team",
        "away_team",
        "split",
        "p_home_model",
        "p_draw_model",
        "p_away_model",
        "y_true",
        "model_name",
        "model_version",
        "diagnostic_only",
        "feature_quality_score",
        "missing_feature_flags",
    ]
    if features.empty:
        return pd.DataFrame(columns=columns)
    frame = features.copy()
    for feature in ordered_features:
        if feature not in frame.columns:
            frame[feature] = 0.0
    if "not_predictable" in frame.columns:
        frame = frame[~frame["not_predictable"].astype(str).str.casefold().isin({"1", "true", "yes", "y"})].copy()
    if frame.empty:
        return pd.DataFrame(columns=columns)
    raw_x = frame[ordered_features].fillna(0.0).to_numpy(dtype=float)
    feature_weights = weights_frame[weights_frame["feature"] != "intercept"].copy()
    means = feature_weights["train_mean"].astype(float).to_numpy()
    stds = feature_weights["train_std"].astype(float).replace(0, 1.0).to_numpy()
    x = (raw_x - means) / stds
    x = np.concatenate([np.ones((len(x), 1)), x], axis=1)
    weights = weights_frame[["home_win", "draw", "away_win"]].astype(float).to_numpy()
    probs = _softmax((x @ weights) / max(float(temperature), 1e-6))
    output = frame[
        [
            "research_fixture_id",
            "source_fixture_id",
            "internal_match_id",
            "match_date",
            "kickoff_utc",
            "home_team",
            "away_team",
            "feature_quality_score",
            "missing_feature_flags",
        ]
    ].copy()
    output["split"] = "future/current"
    output["p_home_model"] = probs[:, 0]
    output["p_draw_model"] = probs[:, 1]
    output["p_away_model"] = probs[:, 2]
    output["y_true"] = pd.NA
    output["model_name"] = MODEL_NAME
    output["model_version"] = MODEL_VERSION
    output["diagnostic_only"] = True
    return output[columns]


def _softmax(logits: np.ndarray) -> np.ndarray:
    shifted = logits - logits.max(axis=1, keepdims=True)
    exps = np.exp(shifted)
    return exps / exps.sum(axis=1, keepdims=True)


def _read_json(path: Path) -> dict[str, object]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


if __name__ == "__main__":
    raise SystemExit(main())
