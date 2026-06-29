"""Simulation request schemas."""

from pydantic import BaseModel

from src.prediction_modes import (
    CANONICAL_POISSON_BASELINE_MODEL_VERSION,
    CANONICAL_SCORELINE_MODEL_VERSION,
    CANONICAL_TOURNAMENT_MODEL_VERSION,
    CANONICAL_TOURNAMENT_SIMULATION_MODE,
    SimulationMode,
)


class MatchSimulationRequest(BaseModel):
    team_a: str
    team_b: str
    n_simulations: int = 10000
    random_seed: int = 42
    model_version: str = CANONICAL_SCORELINE_MODEL_VERSION
    performance_backend: str = "auto"


class WorldCup2026SimulationRequest(BaseModel):
    n_tournaments: int = 100
    n_match_simulations: int = 500
    random_seed: int = 42
    model_version: str = CANONICAL_POISSON_BASELINE_MODEL_VERSION


class WorldCup2026OfficialSimulationRequest(BaseModel):
    n_tournaments: int = 1000
    n_match_simulations: int = 1000
    random_seed: int = 42
    model_version: str = CANONICAL_TOURNAMENT_MODEL_VERSION
    performance_backend: str = "auto"
    batch_size: int = 500
    sampling_mode: str = "monte_carlo"
    calibration_mode: str = "fifa_strict"
    engine: str = "fast"
    max_goals: int = 10
    simulation_mode: SimulationMode = CANONICAL_TOURNAMENT_SIMULATION_MODE
    as_of: str | None = None


class WorldCup2026OfficialOnceRequest(BaseModel):
    random_seed: int = 42
    model_version: str = CANONICAL_TOURNAMENT_MODEL_VERSION
    sampling_mode: str = "monte_carlo"
    calibration_mode: str = "fifa_strict"
    max_goals: int = 10
    simulation_mode: SimulationMode = CANONICAL_TOURNAMENT_SIMULATION_MODE
    as_of: str | None = None


class WorldCup2026ScenarioTeam(BaseModel):
    tournament_id: str
    tournament_name: str
    group_name: str
    team_name: str
    seed: int


class WorldCup2026CustomSimulationRequest(BaseModel):
    teams: list[WorldCup2026ScenarioTeam]
    n_tournaments: int = 100
    n_match_simulations: int = 500
    random_seed: int = 42
    model_version: str = CANONICAL_POISSON_BASELINE_MODEL_VERSION
