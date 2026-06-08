"""Check whether the local private beta is ready to share through a tunnel."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.paths import DATA_DIR

ROOT_ENV_FILES = [PROJECT_ROOT / ".env", PROJECT_ROOT / ".env.example"]
FRONTEND_ENV_FILES = [
    PROJECT_ROOT / "frontend" / "react_app" / ".env.local",
    PROJECT_ROOT / "frontend" / "react_app" / ".env.example",
]
BETA_USERS_PATH = DATA_DIR / "beta_users.json"
FEEDBACK_DIR = DATA_DIR / "feedback"


def check_beta_readiness() -> dict[str, Any]:
    """Return a readiness report for temporary beta sharing."""
    root_env = _merged_env(ROOT_ENV_FILES)
    frontend_env = _merged_env(FRONTEND_ENV_FILES)
    backend_url = root_env.get("API_BASE_URL") or "http://localhost:8000"
    api_base_url = frontend_env.get("NEXT_PUBLIC_API_BASE_URL")
    users = _load_users(BETA_USERS_PATH)
    feedback_check = _check_feedback_storage(FEEDBACK_DIR)
    jwt_secret = root_env.get("JWT_SECRET_KEY", "")
    checks = {
        "backend_health": _check_backend_health(backend_url),
        "frontend_api_base_url": {
            "ok": bool(api_base_url),
            "value": api_base_url,
            "message": "NEXT_PUBLIC_API_BASE_URL found." if api_base_url else "NEXT_PUBLIC_API_BASE_URL is missing.",
        },
        "beta_auth_enabled_configured": {
            "ok": "BETA_AUTH_ENABLED" in root_env,
            "value": root_env.get("BETA_AUTH_ENABLED"),
            "message": "BETA_AUTH_ENABLED configured." if "BETA_AUTH_ENABLED" in root_env else "BETA_AUTH_ENABLED is missing.",
        },
        "jwt_secret_key_configured": {
            "ok": _is_valid_jwt_secret(jwt_secret),
            "message": (
                "JWT_SECRET_KEY is configured for private beta."
                if _is_valid_jwt_secret(jwt_secret)
                else "Set JWT_SECRET_KEY to a long non-placeholder secret before sharing the beta."
            ),
        },
        "cors_allowed_origins_configured": {
            "ok": bool(root_env.get("CORS_ALLOWED_ORIGINS")),
            "value": root_env.get("CORS_ALLOWED_ORIGINS"),
            "message": "CORS_ALLOWED_ORIGINS configured." if root_env.get("CORS_ALLOWED_ORIGINS") else "CORS_ALLOWED_ORIGINS is missing.",
        },
        "beta_users_file": {
            "ok": BETA_USERS_PATH.exists(),
            "path": str(BETA_USERS_PATH),
            "message": "data/beta_users.json exists." if BETA_USERS_PATH.exists() else "Create beta users with scripts/create_beta_user.py.",
        },
        "beta_users_count": {
            "ok": len(users) > 0,
            "count": len(users),
            "message": "At least one beta user exists." if users else "No beta users found.",
        },
        "feedback_storage": feedback_check,
    }
    warnings = _warnings(api_base_url, root_env.get("CORS_ALLOWED_ORIGINS", ""))
    return {
        "beta_ready": all(item["ok"] for item in checks.values()),
        "backend_url_checked": backend_url,
        "checks": checks,
        "warnings": warnings,
        "next_steps": _next_steps(checks),
    }


def _check_backend_health(backend_url: str) -> dict[str, Any]:
    url = f"{backend_url.rstrip('/')}/health"
    try:
        with urllib.request.urlopen(url, timeout=5) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return {
            "ok": response.status == 200,
            "url": url,
            "status_code": response.status,
            "payload_status": payload.get("status"),
            "message": "Backend /health responded.",
        }
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
        return {
            "ok": False,
            "url": url,
            "message": f"Backend /health unavailable: {error}",
        }


def _check_feedback_storage(path: Path) -> dict[str, Any]:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return {
            "ok": True,
            "path": str(path),
            "message": "Feedback storage can be created/written.",
        }
    except OSError as error:
        return {
            "ok": False,
            "path": str(path),
            "message": f"Feedback storage is not writable: {error}",
        }


def _load_users(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []
    return data if isinstance(data, list) else []


def _merged_env(files: list[Path]) -> dict[str, str]:
    values: dict[str, str] = {}
    for path in reversed(files):
        values.update(_parse_env_file(path))
    values.update({key: value for key, value in os.environ.items() if value is not None})
    return values


def _parse_env_file(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def _warnings(api_base_url: str | None, cors_origins: str) -> list[str]:
    warnings = []
    if api_base_url and _is_local_url(api_base_url):
        warnings.append(
            "NEXT_PUBLIC_API_BASE_URL points to localhost. For friends outside your PC, replace it with the public backend tunnel URL."
        )
    if "*" in cors_origins:
        warnings.append("CORS_ALLOWED_ORIGINS contains '*'. Do not use open CORS for beta/production.")
    cors_values = [origin.strip() for origin in cors_origins.split(",") if origin.strip()]
    public_origins = [origin for origin in cors_values if not _is_local_url(origin)]
    if cors_origins and not public_origins:
        warnings.append(
            "CORS_ALLOWED_ORIGINS has local origins only. Add your public frontend tunnel URL before sharing."
        )
    return warnings


def _is_valid_jwt_secret(secret: str) -> bool:
    normalized = secret.strip().lower()
    if len(secret.strip()) < 32:
        return False
    return not normalized.startswith(("change-me", "replace-me", "your-secret"))


def _is_local_url(value: str) -> bool:
    parsed = urlparse(value)
    hostname = (parsed.hostname or value).lower()
    return hostname in {"localhost", "127.0.0.1", "0.0.0.0"} or hostname.startswith("192.168.")


def _next_steps(checks: dict[str, dict[str, Any]]) -> list[str]:
    steps = []
    if not checks["backend_health"]["ok"]:
        steps.append("Start FastAPI: uvicorn backend.api.main:app --reload")
    if not checks["beta_users_count"]["ok"]:
        steps.append('Create a user: python scripts/create_beta_user.py --username beta1 --display-name "Usuario Beta 1" --role beta')
    if not checks["frontend_api_base_url"]["ok"]:
        steps.append("Set NEXT_PUBLIC_API_BASE_URL in frontend/react_app/.env.local")
    if not checks["jwt_secret_key_configured"]["ok"]:
        steps.append("Set JWT_SECRET_KEY to a long random non-placeholder value.")
    if not checks["cors_allowed_origins_configured"]["ok"]:
        steps.append("Set CORS_ALLOWED_ORIGINS in your backend environment.")
    return steps


def main() -> None:
    print(json.dumps(check_beta_readiness(), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
