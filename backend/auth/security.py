"""Security helpers for private beta auth.

Uses passlib/bcrypt when installed, with a PBKDF2 fallback so local tests do not
depend on optional binary packages.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from types import SimpleNamespace
from typing import Any

try:  # pragma: no cover - compatibility shim for passlib 1.7.x + bcrypt 4.x.
    import bcrypt as _bcrypt_backend

    if not hasattr(_bcrypt_backend, "__about__"):
        _bcrypt_backend.__about__ = SimpleNamespace(  # type: ignore[attr-defined]
            __version__=getattr(_bcrypt_backend, "__version__", "unknown")
        )
except Exception:  # pragma: no cover
    pass

try:  # pragma: no cover - depends on optional local installation.
    from passlib.context import CryptContext
except Exception:  # pragma: no cover
    CryptContext = None

PBKDF2_ITERATIONS = 260_000
JWT_ALGORITHM = "HS256"
DEFAULT_JWT_SECRET = "change-me"
PLACEHOLDER_JWT_SECRET_PREFIXES = ("change-me", "replace-me", "your-secret")

_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto") if CryptContext else None


def hash_password(password: str) -> str:
    """Hash a password with passlib bcrypt without storing plain text."""
    if _pwd_context:
        return _pwd_context.hash(password)
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        PBKDF2_ITERATIONS,
    ).hex()
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${digest}"


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a bcrypt hash, with temporary support for legacy PBKDF2 hashes."""
    if not password_hash:
        return False
    if _pwd_context and not password_hash.startswith("pbkdf2_sha256$"):
        return bool(_pwd_context.verify(password, password_hash))
    try:
        scheme, iterations, salt, digest = password_hash.split("$", 3)
    except ValueError:
        return False
    if scheme != "pbkdf2_sha256":
        return False
    candidate = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        int(iterations),
    ).hex()
    return hmac.compare_digest(candidate, digest)


def password_needs_rehash(password_hash: str) -> bool:
    """Return whether a stored hash should be upgraded to current bcrypt."""
    if not password_hash:
        return True
    if password_hash.startswith("pbkdf2_sha256$"):
        return True
    if not _pwd_context:
        return False
    try:
        return bool(_pwd_context.needs_update(password_hash))
    except Exception:
        return False


def create_access_token(user: dict[str, Any], expires_minutes: int | None = None) -> str:
    """Create a compact HS256 JWT."""
    expires_minutes = expires_minutes or int(os.getenv("JWT_EXPIRE_MINUTES", "1440"))
    now = int(time.time())
    payload = {
        "sub": user["username"],
        "user_id": user.get("user_id") or user.get("id"),
        "username": user["username"],
        "display_name": user.get("display_name", user["username"]),
        "role": user.get("role", "beta"),
        "plan": user.get("plan", "premium"),
        "plan_status": user.get("plan_status", "active"),
        "access_expires_at": user.get("access_expires_at"),
        "iat": now,
        "exp": now + expires_minutes * 60,
    }
    header = {"alg": JWT_ALGORITHM, "typ": "JWT"}
    signing_input = f"{_b64_json(header)}.{_b64_json(payload)}"
    signature = _sign(signing_input)
    return f"{signing_input}.{signature}"


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate HS256 JWT."""
    try:
        header_b64, payload_b64, signature = token.split(".", 2)
    except ValueError as exc:
        raise ValueError("Invalid token format.") from exc
    signing_input = f"{header_b64}.{payload_b64}"
    if not hmac.compare_digest(_sign(signing_input), signature):
        raise ValueError("Invalid token signature.")
    payload = json.loads(_b64_decode(payload_b64).decode("utf-8"))
    if int(payload.get("exp", 0)) < int(time.time()):
        raise ValueError("Token expired.")
    return payload


def _secret() -> bytes:
    secret = os.getenv("JWT_SECRET_KEY", "").strip()
    if _beta_auth_enabled() and _is_placeholder_secret(secret):
        raise RuntimeError(
            "JWT_SECRET_KEY must be configured with a non-placeholder value when BETA_AUTH_ENABLED=true."
        )
    return (secret or DEFAULT_JWT_SECRET).encode("utf-8")


def _beta_auth_enabled() -> bool:
    return os.getenv("BETA_AUTH_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}


def _is_placeholder_secret(secret: str) -> bool:
    normalized = secret.strip().lower()
    return not normalized or any(normalized.startswith(prefix) for prefix in PLACEHOLDER_JWT_SECRET_PREFIXES)


def _sign(value: str) -> str:
    digest = hmac.new(_secret(), value.encode("utf-8"), hashlib.sha256).digest()
    return _b64(digest)


def _b64_json(payload: dict[str, Any]) -> str:
    return _b64(json.dumps(payload, separators=(",", ":")).encode("utf-8"))


def _b64(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _b64_decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)
