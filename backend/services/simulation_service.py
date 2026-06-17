"""Prediction and simulation service functions."""

from __future__ import annotations

import os
import time

import pandas as pd

from backend.services.model_service import (
    ENSEMBLE_MODEL_VERSION,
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
from backend.services.v4_prediction_service import SUPPORTED_V4_MODEL_VERSIONS, V4_MODEL_VERSION, predict_match_v4

MAX_MATCH_SIMULATIONS = int(os.getenv("MAX_API_MATCH_SIMULATIONS", "100000"))
MAX_TOURNAMENTS = int(os.getenv("MAX_API_TOURNAMENTS", "1000"))
MAX_OFFICIAL_TOURNAMENTS = int(os.getenv("MAX_API_OFFICIAL_TOURNAMENTS", "50000"))
DEFAULT_OFFICIAL_BATCH_SIZE = int(os.getenv("DEFAULT_OFFICIAL_BATCH_SIZE", "500"))
VALID_PERFORMANCE_BACKENDS = {"auto", "cpu", "gpu"}
VALID_SIMULATION_ENGINES = {"fast", "legacy"}
VALID_SAMPLING_MODES = {"monte_carlo", "most_likely", "favorite", "expected_score"}
VALID_CALIBRATION_MODES = {"balanced", "fifa_strict", "favorite_path"}


def predict_match(
    team_a: str,
    team_b: str,
    model_version: str = V4_MODEL_VERSION,
) -> dict:
    """Return single-match prediction.

    v4 supplies calibrated 1X2 probabilities.
    Poisson v3.1 remains as fallback for score matrix, expected goals and heatmap.
    """
    if model_version in SUPPORTED_V4_MODEL_VERSIONS:
        poisson_payload = get_poisson_model("ensemble_v3_1").predict(team_a, team_b)
        payload = _augment_match_payload(poisson_payload)

        v4_payload = predict_match_v4(
            team_a,
            team_b,
            neutral=True,
            match_importance="major_tournament",
            symmetrize_neutral=True,
            model_version=model_version,
        )

        payload["prob_team_a_win_poisson_fallback"] = payload.get("prob_team_a_win")
        payload["prob_draw_poisson_fallback"] = payload.get("prob_draw")
        payload["prob_team_b_win_poisson_fallback"] = payload.get("prob_team_b_win")
        payload["model_version_poisson_fallback"] = payload.get("model_version")

        payload["prob_team_a_win"] = v4_payload["prob_team_a_win"]
        payload["prob_draw"] = v4_payload["prob_draw"]
        payload["prob_team_b_win"] = v4_payload["prob_team_b_win"]
        payload["predicted_result"] = v4_payload["predicted_result"]
        payload["prediction_label"] = v4_payload["prediction_label"]
        payload["confidence"] = v4_payload["confidence"]
        payload["draw_risk"] = v4_payload["draw_risk"]
        payload["uncertainty_label"] = v4_payload["uncertainty_label"]

        payload["model_name"] = v4_payload["model_name"]
        payload["model_version"] = v4_payload["model_version"]
        payload["model_family"] = v4_payload["model_family"]
        payload["probability_mode"] = v4_payload["probability_mode"]
        payload["temperature"] = v4_payload["temperature"]
        payload["forecast_date"] = v4_payload.get("forecast_date")
        payload["wc2026_live_overlay"] = v4_payload.get("wc2026_live_overlay")
        payload["v4_features"] = v4_payload["v4_features"]
        payload["v4_feature_summary"] = v4_payload["v4_feature_summary"]

        payload["methodology_note"] = v4_payload["v4_methodology_note"]
        payload["disclaimer"] = v4_payload["v4_disclaimer"]

        payload["explanation_bullets"] = [
            *v4_payload["v4_feature_summary"],
            "El heatmap de marcadores y los goles esperados se mantienen temporalmente con el motor Poisson v3.1 como referencia de scorelines.",
        ]

        payload["calibration_note"] = (
            f"Probabilidades 1X2 calculadas con {v4_payload['model_version']} "
            f"y temperatura de validacion {v4_payload['temperature']}. "
            "Para partidos neutrales se aplica simetrizacion para evitar sesgo por orden de equipos."
        )

        return payload

    return _augment_match_payload(get_poisson_model(model_version).predict(team_a, team_b))


def simulate_match(
    team_a: str,
    team_b: str,
    n_simulations: int = 10000,
    random_seed: int = 42,
    model_version: str = ENSEMBLE_MODEL_VERSION,
    performance_backend: str = "auto",
) -> dict:
    """Run a Monte Carlo match simulation and return only the summary."""
    if n_simulations < 1:
        raise ValueError("n_simulations must be at least 1.")
    if n_simulations > MAX_MATCH_SIMULATIONS:
        raise ValueError(f"n_simulations cannot exceed {MAX_MATCH_SIMULATIONS}.")
    _validate_performance_backend(performance_backend)

    start = time.perf_counter()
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
    model_version: str = ENSEMBLE_MODEL_VERSION,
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
    model_version: str = ENSEMBLE_MODEL_VERSION,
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
    model_version: str = ENSEMBLE_MODEL_VERSION,
    performance_backend: str = "auto",
    batch_size: int = DEFAULT_OFFICIAL_BATCH_SIZE,
    sampling_mode: str = "monte_carlo",
    calibration_mode: str = "fifa_strict",
    engine: str = "fast",
    max_goals: int = 10,
) -> dict:
    """Run official WC2026 group simulation with detailed output."""
    _validate_performance_backend(performance_backend)
    _validate_simulation_engine(engine)
    _validate_sampling_mode(sampling_mode)
    _validate_calibration_mode(calibration_mode)
    _validate_batch_size(batch_size)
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
             "ensemble_v3_1"
            if requested_model_version in SUPPORTED_V4_MODEL_VERSIONS
            else requested_model_version
        )
        model = get_poisson_model(poisson_model_version)
        summary = simulate_official_world_cup_monte_carlo_fast(
            n_tournaments=n_tournaments,
            model_version=requested_model_version,
            random_seed=random_seed,
            sampling_mode=sampling_mode,
            calibration_mode=calibration_mode,
            batch_size=batch_size,
            max_goals=max_goals,
        )
        summary["model_version"] = requested_model_version
        summary["poisson_scoreline_fallback_model"] = model.model_version
        summary["rating_column_used"] = model.rating_column or "ranking_score"
        summary["engine"] = "fast"
        summary["calibration_mode"] = calibration_mode
        summary["n_match_simulations"] = n_match_simulations
        summary["runtime_stats"]["engine"] = "fast_vectorized_probability_cache"
        summary["runtime_stats"]["performance_backend_requested"] = performance_backend
        summary["runtime_stats"]["performance_backend_used"] = "analytical_probability_cache"
        summary["runtime_stats"]["n_match_simulations_requested"] = n_match_simulations
        return summary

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
    model_version: str = ENSEMBLE_MODEL_VERSION,
    sampling_mode: str = "monte_carlo",
    calibration_mode: str = "fifa_strict",
    max_goals: int = 10,
) -> dict:
    """Run one complete official WC2026 tournament and return full breakdown."""
    _validate_sampling_mode(sampling_mode)
    _validate_calibration_mode(calibration_mode)
    if max_goals < 3 or max_goals > 15:
        raise ValueError("max_goals must be between 3 and 15.")
    result = simulate_official_world_cup_once_fast(
        random_seed=random_seed,
        model_version=model_version,
        sampling_mode=sampling_mode,
        calibration_mode=calibration_mode,
        max_goals=max_goals,
    )
    return {
        "model_version": result["model_version"],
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
                "El limite local actual es 50,000 torneos. Reduce el valor o ejecuta un benchmark dedicado."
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
        bullets.append("El partido tiene probabilidad relevante de empate segun el motor Poisson auxiliar.")
    if not bullets:
        bullets.append("La prediccion auxiliar combina indice de referencia, goles esperados y motor Poisson.")
    return bullets


def _float(value: object) -> float | None:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    if pd.isna(parsed):
        return None
    return parsed
