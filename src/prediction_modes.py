"""Canonical prediction/simulation modes and model-version defaults."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum

import pandas as pd


class PredictionMode(str, Enum):
    PRE_TOURNAMENT_FROZEN = "pre_tournament_frozen"
    REMAINING_CONDITIONAL = "remaining_conditional"
    PRE_MATCH = "pre_match"
    HISTORICAL_REPLAY_ASOF = "historical_replay_asof"


class SimulationMode(str, Enum):
    PRE_TOURNAMENT_FROZEN = "pre_tournament_frozen"
    REMAINING_CONDITIONAL = "remaining_conditional"
    PRE_MATCH = "pre_match"
    HISTORICAL_REPLAY_ASOF = "historical_replay_asof"


CANONICAL_MATCH_1X2_MODEL_VERSION = "v4_1_weighted_softmax_elo_form"
CANONICAL_SCORELINE_MODEL_VERSION = "p3h_2026_06_29"
CANONICAL_POISSON_BASELINE_MODEL_VERSION = "ensemble_v3_1"
CANONICAL_GOAL_MODEL_VERSION = CANONICAL_SCORELINE_MODEL_VERSION
CANONICAL_TOURNAMENT_MODEL_VERSION = CANONICAL_MATCH_1X2_MODEL_VERSION
CANONICAL_TOURNAMENT_SIMULATION_MODE = SimulationMode.REMAINING_CONDITIONAL
TOURNAMENT_ENGINE_VERSION = "hybrid_v4_1_p2f_p3h_fast_v1"
MATCH_DISTRIBUTION_VERSION = "match_distribution_v1"
WC2026_TOURNAMENT_START = pd.Timestamp("2026-06-11")


def parse_prediction_mode(value: str | PredictionMode | None) -> PredictionMode:
    if isinstance(value, PredictionMode):
        return value
    try:
        return PredictionMode(value or PredictionMode.PRE_MATCH.value)
    except ValueError as exc:
        supported = ", ".join(mode.value for mode in PredictionMode)
        raise ValueError(f"Unsupported prediction_mode: {value}. Supported: {supported}.") from exc


def parse_simulation_mode(value: str | SimulationMode | None) -> SimulationMode:
    if isinstance(value, SimulationMode):
        return value
    try:
        return SimulationMode(value or CANONICAL_TOURNAMENT_SIMULATION_MODE.value)
    except ValueError as exc:
        supported = ", ".join(mode.value for mode in SimulationMode)
        raise ValueError(f"Unsupported simulation_mode: {value}. Supported: {supported}.") from exc


def resolve_as_of(
    mode: str | PredictionMode,
    as_of: str | datetime | pd.Timestamp | None,
) -> pd.Timestamp:
    """Resolve a timezone-naive cutoff; all feature events must be strictly older."""
    resolved_mode = parse_prediction_mode(mode)
    if resolved_mode == PredictionMode.PRE_TOURNAMENT_FROZEN:
        requested = _timestamp(as_of) if as_of is not None else WC2026_TOURNAMENT_START
        return min(requested, WC2026_TOURNAMENT_START)
    if resolved_mode == PredictionMode.HISTORICAL_REPLAY_ASOF and as_of is None:
        raise ValueError("historical_replay_asof requires forecast_date/as_of.")
    if as_of is not None:
        return _timestamp(as_of)
    return _timestamp(datetime.now(timezone.utc))


def prediction_mode_for_simulation(mode: str | SimulationMode) -> PredictionMode:
    resolved = parse_simulation_mode(mode)
    return PredictionMode(resolved.value)


def validate_tournament_mode(mode: str | SimulationMode) -> SimulationMode:
    resolved = parse_simulation_mode(mode)
    allowed = {
        SimulationMode.PRE_TOURNAMENT_FROZEN,
        SimulationMode.REMAINING_CONDITIONAL,
    }
    if resolved not in allowed:
        raise ValueError(
            "Tournament simulation_mode must be pre_tournament_frozen or remaining_conditional."
        )
    return resolved


def _timestamp(value: str | datetime | pd.Timestamp) -> pd.Timestamp:
    timestamp = pd.Timestamp(value)
    if timestamp.tzinfo is not None:
        timestamp = timestamp.tz_convert("UTC").tz_localize(None)
    return timestamp
