from __future__ import annotations

from pathlib import Path
import sys

STREAMLIT_APP_DIR = Path(__file__).resolve().parents[1] / "frontend" / "streamlit_app"
if str(STREAMLIT_APP_DIR) not in sys.path:
    sys.path.insert(0, str(STREAMLIT_APP_DIR))

from access import (  # noqa: E402
    can_access,
    get_available_features,
    get_default_plan,
    get_locked_features,
    normalize_plan,
)


def test_normalize_plan_none_returns_default():
    assert normalize_plan(None) == get_default_plan()


def test_normalize_plan_invalid_returns_default():
    assert normalize_plan("Enterprise") == get_default_plan()


def test_access_rules_by_plan():
    assert can_access("view_dashboard", "Free") is True
    assert can_access("team_intelligence", "Free") is False
    assert can_access("team_intelligence", "Basic") is True
    assert can_access("match_center", "Free") is False
    assert can_access("match_center", "Basic") is True
    assert can_access("match_prediction", "Free") is False
    assert can_access("match_prediction", "Basic") is True
    assert can_access("match_simulation", "Basic") is False
    assert can_access("match_simulation", "Pro") is True
    assert can_access("world_cup_simulation", "Pro") is True
    assert can_access("custom_scenario_builder", "Basic") is False
    assert can_access("custom_scenario_builder", "Pro") is True
    assert can_access("advanced_reports", "Basic") is False
    assert can_access("advanced_reports", "Pro") is True
    assert can_access("admin_tools", "Pro") is False
    assert can_access("admin_tools", "Admin") is True


def test_get_available_features():
    features = get_available_features("Basic")

    assert "view_dashboard" in features
    assert "match_prediction" in features
    assert "match_simulation" not in features


def test_get_locked_features():
    locked = get_locked_features("Free")

    assert "match_prediction" in locked
    assert "download_reports" in locked
    assert "view_rankings" not in locked
