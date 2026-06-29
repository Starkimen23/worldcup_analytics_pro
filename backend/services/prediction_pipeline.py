"""Pure, testable assembly of the exact match-prediction payload served by API."""

from __future__ import annotations

import logging
from typing import Any

from backend.services.p3h_goal_service import GOAL_DERIVED_1X2_USAGE, predict_p3h_goal_distribution
from backend.services.v4_prediction_service import (
    SUPPORTED_V4_MODEL_VERSIONS,
    V4_MODEL_VERSION,
    predict_match_v4,
)
from src.match_distribution import MatchDistribution
from src.prediction_modes import (
    CANONICAL_MATCH_1X2_MODEL_VERSION,
    CANONICAL_SCORELINE_MODEL_VERSION,
    PredictionMode,
    parse_prediction_mode,
)

logger = logging.getLogger(__name__)


def predict_match_distribution(
    team_a: str,
    team_b: str,
    *,
    model_version: str = V4_MODEL_VERSION,
    prediction_mode: str = PredictionMode.PRE_MATCH.value,
    as_of: str | None = None,
    neutral: bool = True,
    match_importance: str = "major_tournament",
    live_overlay_enabled: bool | None = None,
) -> MatchDistribution:
    """Build the versioned distribution consumed by API and backtesting."""
    mode = parse_prediction_mode(prediction_mode)
    if model_version not in SUPPORTED_V4_MODEL_VERSIONS:
        raise ValueError(
            "predict_match_distribution requires a v4 1X2 model. "
            f"Unsupported model_version: {model_version}."
        )
    v4 = predict_match_v4(
        team_a,
        team_b,
        forecast_date=as_of,
        neutral=neutral,
        match_importance=match_importance,
        symmetrize_neutral=True,
        model_version=model_version,
        prediction_mode=mode.value,
        live_overlay_enabled=live_overlay_enabled,
    )
    warnings = list(v4.get("warnings") or [])
    goal_payload: dict[str, Any] | None = None

    if mode == PredictionMode.HISTORICAL_REPLAY_ASOF:
        warnings.append(
            {
                "code": "temporal_goal_model_unavailable",
                "severity": "medium",
                "message": (
                    "Scorelines are omitted in historical replay because the production "
                    "P3H goal layer has no point-in-time goal-model artifact snapshot."
                ),
            }
        )
    else:
        goal_payload = predict_p3h_goal_distribution(
            team_a,
            team_b,
            prediction_mode=mode.value,
            as_of=as_of,
            neutral=neutral,
            match_importance=match_importance,
        )
        warnings.extend(goal_payload.get("warnings") or [])

    score_matrix = list(goal_payload.get("score_matrix", [])) if goal_payload else []
    expected_a = goal_payload.get("expected_goals_team_a") if goal_payload else None
    expected_b = goal_payload.get("expected_goals_team_b") if goal_payload else None
    scoreline_model = goal_payload.get("scoreline_model_version") if goal_payload else None
    goal_model = goal_payload.get("goal_model_version") if goal_payload else None
    scoreline_source = (
        goal_payload.get("scoreline_matrix_source") or f"p3h_{scoreline_model}"
        if scoreline_model
        else "unavailable_asof_no_temporal_goal_model_snapshot"
    )
    sources = {
        "1x2_model_version": v4["model_version"],
        "scoreline_model_version": scoreline_model,
        "goal_model_version": goal_model,
        "tournament_engine_version": None,
        "data_cutoff": v4.get("data_cutoff"),
        "feature_store_cutoff": v4.get("feature_store_cutoff"),
        "live_overlay_source_cutoff": v4.get("live_overlay_source_cutoff"),
        "live_overlay_enabled": v4.get("live_overlay_enabled"),
        "live_overlay": dict(v4.get("wc2026_live_overlay") or {}),
        "scoreline_matrix_source": scoreline_source,
        "probability_mode": v4.get("probability_mode"),
        "temperature": v4.get("temperature"),
        "feature_summary": v4.get("v4_feature_summary") or {},
        "draw_risk": v4.get("draw_risk"),
        "uncertainty_label": v4.get("uncertainty_label"),
        "predicted_result": v4.get("predicted_result"),
        "prediction_label": v4.get("prediction_label"),
        "confidence": v4.get("confidence"),
        "argmax_result": v4.get("argmax_result"),
        "argmax_label": v4.get("argmax_label"),
        "argmax_confidence": v4.get("argmax_confidence"),
        "decision_policy": v4.get("decision_policy"),
        "decision_policy_version": v4.get("decision_policy_version"),
        "decision_rule": v4.get("decision_rule"),
        "decision_elo_segment": v4.get("decision_elo_segment"),
        "decision_draw_threshold": v4.get("decision_draw_threshold"),
        "p2f_promoted_to_production": v4.get("p2f_promoted_to_production"),
        "most_likely_score": goal_payload.get("most_likely_score") if goal_payload else None,
        "top_scorelines": list(goal_payload.get("top_scorelines", [])) if goal_payload else [],
        "rating_column_used": goal_payload.get("rating_column_used") if goal_payload else None,
        "base_poisson_model_version": goal_payload.get("base_poisson_model_version") if goal_payload else None,
        "p3g_source_model_version": goal_payload.get("p3g_source_model_version") if goal_payload else None,
        "goal_derived_1x2": goal_payload.get("goal_derived_1x2") if goal_payload else None,
        "goal_derived_1x2_usage": (
            goal_payload.get("goal_derived_1x2_usage")
            if goal_payload
            else GOAL_DERIVED_1X2_USAGE
        ),
        "over_under": goal_payload.get("over_under") if goal_payload else None,
        "over_under_model_version": goal_payload.get("over_under_model_version") if goal_payload else None,
        "prob_over_2_5": goal_payload.get("prob_over_2_5") if goal_payload else None,
        "prob_under_2_5": goal_payload.get("prob_under_2_5") if goal_payload else None,
        "p3h_parameters": goal_payload.get("p3h_parameters") if goal_payload else None,
        "goal_data_quality": goal_payload.get("data_quality") if goal_payload else None,
    }
    distribution = MatchDistribution(
        home_team=team_a,
        away_team=team_b,
        as_of=v4["as_of"],
        model_version=v4["model_version"],
        prediction_mode=mode.value,
        p_home_win=float(v4["prob_team_a_win"]),
        p_draw=float(v4["prob_draw"]),
        p_away_win=float(v4["prob_team_b_win"]),
        expected_goals_home=_nullable_float(expected_a),
        expected_goals_away=_nullable_float(expected_b),
        scoreline_matrix=score_matrix,
        scoreline_source=scoreline_source,
        features=dict(v4.get("v4_features") or {}),
        sources=sources,
        warnings=warnings,
        data_quality=dict(v4.get("data_quality") or {}),
        raw_model_probs=dict(v4.get("raw_model_probs") or {}),
        postprocessed_probs=dict(v4.get("postprocessed_probs") or {}),
        calibrator_version=f"temperature_scaling_t={v4.get('temperature')}",
        overlay_applied=bool(v4.get("wc2026_live_overlay", {}).get("applied")),
    )
    _maybe_log_p1a2_shadow(
        team_a,
        team_b,
        prediction_mode=mode.value,
        as_of=as_of,
        neutral=neutral,
        match_importance=match_importance,
        live_overlay_enabled=live_overlay_enabled,
    )
    return distribution


def predict_match_distribution_p1a2_shadow(
    team_a: str,
    team_b: str,
    *,
    prediction_mode: str = PredictionMode.PRE_MATCH.value,
    as_of: str | None = None,
    neutral: bool = True,
    match_importance: str = "major_tournament",
    live_overlay_enabled: bool | None = None,
    internal_authorized: bool = False,
    allow_fallback: bool = True,
) -> MatchDistribution:
    """Build the P1A.2 MatchDistribution for internal shadow/backtest only."""
    from backend.services.p1a_2_prediction_service import (
        CANDIDATE_MODEL_VERSION,
        CANDIDATE_SCORELINE_VERSION,
        PROMOTION_STATUS,
        predict_p1a2_shadow,
        shadow_enabled,
    )

    if not internal_authorized and not shadow_enabled():
        raise ValueError("P1A.2 shadow model is disabled.")
    try:
        shadow = predict_p1a2_shadow(
            team_a,
            team_b,
            prediction_mode=prediction_mode,
            as_of=as_of,
            neutral=neutral,
            match_importance=match_importance,
            live_overlay_enabled=live_overlay_enabled,
        )
    except Exception as error:
        if not allow_fallback:
            raise
        fallback = predict_match_distribution(
            team_a,
            team_b,
            model_version=CANONICAL_MATCH_1X2_MODEL_VERSION,
            prediction_mode=prediction_mode,
            as_of=as_of,
            neutral=neutral,
            match_importance=match_importance,
            live_overlay_enabled=live_overlay_enabled,
        )
        fallback.warnings.append(
            {
                "code": "p1a2_shadow_fallback",
                "severity": "medium",
                "message": f"P1A.2 shadow load failed; production fallback used: {type(error).__name__}.",
            }
        )
        fallback.sources.update(
            {
                "requested_match_model_version": CANDIDATE_MODEL_VERSION,
                "requested_scoreline_model_version": CANDIDATE_SCORELINE_VERSION,
                "is_experimental": True,
                "promotion_status": PROMOTION_STATUS,
                "fallback_used": True,
            }
        )
        return fallback

    goal = shadow["goal"]
    v4 = shadow["v4_payload"]
    return MatchDistribution(
        home_team=team_a,
        away_team=team_b,
        as_of=shadow["as_of"],
        model_version=CANDIDATE_MODEL_VERSION,
        prediction_mode=shadow["prediction_mode"],
        p_home_win=float(shadow["prob_home_win"]),
        p_draw=float(shadow["prob_draw"]),
        p_away_win=float(shadow["prob_away_win"]),
        expected_goals_home=float(goal["expected_goals_home"]),
        expected_goals_away=float(goal["expected_goals_away"]),
        scoreline_matrix=list(goal["scoreline_matrix"]),
        scoreline_source=f"p1a2_{shadow['goal_model_version']}",
        features=dict(shadow["goal_raw_features"]),
        sources={
            "1x2_model_version": CANDIDATE_MODEL_VERSION,
            "one_x_two_model_version": CANDIDATE_MODEL_VERSION,
            "base_1x2_model_version": CANONICAL_MATCH_1X2_MODEL_VERSION,
            "scoreline_model_version": CANDIDATE_SCORELINE_VERSION,
            "goal_model_version": shadow["goal_model_version"],
            "feature_set_version": "p1a_asof_v1",
            "data_cutoff": v4.get("data_cutoff"),
            "feature_store_cutoff": v4.get("feature_store_cutoff"),
            "probability_mode": "shadow_calibrated_blend",
            "blend_weight_v4_1": shadow["blend_weight"],
            "most_likely_score": goal["most_likely_score"],
            "top_scorelines": goal["top_scorelines"],
            "is_experimental": True,
            "promotion_status": shadow["promotion_status"],
            "fallback_used": False,
        },
        warnings=[
            {
                "code": "p1a2_shadow_only",
                "severity": "medium",
                "message": "P1A.2 is SHADOW_ONLY and is not approved for public/admin selection.",
            }
        ],
        data_quality={
            "team_a": v4.get("data_quality", {}).get("team_a", {}),
            "team_b": v4.get("data_quality", {}).get("team_b", {}),
            "strictly_before_as_of": True,
            "fallback_used": False,
        },
        raw_model_probs=dict(shadow["goal_model_probs"]),
        postprocessed_probs={
            "home_win": float(shadow["prob_home_win"]),
            "draw": float(shadow["prob_draw"]),
            "away_win": float(shadow["prob_away_win"]),
        },
        calibrator_version=f"p1a2_blend_w_v41={shadow['blend_weight']}",
        overlay_applied=bool(v4.get("wc2026_live_overlay", {}).get("applied")),
    )


def predict_match_distribution_p1a4_reconciled(
    team_a: str,
    team_b: str,
    *,
    prediction_mode: str = PredictionMode.PRE_MATCH.value,
    as_of: str | None = None,
    neutral: bool = True,
    match_importance: str = "major_tournament",
    live_overlay_enabled: bool | None = None,
    internal_authorized: bool = False,
    allow_fallback: bool = True,
) -> MatchDistribution:
    """Build the flag-gated P1A.4 scoreline candidate for explicit internal use."""
    from backend.services.p1a_4_prediction_service import (
        SCORELINE_MODEL_VERSION,
        predict_p1a4_reconciled,
        reconciled_goal_model_enabled,
    )

    if not reconciled_goal_model_enabled():
        raise ValueError("P1A.4 reconciled goal model is disabled by feature flag.")
    if not internal_authorized:
        raise ValueError("P1A.4 reconciled goal model requires explicit internal authorization.")
    try:
        candidate = predict_p1a4_reconciled(
            team_a,
            team_b,
            prediction_mode=prediction_mode,
            as_of=as_of,
            neutral=neutral,
            match_importance=match_importance,
            live_overlay_enabled=live_overlay_enabled,
        )
    except Exception as error:
        if not allow_fallback:
            raise
        fallback = predict_match_distribution(
            team_a,
            team_b,
            model_version=CANONICAL_MATCH_1X2_MODEL_VERSION,
            prediction_mode=prediction_mode,
            as_of=as_of,
            neutral=neutral,
            match_importance=match_importance,
            live_overlay_enabled=live_overlay_enabled,
        )
        fallback.warnings.append(
            {
                "code": "p1a4_reconciled_fallback",
                "severity": "medium",
                "message": f"P1A.4 candidate failed; production fallback used: {type(error).__name__}.",
            }
        )
        fallback.sources.update(
            {
                "requested_scoreline_model_version": SCORELINE_MODEL_VERSION,
                "is_experimental": True,
                "fallback_used": True,
            }
        )
        return fallback

    v4 = candidate["v4_payload"]
    return MatchDistribution(
        home_team=team_a,
        away_team=team_b,
        as_of=candidate["as_of"],
        model_version=CANONICAL_MATCH_1X2_MODEL_VERSION,
        prediction_mode=candidate["prediction_mode"],
        p_home_win=float(candidate["prob_home_win"]),
        p_draw=float(candidate["prob_draw"]),
        p_away_win=float(candidate["prob_away_win"]),
        expected_goals_home=float(candidate["expected_goals_home"]),
        expected_goals_away=float(candidate["expected_goals_away"]),
        scoreline_matrix=list(candidate["scoreline_matrix"]),
        scoreline_source=f"p1a4_{SCORELINE_MODEL_VERSION}",
        features=dict(candidate["goal_raw_features"]),
        sources={
            "1x2_model_version": CANONICAL_MATCH_1X2_MODEL_VERSION,
            "one_x_two_model_version": CANONICAL_MATCH_1X2_MODEL_VERSION,
            "scoreline_model_version": SCORELINE_MODEL_VERSION,
            "goal_model_version": candidate["goal_model_version"],
            "feature_set_version": "p1a_asof_v1",
            "data_cutoff": v4.get("data_cutoff"),
            "feature_store_cutoff": v4.get("feature_store_cutoff"),
            "probability_mode": "v4_1_authoritative_scoreline_bucket_reconciliation",
            "most_likely_score": candidate["most_likely_score"],
            "top_scorelines": candidate["top_scorelines"],
            "raw_goal_lambdas": {
                "home": candidate["lambda_home"],
                "away": candidate["lambda_away"],
            },
            "reconciliation_bucket_max_abs_error": candidate["bucket_max_abs_error"],
            "reconciliation_target": candidate["reconciliation_target"],
            "v4_1_probability_sum_before_reconciliation": candidate[
                "v4_1_probability_sum_before_reconciliation"
            ],
            "is_experimental": True,
            "default": False,
            "promotion_status": candidate["promotion_status"],
            "fallback_used": False,
        },
        warnings=[
            {
                "code": "p1a4_canary_scoreline",
                "severity": "low",
                "message": "P1A.4 is a flag-gated canary scoreline model and is not the public default.",
            }
        ],
        data_quality={
            "team_a": v4.get("data_quality", {}).get("team_a", {}),
            "team_b": v4.get("data_quality", {}).get("team_b", {}),
            "strictly_before_as_of": True,
            "fallback_used": False,
        },
        raw_model_probs=dict(candidate["goal_model_probs"]),
        postprocessed_probs=dict(candidate["v4_1_probs"]),
        calibrator_version="scoreline_bucket_reconciliation_v1",
        overlay_applied=bool(v4.get("wc2026_live_overlay", {}).get("applied")),
    )


def _maybe_log_p1a2_shadow(
    team_a: str,
    team_b: str,
    *,
    prediction_mode: str,
    as_of: str | None,
    neutral: bool,
    match_importance: str,
    live_overlay_enabled: bool | None,
) -> None:
    """Compute an invisible shadow observation without mutating public output."""
    from backend.services.p1a_2_prediction_service import predict_p1a2_shadow, shadow_enabled

    if not shadow_enabled() or prediction_mode != PredictionMode.PRE_MATCH.value:
        return
    try:
        shadow = predict_p1a2_shadow(
            team_a,
            team_b,
            prediction_mode=prediction_mode,
            as_of=as_of,
            neutral=neutral,
            match_importance=match_importance,
            live_overlay_enabled=live_overlay_enabled,
        )
        logger.info(
            "p1a2_shadow team_a=%s team_b=%s as_of=%s p_home=%.6f p_draw=%.6f p_away=%.6f",
            team_a,
            team_b,
            shadow["as_of"],
            shadow["prob_home_win"],
            shadow["prob_draw"],
            shadow["prob_away_win"],
        )
    except Exception as error:
        logger.warning("p1a2_shadow_skipped error=%s", type(error).__name__)


def build_match_prediction_payload(*args: Any, **kwargs: Any) -> dict[str, Any]:
    """Return MatchDistribution plus backwards-compatible API fields."""
    distribution = predict_match_distribution(*args, **kwargs)
    predicted_result = str(distribution.sources.get("predicted_result") or _predicted_result(distribution))
    prediction_label = distribution.sources.get("prediction_label") or _prediction_label_for_result(
        distribution,
        predicted_result,
    )
    confidence = _nullable_float(distribution.sources.get("confidence"))
    if confidence is None:
        confidence = max(distribution.p_home_win, distribution.p_draw, distribution.p_away_win)
    payload = distribution.to_dict()
    payload.update(
        {
            "model_name": "WeightedSoftmaxEloFormModel",
            "model_family": "v4_1_draw_recalibrated_p2f_plus_p3h_goals",
            "model_version": distribution.model_version,
            "1x2_model_version": distribution.sources.get("1x2_model_version"),
            "scoreline_model_version": distribution.sources.get("scoreline_model_version"),
            "goal_model_version": distribution.sources.get("goal_model_version"),
            "tournament_engine_version": distribution.sources.get("tournament_engine_version"),
            "most_likely_score": distribution.sources.get("most_likely_score"),
            "top_scorelines": distribution.sources.get("top_scorelines", []),
            "total_expected_goals": (
                round(distribution.expected_goals_home + distribution.expected_goals_away, 4)
                if distribution.expected_goals_home is not None
                and distribution.expected_goals_away is not None
                else None
            ),
            "rating_column_used": distribution.sources.get("rating_column_used"),
            "predicted_result": predicted_result,
            "prediction_label": prediction_label,
            "confidence": round(confidence, 4),
            "argmax_result": distribution.sources.get("argmax_result"),
            "argmax_label": distribution.sources.get("argmax_label"),
            "argmax_confidence": distribution.sources.get("argmax_confidence"),
            "decision_policy": distribution.sources.get("decision_policy"),
            "decision_policy_version": distribution.sources.get("decision_policy_version"),
            "decision_rule": distribution.sources.get("decision_rule"),
            "decision_elo_segment": distribution.sources.get("decision_elo_segment"),
            "decision_draw_threshold": distribution.sources.get("decision_draw_threshold"),
            "p2f_promoted_to_production": distribution.sources.get("p2f_promoted_to_production"),
            "base_poisson_model_version": distribution.sources.get("base_poisson_model_version"),
            "p3g_source_model_version": distribution.sources.get("p3g_source_model_version"),
            "goal_derived_1x2": distribution.sources.get("goal_derived_1x2"),
            "goal_derived_1x2_usage": distribution.sources.get("goal_derived_1x2_usage"),
            "over_under": distribution.sources.get("over_under"),
            "over_under_model_version": distribution.sources.get("over_under_model_version"),
            "prob_over_2_5": distribution.sources.get("prob_over_2_5"),
            "prob_under_2_5": distribution.sources.get("prob_under_2_5"),
            "p3h_parameters": distribution.sources.get("p3h_parameters"),
            "forecast_date": distribution.as_of,
            "probability_mode": distribution.sources.get("probability_mode"),
            "temperature": distribution.sources.get("temperature"),
            "draw_risk": distribution.sources.get("draw_risk"),
            "uncertainty_label": distribution.sources.get("uncertainty_label"),
            "v4_features": distribution.features,
            "v4_feature_summary": distribution.sources.get("feature_summary", {}),
            "wc2026_live_overlay": distribution.sources.get("live_overlay")
            or {
                "applied": distribution.overlay_applied,
                "source_cutoff": distribution.sources.get("live_overlay_source_cutoff"),
            },
            "calibration_note": (
                "Temperature scaling and P2F are applied to the v4.1 1X2 distribution; "
                "P3H supplies scorelines, xG and Over/Under only."
            ),
            "methodology_note": (
                "v4.1 draw-recalibrated probabilities plus the P2F heuristic serve 1X2; "
                "P3H supplies stabilized goal lambdas, likely scorelines, tournament "
                "score matrices and Over/Under. 1X2 derived from goals is diagnostic only."
            ),
            "disclaimer": "Probabilistic estimate; it does not guarantee sporting results.",
        }
    )
    return payload


def _nullable_float(value: Any) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _predicted_result(distribution: MatchDistribution) -> str:
    values = [distribution.p_home_win, distribution.p_draw, distribution.p_away_win]
    return ["home_win", "draw", "away_win"][values.index(max(values))]


def _prediction_label(distribution: MatchDistribution) -> str:
    result = _predicted_result(distribution)
    return _prediction_label_for_result(distribution, result)


def _prediction_label_for_result(distribution: MatchDistribution, result: str) -> str:
    if result == "home_win":
        return distribution.home_team
    if result == "away_win":
        return distribution.away_team
    return "Empate"
