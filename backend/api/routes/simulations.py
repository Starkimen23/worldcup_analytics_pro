"""Simulation routes."""

import os

from fastapi import APIRouter, Depends, HTTPException

from backend.schemas.simulations import (
    MatchSimulationRequest,
    WorldCup2026CustomSimulationRequest,
    WorldCup2026OfficialOnceRequest,
    WorldCup2026OfficialSimulationRequest,
    WorldCup2026SimulationRequest,
)
from backend.services.simulation_service import (
    simulate_match,
    simulate_world_cup_2026_custom,
    simulate_world_cup_2026_official,
    simulate_world_cup_2026_official_once,
    simulate_world_cup_2026_sample,
)
from backend.auth.dependencies import require_beta_user
from backend.auth.plans import require_feature

router = APIRouter(tags=["simulations"])

PUBLIC_SIMULATION_LIMIT_MESSAGE = (
    "La simulación pública está optimizada en modo rápido para proteger el rendimiento del servidor."
)
HARD_MONTE_CARLO_LIMIT = 10000
PUBLIC_MAX_OFFICIAL_TOURNAMENTS = min(int(os.getenv("PUBLIC_MAX_OFFICIAL_TOURNAMENTS", "1000")), HARD_MONTE_CARLO_LIMIT)
PUBLIC_MAX_OFFICIAL_MATCH_SIMULATIONS = min(
    int(os.getenv("PUBLIC_MAX_OFFICIAL_MATCH_SIMULATIONS", "1000")),
    HARD_MONTE_CARLO_LIMIT,
)
PUBLIC_MAX_OFFICIAL_BATCH_SIZE = int(os.getenv("PUBLIC_MAX_OFFICIAL_BATCH_SIZE", "500"))
PUBLIC_MAX_OFFICIAL_GOALS = int(os.getenv("PUBLIC_MAX_OFFICIAL_GOALS", "10"))


@router.post("/simulate/match")
def simulate_match_route(
    request: MatchSimulationRequest,
    user: dict = Depends(require_beta_user),
    plan: None = Depends(require_feature("match_center")),
) -> dict:
    """Simulate one match with Monte Carlo."""
    try:
        return simulate_match(
            request.team_a,
            request.team_b,
            n_simulations=request.n_simulations,
            random_seed=request.random_seed,
            model_version=request.model_version,
            performance_backend=request.performance_backend,
        )
    except ValueError as error:
        status_code = 404 if "Team not found" in str(error) else 400
        raise HTTPException(status_code=status_code, detail=str(error)) from error


@router.post("/simulate/world-cup-2026/sample")
def simulate_world_cup_2026_sample_route(
    request: WorldCup2026SimulationRequest,
) -> dict:
    """Simulate the sample 48-team World Cup 2026 format scenario."""
    try:
        return simulate_world_cup_2026_sample(
            n_tournaments=request.n_tournaments,
            n_match_simulations=request.n_match_simulations,
            random_seed=request.random_seed,
            model_version=request.model_version,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/simulate/world-cup-2026/custom")
def simulate_world_cup_2026_custom_route(
    request: WorldCup2026CustomSimulationRequest,
    plan: None = Depends(require_feature("scenarios")),
) -> dict:
    """Simulate a caller-provided 48-team World Cup 2026 scenario."""
    try:
        teams = [
            team.model_dump() if hasattr(team, "model_dump") else team.dict()
            for team in request.teams
        ]
        return simulate_world_cup_2026_custom(
            teams=teams,
            n_tournaments=request.n_tournaments,
            n_match_simulations=request.n_match_simulations,
            random_seed=request.random_seed,
            model_version=request.model_version,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/simulate/world-cup-2026/official")
def simulate_world_cup_2026_official_route(
    request: WorldCup2026OfficialSimulationRequest,
    user: dict = Depends(require_beta_user),
    plan: None = Depends(require_feature("simulator_full")),
) -> dict:
    """Simulate official WC2026 groups with detailed group/bracket summary."""
    _enforce_public_official_simulation_limits(request)
    try:
        return simulate_world_cup_2026_official(
            n_tournaments=request.n_tournaments,
            n_match_simulations=request.n_match_simulations,
            random_seed=request.random_seed,
            model_version=request.model_version,
            performance_backend=request.performance_backend,
            batch_size=request.batch_size,
            sampling_mode=request.sampling_mode,
            calibration_mode=request.calibration_mode,
            engine=request.engine,
            max_goals=request.max_goals,
            simulation_mode=request.simulation_mode.value,
            as_of=request.as_of,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/simulate/world-cup-2026/official/once")
def simulate_world_cup_2026_official_once_route(
    request: WorldCup2026OfficialOnceRequest,
    user: dict = Depends(require_beta_user),
    plan: None = Depends(require_feature("simulator_full")),
) -> dict:
    """Simulate one complete official WC2026 tournament."""
    try:
        return simulate_world_cup_2026_official_once(
            random_seed=request.random_seed,
            model_version=request.model_version,
            sampling_mode=request.sampling_mode,
            calibration_mode=request.calibration_mode,
            max_goals=request.max_goals,
            simulation_mode=request.simulation_mode.value,
            as_of=request.as_of,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


def _enforce_public_official_simulation_limits(request: WorldCup2026OfficialSimulationRequest) -> None:
    violations = [
        request.engine != "fast",
        request.performance_backend not in {"auto", "cpu"},
        request.n_tournaments > PUBLIC_MAX_OFFICIAL_TOURNAMENTS,
        request.n_match_simulations > PUBLIC_MAX_OFFICIAL_MATCH_SIMULATIONS,
        request.batch_size > PUBLIC_MAX_OFFICIAL_BATCH_SIZE,
        request.max_goals > PUBLIC_MAX_OFFICIAL_GOALS,
    ]
    if any(violations):
        raise HTTPException(status_code=400, detail=PUBLIC_SIMULATION_LIMIT_MESSAGE)
