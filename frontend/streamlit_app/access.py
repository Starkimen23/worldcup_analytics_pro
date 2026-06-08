"""Mock product access rules for Streamlit prototyping."""

from __future__ import annotations


PLANS = ["Free", "Basic", "Pro", "Admin"]

FEATURES = {
    "view_dashboard": ["Free", "Basic", "Pro", "Admin"],
    "view_rankings": ["Free", "Basic", "Pro", "Admin"],
    "team_intelligence": ["Basic", "Pro", "Admin"],
    "match_center": ["Basic", "Pro", "Admin"],
    "match_prediction": ["Basic", "Pro", "Admin"],
    "match_simulation": ["Pro", "Admin"],
    "world_cup_simulation": ["Pro", "Admin"],
    "custom_scenario_builder": ["Pro", "Admin"],
    "download_reports": ["Pro", "Admin"],
    "advanced_reports": ["Pro", "Admin"],
    "admin_tools": ["Admin"],
}


def get_default_plan() -> str:
    """Use Pro by default during development to avoid blocking iteration."""

    return "Pro"


def normalize_plan(plan: str | None) -> str:
    if plan in PLANS:
        return plan
    return get_default_plan()


def can_access(feature: str, plan: str) -> bool:
    normalized_plan = normalize_plan(plan)
    return normalized_plan in FEATURES.get(feature, [])


def get_available_features(plan: str) -> list[str]:
    normalized_plan = normalize_plan(plan)
    return [feature for feature in FEATURES if can_access(feature, normalized_plan)]


def get_locked_features(plan: str) -> list[str]:
    normalized_plan = normalize_plan(plan)
    return [feature for feature in FEATURES if not can_access(feature, normalized_plan)]


def get_upgrade_message(feature: str) -> str:
    allowed_plans = FEATURES.get(feature, [])
    if not allowed_plans:
        return "Esta función no está disponible en el mock actual del producto."
    required_plan = allowed_plans[0]
    plan_labels = {"Free": "Gratis", "Basic": "Básico", "Pro": "Pro", "Admin": "Admin"}
    return (
        f"Esta función está disponible desde {plan_labels.get(required_plan, required_plan)}. "
        "La selección de plan es simulada para prototipado; no hay cobros ni autenticación real."
    )
