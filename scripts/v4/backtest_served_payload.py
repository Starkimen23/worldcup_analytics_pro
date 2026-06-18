"""Backtest the exact served 1X2 payload with historical point-in-time cutoffs."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Callable

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.services.prediction_pipeline import build_match_prediction_payload  # noqa: E402
from scripts.v4.common import probability_metrics  # noqa: E402
from src.prediction_modes import PredictionMode  # noqa: E402

FEATURE_STORE = PROJECT_ROOT / "data/processed/v4/match_feature_store_asof.csv"
OUTPUT_DIR = PROJECT_ROOT / "data/processed/v4/diagnostics"
Predictor = Callable[..., dict[str, Any]]


def run_served_payload_backtest(
    matches: pd.DataFrame,
    *,
    predictor: Predictor = build_match_prediction_payload,
    min_date: str | None = None,
    max_date: str | None = None,
    sample_size: int | None = 100,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    frame = matches.copy()
    frame["match_date_parsed"] = pd.to_datetime(frame["match_date"], errors="coerce")
    frame = frame.dropna(subset=["match_date_parsed"]).sort_values("match_date_parsed")
    if min_date:
        frame = frame[frame["match_date_parsed"] >= pd.Timestamp(min_date)]
    if max_date:
        frame = frame[frame["match_date_parsed"] <= pd.Timestamp(max_date)]
    if sample_size is not None:
        frame = frame.tail(max(1, int(sample_size)))

    rows: list[dict[str, Any]] = []
    for match in frame.to_dict("records"):
        as_of = pd.Timestamp(match["match_date_parsed"]).isoformat()
        payload = predictor(
            str(match["home_team"]),
            str(match["away_team"]),
            prediction_mode=PredictionMode.HISTORICAL_REPLAY_ASOF.value,
            as_of=as_of,
            neutral=_as_bool(match.get("neutral"), default=True),
            match_importance=str(match.get("match_importance") or "other"),
            live_overlay_enabled=False,
        )
        data_cutoff = payload.get("data_cutoff")
        if data_cutoff and pd.Timestamp(data_cutoff) >= pd.Timestamp(as_of):
            raise RuntimeError(
                f"Future leakage detected for {match['home_team']} vs {match['away_team']}: "
                f"data_cutoff={data_cutoff}, as_of={as_of}."
            )
        rows.append(
            {
                "match_date": match["match_date"],
                "home_team": match["home_team"],
                "away_team": match["away_team"],
                "actual_result": match["result"],
                "prob_home_win": payload["prob_team_a_win"],
                "prob_draw": payload["prob_draw"],
                "prob_away_win": payload["prob_team_b_win"],
                "prediction_mode": payload["prediction_mode"],
                "as_of": payload["as_of"],
                "data_cutoff": data_cutoff,
                "overlay_applied": payload["overlay_applied"],
                "scoreline_source": payload["scoreline_source"],
                "fallback_used": payload.get("data_quality", {}).get("fallback_used", False),
            }
        )
    predictions = pd.DataFrame(rows)
    summary = probability_metrics(predictions.to_dict("records"))
    summary.update(
        {
            "prediction_mode": PredictionMode.HISTORICAL_REPLAY_ASOF.value,
            "served_payload": True,
            "strictly_before_as_of": True,
            "sample_mode": sample_size is not None,
            "date_min": predictions["match_date"].min() if not predictions.empty else None,
            "date_max": predictions["match_date"].max() if not predictions.empty else None,
        }
    )
    return predictions, summary


def write_outputs(predictions: pd.DataFrame, summary: dict[str, Any], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    predictions.to_csv(output_dir / "served_payload_backtest.csv", index=False)
    (output_dir / "served_payload_backtest.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    rows = ["# Served payload backtest", "", "Historical replay uses features strictly before each match.", ""]
    rows.extend(f"- **{key}:** {value}" for key, value in summary.items())
    (output_dir / "served_payload_backtest.md").write_text("\n".join(rows) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Backtest the served v4.1 payload as-of each match.")
    parser.add_argument("--min-date")
    parser.add_argument("--max-date")
    parser.add_argument("--sample-size", type=int, default=100)
    parser.add_argument("--full", action="store_true", help="Evaluate every match in the selected date range.")
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()
    matches = pd.read_csv(FEATURE_STORE, low_memory=False)
    predictions, summary = run_served_payload_backtest(
        matches,
        min_date=args.min_date,
        max_date=args.max_date,
        sample_size=None if args.full else args.sample_size,
    )
    output = args.output_dir if args.output_dir.is_absolute() else PROJECT_ROOT / args.output_dir
    write_outputs(predictions, summary, output)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


def _as_bool(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    text = str(value).strip().casefold()
    if text in {"true", "1", "yes"}:
        return True
    if text in {"false", "0", "no"}:
        return False
    return default


if __name__ == "__main__":
    raise SystemExit(main())
