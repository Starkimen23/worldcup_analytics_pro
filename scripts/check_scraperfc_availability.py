"""Check ScraperFC availability without scraping."""

from __future__ import annotations

import importlib
import inspect


def check_scraperfc_availability() -> dict:
    """Return ScraperFC diagnostic status without network activity."""
    try:
        module = importlib.import_module("ScraperFC")
    except Exception as error:
        return {
            "installed": False,
            "version": None,
            "providers": [],
            "required_provider_status": "missing_package",
            "message": f"ScraperFC is not importable: {error}",
        }
    version = getattr(module, "__version__", None)
    providers = []
    for name, value in inspect.getmembers(module):
        if inspect.isclass(value) and not name.startswith("_"):
            providers.append(name)
    provider_text = " ".join(providers).lower()
    has_xg_candidate = any(token in provider_text for token in ["understat", "fbref", "fotmob", "wyscout"])
    has_market_candidate = any(token in provider_text for token in ["transfer", "market"])
    return {
        "installed": True,
        "version": version,
        "providers": providers,
        "required_provider_status": "available" if (has_xg_candidate or has_market_candidate) else "no_known_xg_market_provider_detected",
        "message": "ScraperFC imported successfully. Provider-specific ingestion still requires a stable adapter.",
    }


def main() -> None:
    status = check_scraperfc_availability()
    print("ScraperFC availability")
    for key, value in status.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()

