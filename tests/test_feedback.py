from fastapi.testclient import TestClient

from backend.api.main import app
from backend.auth.security import create_access_token
from backend.feedback import storage


client = TestClient(app)


def _setup(monkeypatch, tmp_path):
    feedback_path = tmp_path / "feedback.jsonl"
    monkeypatch.setattr(storage, "FEEDBACK_PATH", feedback_path)
    return feedback_path


def _token(username: str, role: str = "beta") -> str:
    return create_access_token(
        {
            "user_id": f"test-{username}",
            "username": username,
            "display_name": username,
            "role": role,
            "plan": "admin" if role == "admin" else "pro",
            "plan_status": "active",
            "access_expires_at": None,
        }
    )


def test_feedback_is_saved(monkeypatch, tmp_path) -> None:
    feedback_path = _setup(monkeypatch, tmp_path)
    monkeypatch.setenv("BETA_AUTH_ENABLED", "true")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-for-private-beta-auth-123")
    token = _token("beta1")

    response = client.post(
        "/feedback",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "page": "simulator",
            "type": "suggestion",
            "message": "Me gustaria ver mas explicacion de upsets.",
            "rating": 4,
        },
    )

    assert response.status_code == 200
    assert feedback_path.exists()
    assert "beta1" in feedback_path.read_text(encoding="utf-8")


def test_feedback_admin_only(monkeypatch, tmp_path) -> None:
    _setup(monkeypatch, tmp_path)
    monkeypatch.setenv("BETA_AUTH_ENABLED", "true")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-for-private-beta-auth-123")
    beta_token = _token("beta1")
    admin_token = _token("harold", role="admin")

    beta_response = client.get("/feedback", headers={"Authorization": f"Bearer {beta_token}"})
    admin_response = client.get("/feedback", headers={"Authorization": f"Bearer {admin_token}"})

    assert beta_response.status_code == 403
    assert admin_response.status_code == 200
