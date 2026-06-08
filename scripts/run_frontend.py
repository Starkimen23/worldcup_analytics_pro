"""Run the Streamlit frontend locally with development defaults."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def main() -> int:
    project_root = Path(__file__).resolve().parents[1]
    port = os.getenv("STREAMLIT_SERVER_PORT", "8501")
    command = [
        sys.executable,
        "-m",
        "streamlit",
        "run",
        "frontend/streamlit_app/app.py",
        "--server.port",
        port,
    ]
    return subprocess.call(command, cwd=project_root)


if __name__ == "__main__":
    raise SystemExit(main())
