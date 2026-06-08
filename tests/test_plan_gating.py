from fastapi.testclient import TestClient

from backend.api.main import app
from backend.auth.plans import can_access_feature, get_active_plan

client = TestClient(app)


def test_plan_access_matrix() -> None:
    assert can_access_feature("free", "home") is True
    assert can_access_feature("free", "data_explorer") is False
    assert can_access_feature("premium", "data_explorer") is True
    assert can_access_feature("premium", "api_access") is False
    assert can_access_feature("pro", "api_access") is True
    assert can_access_feature("admin", "api_access") is True


def test_data_explorer_requires_premium_for_free_mock_plan() -> None:
    response = client.get("/data/matches/summary?page_size=1", headers={"X-Mock-Plan": "free"})

    assert response.status_code == 403
    assert response.json()["detail"]["required_plan"] == "premium"


def test_data_explorer_allows_default_premium_plan() -> None:
    response = client.get("/data/matches/summary?page_size=1")

    assert response.status_code == 200


def test_unknown_plan_falls_back_to_free(monkeypatch) -> None:
    monkeypatch.setenv("MOCK_PLAN", "enterprise")

    assert get_active_plan() == "free"
