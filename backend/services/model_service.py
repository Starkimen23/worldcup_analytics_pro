"""Model loading and lightweight service factories."""

from __future__ import annotations

from functools import lru_cache

import pandas as pd

from src.config import DEFAULT_ENCODING
from src.models.poisson import PoissonGoalModel
from src.paths import SCENARIOS_DATA_DIR
from src.ratings import RATINGS_DATA_DIR
from src.simulation.match_simulator import MonteCarloMatchSimulator
from src.simulation.world_cup_2026 import WorldCup2026Simulator
from src.simulation.world_cup_2026_official import OfficialWorldCup2026Simulator
from src.prediction_modes import (
    CANONICAL_POISSON_BASELINE_MODEL_VERSION,
    PredictionMode,
    parse_prediction_mode,
)

BASELINE_MODEL_VERSION = "baseline_v1"
FIFA_WEIGHTED_MODEL_VERSION = "fifa_weighted_v2"
ENSEMBLE_MODEL_VERSION = "ensemble_v3"
ENSEMBLE_V31_MODEL_VERSION = "ensemble_v3_1"
DEFAULT_MODEL_VERSION = CANONICAL_POISSON_BASELINE_MODEL_VERSION
SUPPORTED_MODEL_VERSIONS = {BASELINE_MODEL_VERSION, FIFA_WEIGHTED_MODEL_VERSION, ENSEMBLE_MODEL_VERSION, ENSEMBLE_V31_MODEL_VERSION}

BASELINE_POISSON_PARAMETERS = {
    "baseline_goals": 1.20,
    "attack_weight": 0.60,
    "defense_weight": 0.40,
    "rating_weight": 0.20,
    "min_expected_goals": 0.25,
    "max_expected_goals": 3.25,
    "min_rating_adjustment": 0.75,
    "max_rating_adjustment": 1.25,
}

FIFA_WEIGHTED_POISSON_PARAMETERS = {
    "baseline_goals": 1.25,
    "attack_weight": 0.35,
    "defense_weight": 0.25,
    "rating_weight": 0.95,
    "min_expected_goals": 0.25,
    "max_expected_goals": 3.25,
    "min_rating_adjustment": 0.65,
    "max_rating_adjustment": 1.35,
}

ENSEMBLE_POISSON_PARAMETERS = {
    "baseline_goals": 1.28,
    "attack_weight": 0.35,
    "defense_weight": 0.25,
    "rating_weight": 1.05,
    "min_expected_goals": 0.25,
    "max_expected_goals": 3.25,
    "min_rating_adjustment": 0.62,
    "max_rating_adjustment": 1.38,
}


@lru_cache(maxsize=1)
def load_team_model_ratings() -> pd.DataFrame:
    """Load model-ready ratings from the processed ratings layer."""
    ratings_path = _preferred_ratings_path()
    if not ratings_path.exists():
        raise FileNotFoundError(
            "team_model_ratings.csv not found. Run scripts/build_model_team_ratings.py first."
        )

    return pd.read_csv(ratings_path, encoding=DEFAULT_ENCODING)


def get_available_model_versions() -> list[str]:
    """Return supported model versions available from local rating artifacts."""
    versions = [BASELINE_MODEL_VERSION]
    if (RATINGS_DATA_DIR / "team_model_ratings_v2.csv").exists():
        versions.append(FIFA_WEIGHTED_MODEL_VERSION)
    if (RATINGS_DATA_DIR / "team_model_ratings_v3.csv").exists():
        versions.append(ENSEMBLE_MODEL_VERSION)
    if (RATINGS_DATA_DIR / "team_model_ratings_v31.csv").exists():
        versions.append(ENSEMBLE_V31_MODEL_VERSION)
    return versions


def get_model_calibration_profile(model_version: str) -> dict[str, float]:
    """Return Poisson calibration parameters for a model version."""
    resolved_version = _normalize_model_version(model_version)
    if resolved_version in {ENSEMBLE_MODEL_VERSION, ENSEMBLE_V31_MODEL_VERSION}:
        return ENSEMBLE_POISSON_PARAMETERS.copy()
    if resolved_version == FIFA_WEIGHTED_MODEL_VERSION:
        return FIFA_WEIGHTED_POISSON_PARAMETERS.copy()
    return BASELINE_POISSON_PARAMETERS.copy()


@lru_cache(maxsize=4)
def get_poisson_model(model_version: str = DEFAULT_MODEL_VERSION) -> PoissonGoalModel:
    """Return a cached PoissonGoalModel fitted from model-ready ratings."""
    resolved_version = _normalize_model_version(model_version)
    ratings = load_team_model_ratings()
    return _build_poisson_model(ratings, resolved_version)


def get_poisson_model_for_mode(
    model_version: str = DEFAULT_MODEL_VERSION,
    prediction_mode: str = PredictionMode.PRE_MATCH.value,
) -> PoissonGoalModel:
    """Return a mode-aware model; frozen mode removes WC2026 live adjustments."""
    resolved_version = _normalize_model_version(model_version)
    mode = parse_prediction_mode(prediction_mode)
    if mode != PredictionMode.PRE_TOURNAMENT_FROZEN:
        return get_poisson_model(resolved_version)
    ratings = load_team_model_ratings().copy()
    if "model_score_v31_pre_wc2026_live" in ratings.columns:
        ratings["model_score_v31"] = pd.to_numeric(
            ratings["model_score_v31_pre_wc2026_live"], errors="coerce"
        ).combine_first(pd.to_numeric(ratings.get("model_score_v31"), errors="coerce"))
    for column in ("wc2026_live_adjustment", "wc2026_live_matches", "wc2026_live_points", "wc2026_live_goal_difference"):
        if column in ratings.columns:
            ratings[column] = 0
    return _build_poisson_model(ratings, resolved_version)


def _build_poisson_model(ratings: pd.DataFrame, resolved_version: str) -> PoissonGoalModel:
    if resolved_version == ENSEMBLE_V31_MODEL_VERSION and "model_score_v31" in ratings.columns:
        return PoissonGoalModel(
            **ENSEMBLE_POISSON_PARAMETERS,
            rating_column="model_score_v31",
            fallback_rating_columns=["model_score_v3", "model_score_v2", "ranking_score", "adjusted_power_rating"],
            model_version=ENSEMBLE_V31_MODEL_VERSION,
        ).fit(ratings)
    if resolved_version == ENSEMBLE_MODEL_VERSION and "model_score_v3" in ratings.columns:
        return PoissonGoalModel(
            **ENSEMBLE_POISSON_PARAMETERS,
            rating_column="model_score_v3",
            fallback_rating_columns=["model_score_v2", "ranking_score", "adjusted_power_rating"],
            model_version=ENSEMBLE_MODEL_VERSION,
        ).fit(ratings)
    if resolved_version == FIFA_WEIGHTED_MODEL_VERSION and "model_score_v2" in ratings.columns:
        return PoissonGoalModel(
            **FIFA_WEIGHTED_POISSON_PARAMETERS,
            rating_column="model_score_v2",
            fallback_rating_columns=["ranking_score", "adjusted_power_rating"],
            model_version=FIFA_WEIGHTED_MODEL_VERSION,
        ).fit(ratings)

    model = PoissonGoalModel(
        **BASELINE_POISSON_PARAMETERS,
        rating_column="ranking_score",
        fallback_rating_columns=["adjusted_power_rating"],
        model_version=BASELINE_MODEL_VERSION,
    ).fit(ratings)
    if resolved_version == FIFA_WEIGHTED_MODEL_VERSION:
        model.model_version_warning = (
            "fifa_weighted_v2 requested but team_model_ratings_v2.csv is unavailable; "
            "using baseline_v1 ratings."
        )
    if resolved_version in {ENSEMBLE_MODEL_VERSION, ENSEMBLE_V31_MODEL_VERSION}:
        model.model_version_warning = (
            f"{resolved_version} requested but compatible ratings are unavailable; "
            "using baseline_v1 ratings."
        )
    return model


@lru_cache(maxsize=32)
def get_match_simulator(
    n_simulations: int = 10000,
    random_seed: int = 42,
    model_version: str = DEFAULT_MODEL_VERSION,
) -> MonteCarloMatchSimulator:
    """Return a cached match simulator for deterministic match-level simulation."""
    return MonteCarloMatchSimulator(
        get_poisson_model(model_version),
        n_simulations=n_simulations,
        random_seed=random_seed,
    )


def get_world_cup_2026_simulator(
    n_match_simulations: int = 500,
    random_seed: int = 42,
    model_version: str = DEFAULT_MODEL_VERSION,
) -> WorldCup2026Simulator:
    """Return a fresh tournament simulator to keep seeded runs reproducible."""
    match_simulator = MonteCarloMatchSimulator(
        get_poisson_model(model_version),
        n_simulations=n_match_simulations,
        random_seed=random_seed,
    )
    return WorldCup2026Simulator(match_simulator, random_seed=random_seed)


def get_official_world_cup_2026_simulator(
    n_match_simulations: int = 500,
    random_seed: int = 42,
    model_version: str = ENSEMBLE_V31_MODEL_VERSION,
) -> OfficialWorldCup2026Simulator:
    """Return a fresh official group simulator."""
    match_simulator = MonteCarloMatchSimulator(
        get_poisson_model(model_version),
        n_simulations=n_match_simulations,
        random_seed=random_seed,
    )
    return OfficialWorldCup2026Simulator(match_simulator, random_seed=random_seed)


def load_world_cup_2026_sample_teams() -> pd.DataFrame:
    """Load the synthetic sample 48-team World Cup 2026 scenario."""
    scenario_path = SCENARIOS_DATA_DIR / "sample_world_cup_2026_48_teams.csv"
    if not scenario_path.exists():
        raise FileNotFoundError(f"Scenario file not found: {scenario_path}")

    return pd.read_csv(scenario_path, encoding=DEFAULT_ENCODING)


def _preferred_ratings_path():
    v31_path = RATINGS_DATA_DIR / "team_model_ratings_v31.csv"
    v3_path = RATINGS_DATA_DIR / "team_model_ratings_v3.csv"
    v2_path = RATINGS_DATA_DIR / "team_model_ratings_v2.csv"
    with_fifa_path = RATINGS_DATA_DIR / "team_model_ratings_with_fifa.csv"
    default_path = RATINGS_DATA_DIR / "team_model_ratings.csv"
    if v31_path.exists():
        return v31_path
    if v3_path.exists():
        return v3_path
    if v2_path.exists():
        return v2_path
    if with_fifa_path.exists():
        return with_fifa_path
    return default_path


def _normalize_model_version(model_version: str | None) -> str:
    version = model_version or DEFAULT_MODEL_VERSION
    if version not in SUPPORTED_MODEL_VERSIONS:
        raise ValueError(
            f"Unsupported model_version: {version}. "
            f"Supported versions: {', '.join(sorted(SUPPORTED_MODEL_VERSIONS))}."
        )
    return version
