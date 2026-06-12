import hashlib
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from backend.api.main import app
from backend.api.routes import simulations as simulation_routes
from backend.auth import beta_users, password_reset, supabase_users
from backend.auth.beta_users import save_beta_users
from backend.auth.security import create_access_token, decode_access_token, hash_password


client = TestClient(app)


class FakeSupabaseClient:
    def __init__(self, rows):
        self.rows = rows
        self.updates = []

    def table(self, table_name):
        assert table_name == "app_users"
        return FakeSupabaseQuery(self)


class FakeSupabaseQuery:
    def __init__(self, client):
        self.client = client
        self.operation = "select"
        self.filters = {}
        self.payload = {}

    def select(self, _columns):
        self.operation = "select"
        return self

    def update(self, payload):
        self.operation = "update"
        self.payload = payload
        return self

    def eq(self, key, value):
        self.filters[key] = value
        return self

    def limit(self, _limit):
        return self

    def execute(self):
        if self.operation == "select":
            username = self.filters.get("username")
            data = [row for row in self.client.rows if row.get("username") == username]
            return SimpleNamespace(data=data[:1])
        if self.operation == "update":
            row_id = self.filters.get("id")
            for row in self.client.rows:
                if row.get("id") == row_id:
                    row.update(self.payload)
                    self.client.updates.append(dict(self.payload))
                    return SimpleNamespace(data=[row])
            return SimpleNamespace(data=[])
        raise AssertionError(f"Unsupported fake Supabase operation: {self.operation}")


def _future_expiry() -> str:
    return (datetime.now(UTC) + timedelta(days=30)).isoformat()


def _app_user(password_hash: str | None = None, **overrides):
    user = {
        "id": "11111111-1111-1111-1111-111111111111",
        "username": "beta1",
        "email": "beta1@example.com",
        "display_name": "Usuario Beta 1",
        "role": "beta",
        "plan": "pro",
        "plan_status": "active",
        "access_expires_at": _future_expiry(),
        "password_hash": password_hash or hash_password("correct-password"),
        "last_login_at": None,
    }
    user.update(overrides)
    return user


def _patch_supabase(monkeypatch, rows):
    fake = FakeSupabaseClient(rows)
    monkeypatch.setattr(supabase_users, "get_supabase_admin_client", lambda: fake)
    return fake


def _legacy_pbkdf2_hash(password: str) -> str:
    salt = "testsalt"
    iterations = 260_000
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations,
    ).hex()
    return f"pbkdf2_sha256${iterations}${salt}${digest}"


def _setup_users(monkeypatch, tmp_path):
    users_path = tmp_path / "beta_users.json"
    monkeypatch.setattr(beta_users, "BETA_USERS_PATH", users_path)
    save_beta_users(
        [
            {
                "username": "beta1",
                "display_name": "Usuario Beta 1",
                "role": "beta",
                "password_hash": hash_password("correct-password"),
            },
            {
                "username": "harold",
                "display_name": "Harold",
                "role": "admin",
                "password_hash": hash_password("admin-password"),
            },
        ],
        path=users_path,
    )
    return users_path


def test_login_correct_returns_token(monkeypatch, tmp_path) -> None:
    fake = _patch_supabase(monkeypatch, [_app_user()])
    monkeypatch.setenv("BETA_AUTH_ENABLED", "true")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-for-private-beta-auth-123")

    response = client.post(
        "/auth/login",
        json={"username": "beta1", "password": "correct-password"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["access_token"]
    assert payload["user"]["username"] == "beta1"
    assert payload["user"]["user_id"] == "11111111-1111-1111-1111-111111111111"
    assert payload["user"]["plan"] == "pro"
    assert payload["user"]["plan_status"] == "active"
    assert "password" not in payload["user"]
    assert "password_hash" not in payload["user"]
    token_payload = decode_access_token(payload["access_token"])
    assert token_payload["user_id"] == "11111111-1111-1111-1111-111111111111"
    assert token_payload["plan"] == "pro"
    assert token_payload["role"] == "beta"
    assert fake.updates[-1]["last_login_at"]


def test_login_incorrect_fails(monkeypatch, tmp_path) -> None:
    _patch_supabase(monkeypatch, [_app_user()])
    monkeypatch.setenv("BETA_AUTH_ENABLED", "true")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-for-private-beta-auth-123")

    response = client.post(
        "/auth/login",
        json={"username": "beta1", "password": "wrong"},
    )

    assert response.status_code == 401


def test_login_rejects_inactive_plan(monkeypatch) -> None:
    _patch_supabase(monkeypatch, [_app_user(plan_status="expired")])
    monkeypatch.setenv("BETA_AUTH_ENABLED", "true")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-for-private-beta-auth-123")

    response = client.post(
        "/auth/login",
        json={"username": "beta1", "password": "correct-password"},
    )

    assert response.status_code == 403


def test_login_upgrades_legacy_hash_to_bcrypt(monkeypatch) -> None:
    fake = _patch_supabase(monkeypatch, [_app_user(password_hash=_legacy_pbkdf2_hash("correct-password"))])
    monkeypatch.setenv("BETA_AUTH_ENABLED", "true")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-for-private-beta-auth-123")

    response = client.post(
        "/auth/login",
        json={"username": "beta1", "password": "correct-password"},
    )

    assert response.status_code == 200
    assert fake.rows[0]["password_hash"].startswith("$2")


def test_auth_me_requires_token_when_enabled(monkeypatch, tmp_path) -> None:
    _setup_users(monkeypatch, tmp_path)
    monkeypatch.setenv("BETA_AUTH_ENABLED", "true")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-for-private-beta-auth-123")

    response = client.get("/auth/me")

    assert response.status_code == 401


def test_auth_me_uses_jwt_payload_without_local_beta_file(monkeypatch) -> None:
    monkeypatch.setenv("BETA_AUTH_ENABLED", "true")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-for-private-beta-auth-123")
    token = create_access_token(
        {
            "user_id": "11111111-1111-1111-1111-111111111111",
            "username": "beta1",
            "display_name": "Usuario Beta 1",
            "role": "beta",
            "plan": "pro",
            "plan_status": "active",
            "access_expires_at": _future_expiry(),
        }
    )

    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json()["username"] == "beta1"
    assert response.json()["plan"] == "pro"


def test_simulation_endpoint_respects_auth_when_enabled(monkeypatch, tmp_path) -> None:
    _setup_users(monkeypatch, tmp_path)
    monkeypatch.setenv("BETA_AUTH_ENABLED", "true")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-for-private-beta-auth-123")

    response = client.post(
        "/simulate/world-cup-2026/official",
        json={"n_tournaments": 1, "n_match_simulations": 1},
    )

    assert response.status_code == 401


def test_beta_disabled_does_not_break_existing_endpoint(monkeypatch) -> None:
    monkeypatch.setenv("BETA_AUTH_ENABLED", "false")

    def fake_simulate_world_cup_2026_official(**kwargs):
        return {
            "n_tournaments": kwargs["n_tournaments"],
            "model_version": kwargs["model_version"],
            "engine": kwargs["engine"],
            "champion_probabilities": {"France": 1.0},
            "most_common_champion": "France",
        }

    monkeypatch.setattr(
        simulation_routes,
        "simulate_world_cup_2026_official",
        fake_simulate_world_cup_2026_official,
    )

    response = client.post(
        "/simulate/world-cup-2026/official",
        json={"n_tournaments": 1, "n_match_simulations": 1},
    )

    assert response.status_code == 200
    assert response.json()["most_common_champion"] == "France"


def test_login_rejects_placeholder_jwt_secret_when_beta_enabled(monkeypatch, tmp_path) -> None:
    _patch_supabase(monkeypatch, [_app_user()])
    monkeypatch.setenv("BETA_AUTH_ENABLED", "true")
    monkeypatch.setenv("JWT_SECRET_KEY", "change-me")

    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY must be configured"):
        client.post(
            "/auth/login",
            json={"username": "beta1", "password": "correct-password"},
        )


def test_password_reset_updates_supabase_password_hash(monkeypatch, tmp_path) -> None:
    fake = _patch_supabase(monkeypatch, [_app_user()])
    monkeypatch.setattr(password_reset, "RESET_STORE_PATH", tmp_path / "password_reset_tokens.json")
    monkeypatch.setenv("PASSWORD_RESET_ALLOW_DEBUG_TOKEN", "true")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-for-private-beta-auth-123")

    request = client.post("/auth/password-reset/request", json={"identifier": "beta1"})

    assert request.status_code == 200
    reset_token = request.json()["debug_reset_token"]
    assert reset_token

    confirm = client.post(
        "/auth/password-reset/confirm",
        json={"token": reset_token, "new_password": "new-correct-password"},
    )

    assert confirm.status_code == 200
    assert confirm.json()["user"]["username"] == "beta1"
    assert fake.updates[-1]["password_hash"].startswith("$2")

    old_login = client.post("/auth/login", json={"username": "beta1", "password": "correct-password"})
    new_login = client.post("/auth/login", json={"username": "beta1", "password": "new-correct-password"})

    assert old_login.status_code == 401
    assert new_login.status_code == 200


def test_password_reset_unknown_user_is_generic(monkeypatch, tmp_path) -> None:
    _patch_supabase(monkeypatch, [])
    monkeypatch.setattr(password_reset, "RESET_STORE_PATH", tmp_path / "password_reset_tokens.json")
    monkeypatch.setenv("PASSWORD_RESET_ALLOW_DEBUG_TOKEN", "true")

    response = client.post("/auth/password-reset/request", json={"identifier": "missing-user"})

    assert response.status_code == 200
    assert response.json()["debug_reset_token"] is None
    assert not (tmp_path / "password_reset_tokens.json").exists()
