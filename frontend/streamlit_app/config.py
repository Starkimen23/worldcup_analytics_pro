"""Configuration helpers for the Streamlit technical MVP."""

from __future__ import annotations

import os


DEFAULT_API_BASE_URL = "http://127.0.0.1:8000"


def get_api_base_url() -> str:
    """Return the configured API base URL without a trailing slash."""

    return os.getenv("API_BASE_URL", DEFAULT_API_BASE_URL).rstrip("/")
