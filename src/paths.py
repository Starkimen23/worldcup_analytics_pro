"""Portable project paths based on the repository location."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
EXTERNAL_DATA_DIR = DATA_DIR / "external"
FIFA_EXTERNAL_DIR = EXTERNAL_DATA_DIR / "fifa"
TEAM_FORM_EXTERNAL_DIR = EXTERNAL_DATA_DIR / "team_form"
SCRAPERFC_EXTERNAL_DIR = EXTERNAL_DATA_DIR / "scraperfc"
STATSBOMB_EXTERNAL_DIR = EXTERNAL_DATA_DIR / "statsbomb"
TRANSFERMARKT_EXTERNAL_DIR = EXTERNAL_DATA_DIR / "transfermarkt"
API_FOOTBALL_EXTERNAL_DIR = EXTERNAL_DATA_DIR / "api_football"
RATINGS_DATA_DIR = DATA_DIR / "ratings"
REPORTS_DIR = DATA_DIR / "reports"
EXPORTS_DIR = REPORTS_DIR / "exports"
SCENARIOS_DATA_DIR = DATA_DIR / "scenarios"
FEEDBACK_DATA_DIR = DATA_DIR / "feedback"
ENRICHMENT_DATA_DIR = PROCESSED_DATA_DIR / "enrichment"
LIVE_DATA_DIR = PROCESSED_DATA_DIR / "live"
PROCESSED_REPORTS_DIR = PROCESSED_DATA_DIR / "reports"
DIAGNOSTICS_DATA_DIR = PROCESSED_DATA_DIR / "diagnostics"


def ensure_directories() -> None:
    """Create project data directories if they do not exist."""
    for directory in (
        DATA_DIR,
        RAW_DATA_DIR,
        PROCESSED_DATA_DIR,
        EXTERNAL_DATA_DIR,
        FIFA_EXTERNAL_DIR,
        TEAM_FORM_EXTERNAL_DIR,
        SCRAPERFC_EXTERNAL_DIR,
        STATSBOMB_EXTERNAL_DIR,
        TRANSFERMARKT_EXTERNAL_DIR,
        API_FOOTBALL_EXTERNAL_DIR,
        RATINGS_DATA_DIR,
        REPORTS_DIR,
        EXPORTS_DIR,
        SCENARIOS_DATA_DIR,
        FEEDBACK_DATA_DIR,
        ENRICHMENT_DATA_DIR,
        LIVE_DATA_DIR,
        PROCESSED_REPORTS_DIR,
        DIAGNOSTICS_DATA_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)
