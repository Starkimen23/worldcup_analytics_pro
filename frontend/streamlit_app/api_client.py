"""Small requests-based client for the WC2026 Analytics Pro API."""

from __future__ import annotations

from typing import Any

import requests

from config import get_api_base_url


DEFAULT_TIMEOUT_SECONDS = 30


class ApiClientError(RuntimeError):
    """Raised when the Streamlit client cannot get a valid API response."""


def _request(
    method: str,
    path: str,
    *,
    params: dict[str, Any] | None = None,
    json: dict[str, Any] | None = None,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    url = f"{get_api_base_url()}{path}"
    try:
        response = requests.request(
            method=method,
            url=url,
            params=params,
            json=json,
            timeout=timeout,
        )
        response.raise_for_status()
    except requests.exceptions.ConnectionError as exc:
        raise ApiClientError(
            f"Could not connect to the WC2026 Analytics Pro API at {get_api_base_url()}."
        ) from exc
    except requests.exceptions.Timeout as exc:
        raise ApiClientError(
            f"WC2026 Analytics Pro API request timed out after {timeout} seconds."
        ) from exc
    except requests.exceptions.HTTPError as exc:
        detail = _extract_error_detail(response)
        raise ApiClientError(f"API request failed with status {response.status_code}: {detail}") from exc
    except requests.exceptions.RequestException as exc:
        raise ApiClientError(f"API request failed: {exc}") from exc

    try:
        payload = response.json()
    except ValueError as exc:
        raise ApiClientError("API returned a non-JSON response.") from exc

    if not isinstance(payload, dict):
        raise ApiClientError("API returned an unexpected response shape.")
    return payload


def _extract_error_detail(response: requests.Response) -> str:
    try:
        payload = response.json()
    except ValueError:
        return response.text or "No response body"
    if isinstance(payload, dict):
        detail = payload.get("detail")
        if detail:
            return str(detail)
    return str(payload)


def health_check() -> dict[str, Any]:
    return _request("GET", "/health")


def get_model_rankings(limit: int = 25, eligible_only: bool = True) -> dict[str, Any]:
    return _request(
        "GET",
        "/rankings/model",
        params={"limit": limit, "eligible_only": eligible_only},
    )


def predict_match(
    team_a: str,
    team_b: str,
    model_version: str = "ensemble_v3",
) -> dict[str, Any]:
    return _request(
        "POST",
        "/predict/match",
        json={
            "team_a": team_a,
            "team_b": team_b,
            "model_version": model_version,
        },
    )


def simulate_match(
    team_a: str,
    team_b: str,
    n_simulations: int = 1000,
    random_seed: int = 42,
    model_version: str = "ensemble_v3",
) -> dict[str, Any]:
    return _request(
        "POST",
        "/simulate/match",
        json={
            "team_a": team_a,
            "team_b": team_b,
            "n_simulations": n_simulations,
            "random_seed": random_seed,
            "model_version": model_version,
        },
    )


def simulate_world_cup_2026_sample(
    n_tournaments: int = 50,
    n_match_simulations: int = 200,
    random_seed: int = 42,
    model_version: str = "ensemble_v3",
) -> dict[str, Any]:
    return _request(
        "POST",
        "/simulate/world-cup-2026/sample",
        json={
            "n_tournaments": n_tournaments,
            "n_match_simulations": n_match_simulations,
            "random_seed": random_seed,
            "model_version": model_version,
        },
    )


def simulate_world_cup_2026_custom(
    teams: list[dict[str, Any]],
    n_tournaments: int = 50,
    n_match_simulations: int = 200,
    random_seed: int = 42,
    model_version: str = "ensemble_v3",
) -> dict[str, Any]:
    return _request(
        "POST",
        "/simulate/world-cup-2026/custom",
        json={
            "teams": teams,
            "n_tournaments": n_tournaments,
            "n_match_simulations": n_match_simulations,
            "random_seed": random_seed,
            "model_version": model_version,
        },
    )


def simulate_world_cup_2026_official(
    n_tournaments: int = 50,
    n_match_simulations: int = 200,
    random_seed: int = 42,
    model_version: str = "ensemble_v3",
) -> dict[str, Any]:
    return _request(
        "POST",
        "/simulate/world-cup-2026/official",
        json={
            "n_tournaments": n_tournaments,
            "n_match_simulations": n_match_simulations,
            "random_seed": random_seed,
            "model_version": model_version,
        },
        timeout=60,
    )
