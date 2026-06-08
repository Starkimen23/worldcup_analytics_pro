"""Run the FastAPI backend locally with development defaults."""

from __future__ import annotations

import os

import uvicorn


def main() -> int:
    host = os.getenv("API_HOST", "127.0.0.1")
    port = int(os.getenv("API_PORT", "8000"))
    uvicorn.run(
        "backend.api.main:app",
        host=host,
        port=port,
        reload=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
