from __future__ import annotations

from pathlib import Path

from frontend.streamlit_app.config import DEFAULT_API_BASE_URL, get_api_base_url
from scripts.check_beta_ready import _is_valid_jwt_secret, _warnings
from scripts.check_deploy_ready import check_deploy_readiness


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_frontend_config_uses_fallback_api_base_url(monkeypatch):
    monkeypatch.delenv("API_BASE_URL", raising=False)

    assert get_api_base_url() == DEFAULT_API_BASE_URL


def test_frontend_config_uses_environment_api_base_url(monkeypatch):
    monkeypatch.setenv("API_BASE_URL", "https://api.example.com/")

    assert get_api_base_url() == "https://api.example.com"


def test_env_example_exists_and_has_deploy_variables():
    env_example = PROJECT_ROOT / ".env.example"
    text = env_example.read_text(encoding="utf-8")

    assert env_example.exists()
    assert "APP_ENV=development" in text
    assert "API_BASE_URL=http://127.0.0.1:8000" in text
    assert "STREAMLIT_SERVER_PORT=8501" in text
    assert "MAX_API_TOURNAMENTS=1000" in text


def test_docker_files_exist():
    assert (PROJECT_ROOT / "Dockerfile.backend").exists()
    assert (PROJECT_ROOT / "Dockerfile.frontend").exists()
    assert (PROJECT_ROOT / "docker-compose.yml").exists()
    assert (PROJECT_ROOT / ".dockerignore").exists()


def test_dockerignore_excludes_frontend_build_artifacts():
    text = (PROJECT_ROOT / ".dockerignore").read_text(encoding="utf-8")

    assert "frontend/react_app/node_modules/" in text
    assert "frontend/react_app/.next/" in text


def test_critical_deploy_files_exist():
    critical_files = [
        "data/processed/ratings/team_model_ratings.csv",
        "data/scenarios/sample_world_cup_2026_48_teams.csv",
        "backend/api/main.py",
        "frontend/streamlit_app/app.py",
        "docs/deployment.md",
    ]

    for file_path in critical_files:
        assert (PROJECT_ROOT / file_path).exists()


def test_check_deploy_readiness_returns_report():
    report = check_deploy_readiness()

    assert {"deploy_ready", "missing_files", "import_errors", "warnings"}.issubset(report)
    assert isinstance(report["deploy_ready"], bool)
    assert isinstance(report["missing_files"], list)
    assert isinstance(report["import_errors"], list)


def test_check_deploy_readiness_api_base_url_fallback():
    report = check_deploy_readiness()

    assert report["api_base_url_fallback"] == "http://127.0.0.1:8000"


def test_beta_readiness_allows_public_custom_cors_origin():
    warnings = _warnings(
        "https://api-wc2026.draftanalytica.com",
        "https://wc2026.draftanalytica.com,http://localhost:3000",
    )

    assert "CORS_ALLOWED_ORIGINS has local origins only. Add your public frontend tunnel URL before sharing." not in warnings


def test_beta_readiness_rejects_placeholder_jwt_secret():
    assert _is_valid_jwt_secret("change-me-use-a-long-random-secret") is False
    assert _is_valid_jwt_secret("test-secret-for-private-beta-auth-123") is True
