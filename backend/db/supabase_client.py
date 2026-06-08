"""Backend-only Supabase admin client."""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Any

try:  # pragma: no cover - import availability is covered by runtime checks.
    from supabase import Client, create_client
except Exception:  # pragma: no cover
    Client = Any  # type: ignore[assignment]
    create_client = None  # type: ignore[assignment]


class SupabaseConfigError(RuntimeError):
    """Raised when the backend cannot create or use the Supabase admin client."""


@lru_cache(maxsize=1)
def get_supabase_admin_client() -> Client:
    """Return a Supabase client using the backend-only service role key."""
    if create_client is None:
        raise SupabaseConfigError(
            "Supabase SDK is not installed. Install backend dependencies with "
            "`pip install supabase passlib[bcrypt]`."
        )

    url = os.getenv("SUPABASE_URL", "").strip()
    service_role_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    missing = [
        name
        for name, value in {
            "SUPABASE_URL": url,
            "SUPABASE_SERVICE_ROLE_KEY": service_role_key,
        }.items()
        if not value
    ]
    if missing:
        raise SupabaseConfigError(
            "Supabase admin client is not configured. Missing backend env vars: "
            + ", ".join(missing)
            + "."
        )

    return create_client(url, service_role_key)


def reset_supabase_admin_client_cache() -> None:
    """Clear the cached client, mainly for tests and local config reloads."""
    get_supabase_admin_client.cache_clear()
