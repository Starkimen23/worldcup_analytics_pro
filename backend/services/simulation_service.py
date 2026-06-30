"""Prediction and simulation service functions."""

from __future__ import annotations

import os
import time
from typing import Any

import numpy as np
import pandas as pd

from backend.services.model_service import (
    get_official_world_cup_2026_simulator,
    get_match_simulator,
    get_poisson_model,
    get_world_cup_2026_simulator,
    load_world_cup_2026_sample_teams,
)
from src.enrichment_features.team_enrichment_features import load_team_enrichment_features, normalized_team_key
from src.simulation.wc2026_bracket import load_bracket_slots, validate_bracket_slots
from src.simulation.gpu_poisson import detect_gpu_backend
from src.simulation.world_cup_2026_fast import simulate_official_world_cup_monte_carlo_fast
from src.simulation.world_cup_2026_fast import simulate_official_world_cup_once_fast
from src.simulation.wc2026_group_stage import generate_group_matches
from src.wc2026_official_data import load_official_groups
from src.scenario_builder import normalize_scenario_df, validate_scenario_format
from backend.services.v4_prediction_service import SUPPORTED_V4_MODEL_VERSIONS, V4_MODEL_VERSION
from backend.services.prediction_pipeline import build_match_prediction_payload
from backend.services.p3h_goal_service import P3H_MODEL_VERSION, predict_p3h_goal_distribution
from src.prediction_modes import (
    CANONICAL_GOAL_MODEL_VERSION,
    CANONICAL_POISSON_BASELINE_MODEL_VERSION,
    CANONICAL_SCORELINE_MODEL_VERSION,
    CANONICAL_TOURNAMENT_MODEL_VERSION,
    CANONICAL_TOURNAMENT_SIMULATION_MODE,
    PredictionMode,
    SimulationMode,
    TOURNAMENT_ENGINE_VERSION,
    validate_tournament_mode,
)

HARD_MONTE_CARLO_LIMIT = 10000
MAX_MATCH_SIMULATIONS = min(int(os.getenv("MAX_API_MATCH_SIMULATIONS", str(HARD_MONTE_CARLO_LIMIT))), HARD_MONTE_CARLO_LIMIT)
MAX_TOURNAMENTS = min(int(os.getenv("MAX_API_TOURNAMENTS", "1000")), HARD_MONTE_CARLO_LIMIT)
MAX_OFFICIAL_TOURNAMENTS = min(int(os.getenv("MAX_API_OFFICIAL_TOURNAMENTS", str(HARD_MONTE_CARLO_LIMIT))), HARD_MONTE_CARLO_LIMIT)
DEFAULT_OFFICIAL_BATCH_SIZE = int(os.getenv("DEFAULT_OFFICIAL_BATCH_SIZE", "500"))
VALID_PERFORMANCE_BACKENDS = {"auto", "cpu", "gpu"}
VALID_SIMULATION_ENGINES = {"fast", "legacy"}
VALID_SAMPLING_MODES = {"monte_carlo", "most_likely", "favorite", "expected_score"}
VALID_CALIBRATION_MODES = {"balanced", "fifa_strict", "favorite_path"}


def predict_match(
    team_a: str,
    team_b: str,
    model_version: str = V4_MODEL_VERSION,
    prediction_mode: str = PredictionMode.PRE_MATCH.value,
    as_of: str | None = None,
    live_overlay_enabled: bool | None = None,
) -> dict:
    """Return single-match prediction.

    v4 supplies calibrated 1X2 probabilities.
    P3H supplies score matrix, expected goals and heatmap.
    """
    if model_version in SUPPORTED_V4_MODEL_VERSIONS:
        payload = build_match_prediction_payload(
            team_a,
            team_b,
            model_version=model_version,
            prediction_mode=prediction_mode,
            as_of=as_of,
            neutral=True,
            match_importance="major_tournament",
            live_overlay_enabled=live_overlay_enabled,
        )
        return _augment_match_payload(payload)

    return _augment_match_payload(get_poisson_model(model_version).predict(team_a, team_b))


def simulate_match(
    team_a: str,
    team_b: str,
    n_simulations: int = 10000,
    random_seed: int = 42,
    model_version: str = CANONICAL_SCORELINE_MODEL_VERSION,
    performance_backend: str = "auto",
) -> dict:
    """Run a Monte Carlo match simulation and return only the summary."""
    if n_simulations < 1:
        raise ValueError("n_simulations must be at least 1.")
    if n_simulations > MAX_MATCH_SIMULATIONS:
        raise ValueError(f"n_simulations cannot exceed {MAX_MATCH_SIMULATIONS}.")
    _validate_performance_backend(performance_backend)

    start = time.perf_counter()
    if model_version == P3H_MODEL_VERSION:
        summary = _simulate_match_p3h(
            team_a,
            team_b,
            n_simulations=n_simulations,
            random_seed=random_seed,
        )
    else:
        simulator = get_match_simulator(
            n_simulations=n_simulations,
            random_seed=random_seed,
            model_version=model_version,
        )
        summary = simulator.run(team_a, team_b)["summary"]
        summary["expected_goals_team_a"] = summary.get("expected_goals_team_a_model")
        summary["expected_goals_team_b"] = summary.get("expected_goals_team_b_model")
    if summary.get("expected_goals_team_a") is not None and summary.get("expected_goals_team_b") is not None:
        summary["total_expected_goals"] = round(
            float(summary["expected_goals_team_a"]) + float(summary["expected_goals_team_b"]),
            4,
        )
    runtime = detect_gpu_backend()
    summary["runtime_stats"] = {
        "performance_backend_requested": performance_backend,
        "performance_backend_used": _resolve_match_backend(performance_backend, runtime, n_simulations),
        "gpu_available": runtime["gpu_available"],
        "gpu_name": runtime.get("gpu_name"),
        "cuda_available": runtime["cuda_available"],
        "n_simulations": n_simulations,
        "elapsed_seconds": round(time.perf_counter() - start, 4),
    }
    return _augment_match_payload(summary)


def simulate_world_cup_2026_sample(
    n_tournaments: int = 100,
    n_match_simulations: int = 500,
    random_seed: int = 42,
    model_version: str = CANONICAL_POISSON_BASELINE_MODEL_VERSION,
) -> dict:
    """Run the synthetic sample World Cup 2026 format simulation."""
    _validate_world_cup_simulation_limits(n_tournaments, n_match_simulations)

    teams = load_world_cup_2026_sample_teams()
    return _simulate_world_cup_2026_teams(
        teams,
        n_tournaments=n_tournaments,
        n_match_simulations=n_match_simulations,
        random_seed=random_seed,
        model_version=model_version,
    )


def simulate_world_cup_2026_custom(
    teams: list[dict],
    n_tournaments: int = 100,
    n_match_simulations: int = 500,
    random_seed: int = 42,
    model_version: str = CANONICAL_POISSON_BASELINE_MODEL_VERSION,
) -> dict:
    """Run the World Cup 2026 format simulation for caller-provided teams."""
    _validate_world_cup_simulation_limits(n_tournaments, n_match_simulations)
    teams_df = normalize_scenario_df(pd.DataFrame(teams))
    validation = validate_scenario_format(teams_df)
    if not validation["is_valid"]:
        raise ValueError(
            "Invalid custom scenario: " + "; ".join(validation["errors"])
        )

    summary = _simulate_world_cup_2026_teams(
        teams_df,
        n_tournaments=n_tournaments,
        n_match_simulations=n_match_simulations,
        random_seed=random_seed,
        model_version=model_version,
    )
    summary["scenario_validation"] = validation
    return summary


def simulate_world_cup_2026_official(
    n_tournaments: int = 1000,
    n_match_simulations: int = 1000,
    random_seed: int = 42,
    model_version: str = CANONICAL_TOURNAMENT_MODEL_VERSION,
    performance_backend: str = "auto",
    batch_size: int = DEFAULT_OFFICIAL_BATCH_SIZE,
    sampling_mode: str = "monte_carlo",
    calibration_mode: str = "fifa_strict",
    engine: str = "fast",
    max_goals: int = 10,
    simulation_mode: str = CANONICAL_TOURNAMENT_SIMULATION_MODE.value,
    as_of: str | None = None,
) -> dict:
    """Run official WC2026 group simulation with detailed output."""
    _validate_performance_backend(performance_backend)
    _validate_simulation_engine(engine)
    _validate_sampling_mode(sampling_mode)
    _validate_calibration_mode(calibration_mode)
    _validate_batch_size(batch_size)
    resolved_simulation_mode = validate_tournament_mode(simulation_mode)
    _validate_world_cup_simulation_limits(
        n_tournaments,
        n_match_simulations,
        max_tournaments=MAX_OFFICIAL_TOURNAMENTS,
    )
    if max_goals < 3 or max_goals > 15:
        raise ValueError("max_goals must be between 3 and 15.")
    if engine == "fast":
        requested_model_version = model_version
        poisson_model_version = (
            CANONICAL_POISSON_BASELINE_MODEL_VERSION
            if requested_model_version in SUPPORTED_V4_MODEL_VERSIONS
            else requested_model_version
        )
        model = get_poisson_model(poisson_model_version)
        scoreline_model_version = (
            CANONICAL_GOAL_MODEL_VERSION
            if requested_model_version in SUPPORTED_V4_MODEL_VERSIONS
            else model.model_version
        )
        summary = simulate_official_world_cup_monte_carlo_fast(
            n_tournaments=n_tournaments,
            model_version=requested_model_version,
            random_seed=random_seed,
            sampling_mode=sampling_mode,
            calibration_mode=calibration_mode,
            batch_size=batch_size,
            max_goals=max_goals,
            simulation_mode=resolved_simulation_mode.value,
            as_of=as_of,
        )
        summary["model_version"] = requested_model_version
        summary["1x2_model_version"] = requested_model_version if requested_model_version in SUPPORTED_V4_MODEL_VERSIONS else None
        summary["scoreline_model_version"] = scoreline_model_version
        summary["goal_model_version"] = scoreline_model_version if requested_model_version in SUPPORTED_V4_MODEL_VERSIONS else None
        summary["tournament_engine_version"] = TOURNAMENT_ENGINE_VERSION
        summary["simulation_mode"] = resolved_simulation_mode.value
        summary["poisson_scoreline_fallback_model"] = model.model_version
        summary["base_poisson_model_version"] = model.model_version
        summary["scoreline_matrix_source"] = (
            "p3h_stabilized_lambda_model_reweighted_to_v4_1x2"
            if requested_model_version in SUPPORTED_V4_MODEL_VERSIONS
            else f"poisson_{model.model_version}"
        )
        summary["rating_column_used"] = model.rating_column or "ranking_score"
        summary["engine"] = "fast"
        summary["calibration_mode"] = calibration_mode
        summary["n_match_simulations"] = n_match_simulations
        summary["runtime_stats"]["engine"] = (
            "fast_vectorized_p3h_probability_cache"
            if requested_model_version in SUPPORTED_V4_MODEL_VERSIONS
            else "fast_vectorized_probability_cache"
        )
        summary["runtime_stats"]["performance_backend_requested"] = performance_backend
        summary["runtime_stats"]["performance_backend_used"] = "analytical_probability_cache"
        summary["runtime_stats"]["n_match_simulations_requested"] = n_match_simulations
        return summary

    if model_version in SUPPORTED_V4_MODEL_VERSIONS:
        raise ValueError(
            "The legacy engine only accepts Poisson model versions. "
            "Use engine='fast' for the canonical v4.1 tournament model."
        )

    simulator = get_official_world_cup_2026_simulator(
        n_match_simulations=n_match_simulations,
        random_seed=random_seed,
        model_version=model_version,
    )
    _, summary = simulator.simulate_tournament_many(
        n_tournaments=n_tournaments,
        n_match_simulations=n_match_simulations,
        batch_size=batch_size,
        performance_backend=performance_backend,
    )
    summary["model_version"] = simulator.match_simulator.poisson_model.model_version
    summary["rating_column_used"] = simulator.match_simulator.poisson_model.rating_column or "ranking_score"
    summary["engine"] = "legacy"
    summary["calibration_mode"] = calibration_mode
    return summary


def get_world_cup_2026_group_matches() -> list[dict]:
    """Return the 72 official group-stage fixtures before simulation."""
    matches = generate_group_matches(load_official_groups())
    return _records(matches)


def get_world_cup_2026_bracket_slots() -> dict:
    """Return local configurable bracket slot structure."""
    bracket = load_bracket_slots()
    return {
        "bracket_slots": _records(bracket),
        "validation": validate_bracket_slots(bracket),
        "disclaimer": "Bracket slot config is loaded from local CSV and may use documented approximation for third-place mapping.",
    }


def simulate_world_cup_2026_official_once(
    random_seed: int = 42,
    model_version: str = CANONICAL_TOURNAMENT_MODEL_VERSION,
    sampling_mode: str = "monte_carlo",
    calibration_mode: str = "fifa_strict",
    max_goals: int = 10,
    simulation_mode: str = CANONICAL_TOURNAMENT_SIMULATION_MODE.value,
    as_of: str | None = None,
) -> dict:
    """Run one complete official WC2026 tournament and return full breakdown."""
    _validate_sampling_mode(sampling_mode)
    _validate_calibration_mode(calibration_mode)
    resolved_simulation_mode = validate_tournament_mode(simulation_mode)
    if max_goals < 3 or max_goals > 15:
        raise ValueError("max_goals must be between 3 and 15.")
    result = simulate_official_world_cup_once_fast(
        random_seed=random_seed,
        model_version=model_version,
        sampling_mode=sampling_mode,
        calibration_mode=calibration_mode,
        max_goals=max_goals,
        simulation_mode=resolved_simulation_mode.value,
        as_of=as_of,
    )
    return {
        "model_version": result["model_version"],
        "1x2_model_version": result.get("1x2_model_version"),
        "scoreline_model_version": result.get("scoreline_model_version"),
        "goal_model_version": result.get("goal_model_version"),
        "base_poisson_model_version": result.get("base_poisson_model_version"),
        "tournament_engine_version": TOURNAMENT_ENGINE_VERSION,
        "simulation_mode": resolved_simulation_mode.value,
        "as_of": result.get("as_of"),
        "rating_column_used": result["rating_column_used"],
        "sampling_mode": result["sampling_mode"],
        "effective_sampling_mode": result["effective_sampling_mode"],
        "calibration_mode": result["calibration_mode"],
        "group_matches": result["group_matches"],
        "group_standings": result["group_standings"],
        "third_place_table": result["third_place_table"],
        "qualified_teams": result["qualified_teams"],
        "eliminated_teams": result["eliminated_teams"],
        "round_of_32": result["round_of_32"],
        "round_of_16": result["round_of_16"],
        "quarterfinals": result["quarterfinals"],
        "semifinals": result["semifinals"],
        "final": result["final"],
        "champion": result["champion"],
        "runner_up": result["runner_up"],
        "champion_path": result["champion_path"],
        "tournament_summary": result["tournament_summary"],
        "disclaimer": "Simulacion unica probabilistica; no garantiza resultados deportivos.",
    }


def _validate_world_cup_simulation_limits(
    n_tournaments: int,
    n_match_simulations: int,
    max_tournaments: int = MAX_TOURNAMENTS,
) -> None:
    if n_tournaments < 1:
        raise ValueError("n_tournaments must be at least 1.")
    if n_tournaments > max_tournaments:
        if max_tournaments == MAX_OFFICIAL_TOURNAMENTS:
            raise ValueError(
                f"El limite local actual es {HARD_MONTE_CARLO_LIMIT:,} torneos Monte Carlo. Reduce el valor o ejecuta un benchmark dedicado."
            )
        raise ValueError(f"n_tournaments cannot exceed {max_tournaments}.")
    if n_match_simulations < 1:
        raise ValueError("n_match_simulations must be at least 1.")
    if n_match_simulations > MAX_MATCH_SIMULATIONS:
        raise ValueError(
            f"n_match_simulations cannot exceed {MAX_MATCH_SIMULATIONS}."
        )


def _validate_performance_backend(performance_backend: str) -> None:
    if performance_backend not in VALID_PERFORMANCE_BACKENDS:
        raise ValueError(
            "performance_backend must be one of: auto, cpu, gpu."
        )


def _validate_simulation_engine(engine: str) -> None:
    if engine not in VALID_SIMULATION_ENGINES:
        raise ValueError("engine must be one of: fast, legacy.")


def _validate_sampling_mode(sampling_mode: str) -> None:
    if sampling_mode not in VALID_SAMPLING_MODES:
        raise ValueError(
            "sampling_mode must be one of: monte_carlo, most_likely, favorite, expected_score."
        )


def _validate_calibration_mode(calibration_mode: str) -> None:
    if calibration_mode not in VALID_CALIBRATION_MODES:
        raise ValueError(
            "calibration_mode must be one of: balanced, fifa_strict, favorite_path."
        )


def _validate_batch_size(batch_size: int) -> None:
    if batch_size < 1:
        raise ValueError("batch_size must be at least 1.")
    if batch_size > 10000:
        raise ValueError("batch_size cannot exceed 10000.")


def _resolve_match_backend(
    performance_backend: str,
    runtime: dict,
    n_simulations: int,
) -> str:
    if performance_backend == "cpu":
        return "cpu_numpy"
    if performance_backend == "gpu" and runtime["gpu_available"]:
        return runtime["recommended_backend"]
    if performance_backend == "gpu":
        return "cpu_numpy_fallback_gpu_unavailable"
    if n_simulations >= 5000 and runtime["gpu_available"]:
        return runtime["recommended_backend"]
    return "cpu_numpy"


def _simulate_match_p3h(
    team_a: str,
    team_b: str,
    *,
    n_simulations: int,
    random_seed: int,
) -> dict[str, Any]:
    goal = predict_p3h_goal_distribution(
        team_a,
        team_b,
        prediction_mode=PredictionMode.PRE_MATCH.value,
        neutral=True,
        match_importance="major_tournament",
    )
    score_rows = list(goal.get("score_matrix") or [])
    if not score_rows:
        raise ValueError("P3H score matrix is unavailable.")
    probabilities = np.asarray([float(row.get("probability", 0.0) or 0.0) for row in score_rows], dtype=float)
    total_probability = float(probabilities.sum())
    if total_probability <= 0.0:
        raise ValueError("P3H score matrix has no positive probabilities.")
    probabilities = probabilities / total_probability
    scores = np.asarray(
        [
            [int(row.get("team_a_goals", 0)), int(row.get("team_b_goals", 0))]
            for row in score_rows
        ],
        dtype=int,
    )
    rng = np.random.default_rng(random_seed)
    sampled = scores[rng.choice(len(score_rows), size=n_simulations, replace=True, p=probabilities)]
    goals_a = sampled[:, 0]
    goals_b = sampled[:, 1]
    total_goals = goals_a + goals_b
    scoreline_labels = pd.Series([f"{int(a)}-{int(b)}" for a, b in sampled])
    scoreline_counts = scoreline_labels.value_counts().head(10)
    top_scorelines = [
        {
            "scoreline": scoreline,
            "team_a_goals": int(str(scoreline).split("-", maxsplit=1)[0]),
            "team_b_goals": int(str(scoreline).split("-", maxsplit=1)[1]),
            "count": int(count),
            "probability": round(float(count / n_simulations), 4),
        }
        for scoreline, count in scoreline_counts.items()
    ]
    over_under = dict(goal.get("over_under") or {})
    analytical_top_scorelines = list(goal.get("top_scorelines") or [])
    return {
        "team_a": goal["team_a"],
        "team_b": goal["team_b"],
        "n_simulations": n_simulations,
        "expected_goals_team_a_model": goal["expected_goals_team_a"],
        "expected_goals_team_b_model": goal["expected_goals_team_b"],
        "expected_goals_team_a": goal["expected_goals_team_a"],
        "expected_goals_team_b": goal["expected_goals_team_b"],
        "total_expected_goals": goal["total_expected_goals"],
        "avg_goals_team_a_simulated": round(float(goals_a.mean()), 4),
        "avg_goals_team_b_simulated": round(float(goals_b.mean()), 4),
        "avg_total_goals_simulated": round(float(total_goals.mean()), 4),
        "prob_team_a_win": round(float((goals_a > goals_b).mean()), 4),
        "prob_draw": round(float((goals_a == goals_b).mean()), 4),
        "prob_team_b_win": round(float((goals_a < goals_b).mean()), 4),
        "prob_both_teams_score": round(float(((goals_a > 0) & (goals_b > 0)).mean()), 4),
        "simulated_prob_over_1_5": round(float((total_goals > 1.5).mean()), 4),
        "simulated_prob_over_2_5": round(float((total_goals > 2.5).mean()), 4),
        "simulated_prob_over_3_5": round(float((total_goals > 3.5).mean()), 4),
        "simulated_prob_under_2_5": round(float((total_goals < 2.5).mean()), 4),
        "prob_over_1_5": goal.get("prob_over_1_5"),
        "prob_over_2_5": goal.get("prob_over_2_5"),
        "prob_over_3_5": goal.get("prob_over_3_5"),
        "prob_under_2_5": goal.get("prob_under_2_5"),
        "most_common_scoreline": top_scorelines[0]["scoreline"] if top_scorelines else None,
        "most_likely_score": goal.get("most_likely_score"),
        "top_scorelines": analytical_top_scorelines or top_scorelines,
        "simulated_top_scorelines": top_scorelines,
        "score_matrix": score_rows,
        "goal_derived_1x2": goal.get("goal_derived_1x2"),
        "goal_derived_1x2_usage": goal.get("goal_derived_1x2_usage"),
        "over_under": over_under,
        "over_under_model_version": goal.get("over_under_model_version"),
        "model_name": goal.get("model_name"),
        "model_version": P3H_MODEL_VERSION,
        "scoreline_model_version": goal.get("scoreline_model_version"),
        "goal_model_version": goal.get("goal_model_version"),
        "base_poisson_model_version": goal.get("base_poisson_model_version"),
        "p3g_source_model_version": goal.get("p3g_source_model_version"),
        "rating_column_used": goal.get("rating_column_used"),
        "rating_column_used_team_a": goal.get("rating_column_used_team_a"),
        "rating_column_used_team_b": goal.get("rating_column_used_team_b"),
        "rating_value_team_a": goal.get("rating_value_team_a"),
        "rating_value_team_b": goal.get("rating_value_team_b"),
        "simulation_note": (
            "Monte Carlo match simulation sampled from the P3H stabilized scoreline matrix."
        ),
        "disclaimer": (
            "Simulation outputs are probabilistic estimates, not certainties. "
            "This simulates an individual match only, not a tournament."
        ),
    }


def _simulate_world_cup_2026_teams(
    teams: pd.DataFrame,
    n_tournaments: int,
    n_match_simulations: int,
    random_seed: int,
    model_version: str,
) -> dict:
    simulator = get_world_cup_2026_simulator(
        n_match_simulations=n_match_simulations,
        random_seed=random_seed,
        model_version=model_version,
    )
    _, summary = simulator.simulate_tournament_many(
        teams,
        n_tournaments=n_tournaments,
    )
    return {
        "n_tournaments": summary["n_tournaments"],
        "model_version": simulator.match_simulator.poisson_model.model_version,
        "rating_column_used": simulator.match_simulator.poisson_model.rating_column
        or "ranking_score",
        "champion_probabilities": summary["champion_probabilities"],
        "final_appearance_probabilities": summary["final_appearance_probabilities"],
        "semifinal_appearance_probabilities": summary[
            "semifinal_appearance_probabilities"
        ],
        "quarterfinal_appearance_probabilities": summary[
            "quarterfinal_appearance_probabilities"
        ],
        "round_of_16_probabilities": summary["round_of_16_probabilities"],
        "round_of_32_probabilities": summary["round_of_32_probabilities"],
        "most_common_champion": summary["most_common_champion"],
        "disclaimer": summary["disclaimer"],
    }


def _records(df: pd.DataFrame) -> list[dict]:
    return df.where(pd.notna(df), None).to_dict("records") if df is not None and not df.empty else []


def _augment_match_payload(payload: dict) -> dict:
    team_a = str(payload.get("team_a") or "")
    team_b = str(payload.get("team_b") or "")
    enrich_a = _team_enrichment(team_a)
    enrich_b = _team_enrichment(team_b)
    payload["team_a_enrichment"] = enrich_a
    payload["team_b_enrichment"] = enrich_b
    payload["estimated_xg_team_a"] = payload.get("expected_goals_team_a") or payload.get("expected_goals_team_a_model")
    payload["estimated_xg_team_b"] = payload.get("expected_goals_team_b") or payload.get("expected_goals_team_b_model")
    payload["explanation_bullets"] = _match_explanations(payload, enrich_a, enrich_b)
    payload["methodology_disclaimer"] = (
        "El xG proviene de StatsBomb Open Data con cobertura historica limitada a Mundiales publicados. "
        "El valor de mercado proviene de dcaribou/transfermarkt-datasets. Ambos son enriquecimiento contextual "
        "y no sustituyen las senales principales de Draft Analytica v4."
    )
    return payload


def _team_enrichment(team: str) -> dict:
    enrichment = load_team_enrichment_features()
    if enrichment.empty:
        return {}
    key = normalized_team_key(team)
    if not key or "team_normalized" not in enrichment.columns:
        return {}
    match = enrichment[enrichment["team_normalized"].astype(str) == key]
    return _records(match.head(1))[0] if not match.empty else {}


def _match_explanations(payload: dict, team_a: dict, team_b: dict) -> list[str]:
    bullets: list[str] = []
    name_a = str(payload.get("team_a") or "Equipo A")
    name_b = str(payload.get("team_b") or "Equipo B")
    market_a = _float(team_a.get("squad_market_value_eur"))
    market_b = _float(team_b.get("squad_market_value_eur"))
    xg_diff_a = _float(team_a.get("xg_diff_per_match"))
    xg_diff_b = _float(team_b.get("xg_diff_per_match"))
    if market_a is not None and market_b is not None and abs(market_a - market_b) > 1:
        leader = name_a if market_a > market_b else name_b
        bullets.append(f"{leader} tiene mayor valor de plantilla agregado.")
    if xg_diff_a is not None and xg_diff_b is not None and abs(xg_diff_a - xg_diff_b) >= 0.05:
        leader = name_a if xg_diff_a > xg_diff_b else name_b
        bullets.append(f"{leader} tiene mejor diferencial xG historico en la cobertura disponible.")
    bullets.append(
        "xG y valor de plantilla son contexto cuando hay cobertura; las probabilidades 1X2 principales se atribuyen a Draft Analytica v4."
    )
    draw = _float(payload.get("prob_draw"))
    if draw is not None and draw >= 0.25:
        bullets.append("El partido tiene probabilidad relevante de empate segun la capa principal v4.1/P2F.")
    if not bullets:
        bullets.append("La prediccion auxiliar combina indice de referencia, goles esperados P3H y contexto disponible.")
    return bullets


def _float(value: object) -> float | None:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    if pd.isna(parsed):
        return None
    return parsed
