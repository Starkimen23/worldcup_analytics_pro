"""Cloudflare R2 S3-compatible client configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

try:  # pragma: no cover - runtime availability is exercised through helpers.
    import boto3
except Exception:  # pragma: no cover
    boto3 = None  # type: ignore[assignment]


class R2ConfigError(RuntimeError):
    """Raised when R2 was requested but is not configured safely."""


@dataclass(frozen=True)
class R2Config:
    account_id: str
    access_key_id: str
    secret_access_key: str
    bucket_data: str
    bucket_assets: str
    endpoint_url_override: str | None = None
    public_base_url: str | None = None

    @property
    def endpoint_url(self) -> str:
        if self.endpoint_url_override:
            return self.endpoint_url_override
        return f"https://{self.account_id}.r2.cloudflarestorage.com"

    def bucket_name(self, logical_bucket: str) -> str:
        key = str(logical_bucket or "").strip().lower()
        if key == "data":
            return self.bucket_data
        if key == "assets":
            return self.bucket_assets
        raise R2ConfigError("Logical bucket must be 'data' or 'assets'.")


def load_r2_config(*, required: bool = True) -> R2Config | None:
    """Load backend-only R2 credentials without exposing their values."""
    bucket_name = os.getenv("R2_BUCKET_NAME", "").strip()
    values = {
        "R2_ACCOUNT_ID": os.getenv("R2_ACCOUNT_ID", "").strip(),
        "R2_ACCESS_KEY_ID": os.getenv("R2_ACCESS_KEY_ID", "").strip(),
        "R2_SECRET_ACCESS_KEY": os.getenv("R2_SECRET_ACCESS_KEY", "").strip(),
        "R2_BUCKET_DATA": os.getenv("R2_BUCKET_DATA", "").strip() or bucket_name,
        "R2_BUCKET_ASSETS": os.getenv("R2_BUCKET_ASSETS", "").strip() or bucket_name,
    }
    missing = [name for name, value in values.items() if not value]
    if missing:
        if not required:
            return None
        raise R2ConfigError("Missing R2 environment variables: " + ", ".join(missing))
    endpoint_url = os.getenv("R2_ENDPOINT_URL", "").strip().rstrip("/") or None
    public_base_url = os.getenv("R2_PUBLIC_BASE_URL", "").strip().rstrip("/") or None
    return R2Config(
        account_id=values["R2_ACCOUNT_ID"],
        access_key_id=values["R2_ACCESS_KEY_ID"],
        secret_access_key=values["R2_SECRET_ACCESS_KEY"],
        bucket_data=values["R2_BUCKET_DATA"],
        bucket_assets=values["R2_BUCKET_ASSETS"],
        endpoint_url_override=endpoint_url,
        public_base_url=public_base_url,
    )


def is_r2_configured() -> bool:
    return load_r2_config(required=False) is not None


def create_r2_client(config: R2Config | None = None) -> Any:
    """Create a boto3 S3 client using Cloudflare's required ``auto`` region."""
    if boto3 is None:
        raise R2ConfigError("boto3 is required for Cloudflare R2 support.")
    config = config or load_r2_config(required=True)
    assert config is not None
    return boto3.client(
        service_name="s3",
        endpoint_url=config.endpoint_url,
        aws_access_key_id=config.access_key_id,
        aws_secret_access_key=config.secret_access_key,
        region_name="auto",
    )
