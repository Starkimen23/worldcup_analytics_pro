"""Generate XGBoost challenger predictions for odds-sourced World Cup fixtures.

Offline diagnostic-only research. This script reads prebuilt v4.1 future
features, uses no odds columns as model inputs, and writes probabilities only.
"""

from __future__ import annotations

import argparse
import json
import pickle
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import xgboost as xgb

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.models.train_xgboost_1x2_challenger import (  # noqa: E402
    FEATURE_NAMES,
    MODEL_NAME,
    MODEL_PATH,
    apply_temperature,
    assert_no_forbidden_features,
    normalize_probabilities,
)

DEFAULT_FEATURES = PROJECT_ROOT / "data" / "processed" / "features" / "v4_1_future_features_from_odds.csv"
DEFAULT_OUTPUT = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "predictions"
    / "xgboost_predictions_worldcup_odds_fixtures_asof.csv"
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate XGBoost predictions for odds fixtures.")
    parser.add_argument("--features", default=str(DEFAULT_FEATURES))
    parser.add_argument("--model", default=str(MODEL_PATH))
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    features = pd.read_csv(_resolve(args.features), low_memory=False)
    model = load_model(_resolve(args.model))
    predictions = generate_predictions(features, model)
    output = _resolve(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    predictions.to_csv(output, index=False, encoding="utf-8")
    output.with_suffix(output.suffix + ".metadata.json").write_text(
        json.dumps(
            {
                "dataset": "xgboost_predictions_worldcup_odds_fixtures_asof",
                "generated_at": now_utc(),
                "model_name": MODEL_NAME,
                "source": rel(_resolve(args.features)),
                "model": rel(_resolve(args.model)),
                "rows": len(predictions),
                "diagnostic_only": True,
                "notes": "Offline XGBoost shadow predictions for future fixtures; no production endpoint changes.",
            },
            indent=2,
            ensure_ascii=True,
        ),
        encoding="utf-8",
    )
    print(f"written: {output} rows={len(predictions)}")
    print("diagnostic_only=true")
    return 0


def load_model(path: Path) -> dict[str, Any]:
    with path.open("rb") as handle:
        model = pickle.load(handle)
    feature_names = list(model.get("feature_names") or FEATURE_NAMES)
    assert_no_forbidden_features(feature_names)
    missing = [feature for feature in FEATURE_NAMES if feature not in feature_names]
    if missing:
        raise ValueError(f"XGBoost artifact missing expected feature(s): {missing}")
    if not bool(model.get("diagnostic_only", False)):
        raise ValueError("Refusing to use non-diagnostic XGBoost artifact.")
    return model


def generate_predictions(features: pd.DataFrame, model: dict[str, Any]) -> pd.DataFrame:
    columns = [
        "research_fixture_id",
        "source_fixture_id",
        "internal_match_id",
        "match_date",
        "kickoff_utc",
        "home_team",
        "away_team",
        "p_home_xgb",
        "p_draw_xgb",
        "p_away_xgb",
        "model_name",
        "diagnostic_only",
        "feature_quality_score",
        "missing_feature_flags",
    ]
    if features.empty:
        return pd.DataFrame(columns=columns)
    frame = features.copy()
    if "not_predictable" in frame.columns:
        mask = frame["not_predictable"].astype(str).str.casefold().isin({"1", "true", "yes", "y"})
        frame = frame[~mask].copy()
    if frame.empty:
        return pd.DataFrame(columns=columns)
    feature_names = list(model.get("feature_names") or FEATURE_NAMES)
    assert_no_forbidden_features(feature_names)
    for feature in feature_names:
        if feature not in frame.columns:
            frame[feature] = 0.0
    raw_x = frame[feature_names].fillna(0.0).to_numpy(dtype=float)
    booster = model["booster"]
    dmatrix = xgb.DMatrix(raw_x, feature_names=feature_names)
    probs = normalize_probabilities(np.asarray(booster.predict(dmatrix), dtype=float))
    probs = apply_temperature(probs, float(model.get("temperature", 1.0)))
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
    output["p_home_xgb"] = probs[:, 0]
    output["p_draw_xgb"] = probs[:, 1]
    output["p_away_xgb"] = probs[:, 2]
    output["model_name"] = MODEL_NAME
    output["diagnostic_only"] = True
    return output[columns]


def now_utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def rel(path: Path) -> str:
    try:
        return path.relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


if __name__ == "__main__":
    raise SystemExit(main())
