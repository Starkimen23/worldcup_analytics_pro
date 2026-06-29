"""Explainability helpers for match-level model predictions."""

from __future__ import annotations

import math
from typing import Any

from backend.services.v4_prediction_service import SUPPORTED_V4_MODEL_VERSIONS, V4_MODEL_VERSION
from backend.services.simulation_service import predict_match


def explain_match_prediction(
    team_a: str,
    team_b: str,
    model_version: str = V4_MODEL_VERSION,
) -> dict[str, Any]:
    """Return a structured, coverage-aware explanation for one matchup."""
    prediction = predict_match(team_a, team_b, model_version=model_version)
    probabilities = _probabilities(prediction)
    driver_rows = _main_drivers(prediction)
    risk_rows = _risk_factors(prediction)
    coverage = _data_coverage(prediction)

    return {
        "team_a": prediction.get("team_a") or team_a,
        "team_b": prediction.get("team_b") or team_b,
        "model_version": prediction.get("model_version") or model_version,
        "summary": _summary(prediction, probabilities),
        "probabilities": probabilities,
        "expected_goals": {
            "team_a": _float(prediction.get("expected_goals_team_a")),
            "team_b": _float(prediction.get("expected_goals_team_b")),
            "total": _float(prediction.get("total_expected_goals")),
        },
        "most_likely_score": prediction.get("most_likely_score"),
        "top_scorelines": prediction.get("top_scorelines", []),
        "drivers": driver_rows,
        "main_drivers": driver_rows,
        "risks": risk_rows,
        "risk_factors": risk_rows,
        "data_coverage": coverage,
        "methodology": {
            "rating_column_used": prediction.get("rating_column_used"),
            "rating_column_used_team_a": prediction.get("rating_column_used_team_a"),
            "rating_column_used_team_b": prediction.get("rating_column_used_team_b"),
            "calibration_note": prediction.get("calibration_note"),
            "methodology_note": prediction.get("methodology_note"),
        },
        "disclaimer": prediction.get("disclaimer")
        or "Las probabilidades son estimaciones analiticas, no certezas, y no garantizan resultados.",
    }


def _probabilities(prediction: dict[str, Any]) -> dict[str, float | None]:
    return {
        "team_a_win": _float(prediction.get("prob_team_a_win")),
        "draw": _float(prediction.get("prob_draw")),
        "team_b_win": _float(prediction.get("prob_team_b_win")),
    }


def _summary(prediction: dict[str, Any], probabilities: dict[str, float | None]) -> str:
    team_a = str(prediction.get("team_a") or "Equipo A")
    team_b = str(prediction.get("team_b") or "Equipo B")

    ranked = [
        ("team_a_win", probabilities.get("team_a_win"), team_a),
        ("draw", probabilities.get("draw"), "Empate"),
        ("team_b_win", probabilities.get("team_b_win"), team_b),
    ]
    ranked = [item for item in ranked if item[1] is not None]
    if not ranked:
        return f"{team_a} vs {team_b}: no hay probabilidad disponible."

    predicted_result = str(prediction.get("predicted_result") or "")
    if predicted_result in {"home_win", "draw", "away_win"}:
        label = str(prediction.get("prediction_label") or _label_for_result(predicted_result, team_a, team_b))
        probability = _probability_for_result(predicted_result, probabilities)
    else:
        _, probability, label = max(ranked, key=lambda item: float(item[1] or 0.0))
    uncertainty = prediction.get("uncertainty_label")
    draw_risk = prediction.get("draw_risk")

    if uncertainty == "alta":
        return (
            f"{team_a} vs {team_b}: {label} es la decision del modelo "
            f"con {float(probability):.1%}, pero el cruce se clasifica como parejo "
            f"y de alta incertidumbre. Riesgo de empate: {draw_risk or 'posible'}."
        )

    return (
        f"{team_a} vs {team_b}: {label} es la decision del modelo "
        f"con {float(probability):.1%}. Riesgo de empate: {draw_risk or 'posible'}."
    )


def _main_drivers(prediction: dict[str, Any]) -> list[dict[str, Any]]:
    team_a = str(prediction.get("team_a") or "Equipo A")
    team_b = str(prediction.get("team_b") or "Equipo B")
    drivers: list[dict[str, Any]] = []

    if prediction.get("model_version") in SUPPORTED_V4_MODEL_VERSIONS:
        features = prediction.get("v4_features") or {}

        elo_gap = _float(features.get("elo_gap"))
        if elo_gap is not None and abs(elo_gap) >= 50:
            leader = team_a if elo_gap > 0 else team_b
            drivers.append(
                {
                    "driver": "dynamic_elo_edge",
                    "leader": leader,
                    "value": round(abs(elo_gap), 2),
                    "detail": "Ventaja en Elo dinámico construido con partidos internacionales previos.",
                }
            )

        gd_a = _float(features.get("goal_diff_last_10_team_a"))
        gd_b = _float(features.get("goal_diff_last_10_team_b"))
        if gd_a is not None and gd_b is not None and abs(gd_a - gd_b) >= 3:
            leader = team_a if gd_a > gd_b else team_b
            drivers.append(
                {
                    "driver": "recent_goal_form",
                    "leader": leader,
                    "value": round(abs(gd_a - gd_b), 2),
                    "detail": "Diferencia de goles superior en los últimos 10 partidos.",
                }
            )

        opp_a = _float(features.get("average_opponent_elo_last_10_team_a"))
        opp_b = _float(features.get("average_opponent_elo_last_10_team_b"))
        if opp_a is not None and opp_b is not None and abs(opp_a - opp_b) >= 50:
            leader = team_a if opp_a > opp_b else team_b
            drivers.append(
                {
                    "driver": "strength_of_schedule",
                    "leader": leader,
                    "value": round(abs(opp_a - opp_b), 2),
                    "detail": "Mayor fuerza promedio de rivales enfrentados recientemente.",
                }
            )

        for bullet in prediction.get("v4_feature_summary", [])[:4]:
            drivers.append(
                {
                    "driver": "v4_feature_summary",
                    "leader": None,
                    "value": None,
                    "detail": str(bullet),
                }
            )

        if not drivers:
            drivers.append(
                {
                    "driver": "v4_model_signal",
                    "leader": None,
                    "value": None,
                    "detail": "El modelo combina Elo dinámico, forma reciente, fuerza de rivales y tipo de partido.",
                }
            )

        return drivers

    rating_a = _float(prediction.get("rating_value_team_a"))
    rating_b = _float(prediction.get("rating_value_team_b"))
    if rating_a is not None and rating_b is not None:
        leader = team_a if rating_a >= rating_b else team_b
        drivers.append(
            {
                "driver": "rating_edge",
                "leader": leader,
                "value": round(abs(rating_a - rating_b), 4),
                "detail": "Diferencia en rating base de fortaleza.",
            }
        )

    xg_a = _float(prediction.get("expected_goals_team_a"))
    xg_b = _float(prediction.get("expected_goals_team_b"))
    if xg_a is not None and xg_b is not None:
        leader = team_a if xg_a >= xg_b else team_b
        drivers.append(
            {
                "driver": "expected_goals_edge",
                "leader": leader,
                "value": round(abs(xg_a - xg_b), 4),
                "detail": "Diferencia en goles esperados estimados por el modelo.",
            }
        )

    drivers.extend(_enrichment_drivers(prediction))
    for bullet in prediction.get("explanation_bullets", [])[:3]:
        drivers.append({"driver": "service_explanation", "leader": None, "value": None, "detail": str(bullet)})

    return drivers


def _enrichment_drivers(prediction: dict[str, Any]) -> list[dict[str, Any]]:
    team_a = str(prediction.get("team_a") or "Team A")
    team_b = str(prediction.get("team_b") or "Team B")
    enrich_a = prediction.get("team_a_enrichment") or {}
    enrich_b = prediction.get("team_b_enrichment") or {}
    drivers: list[dict[str, Any]] = []

    market_a = _float(enrich_a.get("squad_market_value_eur"))
    market_b = _float(enrich_b.get("squad_market_value_eur"))
    if market_a is not None and market_b is not None:
        leader = team_a if market_a >= market_b else team_b
        drivers.append(
            {
                "driver": "squad_market_value",
                "leader": leader,
                "value": round(abs(market_a - market_b), 2),
                    "detail": "Diferencia contextual de valor de plantilla cuando existe cobertura derivada de Transfermarkt.",
            }
        )

    diff_a = _float(enrich_a.get("xg_diff_per_match"))
    diff_b = _float(enrich_b.get("xg_diff_per_match"))
    if diff_a is not None and diff_b is not None:
        leader = team_a if diff_a >= diff_b else team_b
        drivers.append(
            {
                "driver": "historical_xg_diff",
                "leader": leader,
                "value": round(abs(diff_a - diff_b), 4),
                "detail": "Diferencial xG historico en partidos cubiertos por el proveedor.",
            }
        )
    return drivers


def _risk_factors(prediction: dict[str, Any]) -> list[dict[str, str]]:
    risks: list[dict[str, str]] = []

    warnings = prediction.get("warnings") or []
    for warning in warnings:
        risks.append({"risk": "model_warning", "detail": str(warning)})

    draw_prob = _float(prediction.get("prob_draw"))
    confidence = _float(prediction.get("confidence"))

    if prediction.get("model_version") in SUPPORTED_V4_MODEL_VERSIONS:
        uncertainty = str(prediction.get("uncertainty_label") or "")
        if uncertainty == "alta":
            risks.append(
                {
                    "risk": "high_uncertainty",
                    "detail": "El partido es parejo; la ventaja del favorito no debe interpretarse como dominante.",
                }
            )

        if confidence is not None and confidence < 0.55:
            risks.append(
                {
                    "risk": "low_confidence_favorite",
                    "detail": f"La probabilidad de la clase decidida es de {confidence:.1%}; es una ventaja ligera.",
                }
            )

        if draw_prob is not None and draw_prob >= 0.20:
            risks.append(
                {
                    "risk": "draw_probability",
                    "detail": f"El empate conserva peso relevante en el escenario: {draw_prob:.1%}.",
                }
            )

        if prediction.get("model_version_poisson_fallback"):
            risks.append(
                {
                    "risk": "scoreline_fallback",
                    "detail": "Las probabilidades 1X2 vienen de v4.1/P2F; el heatmap, marcadores probables y Over/Under usan P3H como capa de goles.",
                }
            )

        return risks

    if draw_prob is not None and draw_prob >= 0.25:
        risks.append({"risk": "draw_probability", "detail": "La probabilidad de empate es material para este cruce."})

    enrich_a = prediction.get("team_a_enrichment") or {}
    enrich_b = prediction.get("team_b_enrichment") or {}
    if not _bool(enrich_a.get("has_xg")) or not _bool(enrich_b.get("has_xg")):
        risks.append({"risk": "xg_coverage", "detail": "Al menos una selección no tiene cobertura xG en la capa local."})
    if not _bool(enrich_a.get("has_market_value")) or not _bool(enrich_b.get("has_market_value")):
        risks.append({"risk": "market_coverage", "detail": "Al menos una selección no tiene cobertura de valor de mercado."})

    return risks


def _data_coverage(prediction: dict[str, Any]) -> dict[str, Any]:
    return {
        "team_a": _coverage_for_team(prediction.get("team_a_enrichment") or {}),
        "team_b": _coverage_for_team(prediction.get("team_b_enrichment") or {}),
        "methodology_disclaimer": prediction.get("methodology_disclaimer"),
    }


def _coverage_for_team(enrichment: dict[str, Any]) -> dict[str, Any]:
    return {
        "has_xg": _bool(enrichment.get("has_xg")),
        "has_market_value": _bool(enrichment.get("has_market_value")),
        "xg_matches": _int(enrichment.get("xg_matches")),
        "players_with_market_value": _int(enrichment.get("players_with_market_value")),
        "xg_source": enrichment.get("xg_source"),
        "market_source": enrichment.get("market_source"),
        "last_updated": enrichment.get("last_updated"),
    }


def _float(value: Any) -> float | None:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(parsed):
        return None
    return parsed


def _label_for_result(result: str, team_a: str, team_b: str) -> str:
    if result == "home_win":
        return team_a
    if result == "away_win":
        return team_b
    return "Empate"


def _probability_for_result(result: str, probabilities: dict[str, float | None]) -> float:
    key = {
        "home_win": "team_a_win",
        "draw": "draw",
        "away_win": "team_b_win",
    }.get(result)
    value = probabilities.get(key or "")
    return float(value or 0.0)


def _int(value: Any) -> int | None:
    parsed = _float(value)
    return int(parsed) if parsed is not None else None


def _bool(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().casefold() in {"1", "true", "yes", "y"}
    parsed = _float(value)
    return bool(parsed) if parsed is not None else False
