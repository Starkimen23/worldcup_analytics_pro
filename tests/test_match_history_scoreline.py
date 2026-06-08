from fastapi.testclient import TestClient

from backend.api.main import app
from src.match_history import build_match_history_summary
from src.worldcup_data_loader import load_worldcup_csv

client = TestClient(app)


def test_match_history_summary_includes_scoreline() -> None:
    summary = build_match_history_summary(load_worldcup_csv("matches"))

    assert "scoreline" in summary.columns
    first = summary.iloc[0]
    assert first["scoreline"] in {"4–1", "4-1"}
    assert first["home_team"] == "France"
    assert first["away_team"] == "Mexico"


def test_match_history_endpoint_exposes_marcador() -> None:
    response = client.get("/data/matches/summary?page_size=3")

    assert response.status_code == 200
    payload = response.json()
    assert payload["rows"]
    assert "scoreline" in payload["rows"][0]
    assert payload["scoreline_source"]


def test_match_history_endpoint_filters_result_and_venue() -> None:
    response = client.get("/data/matches/summary?team=France&venue=home&result=Gana local&page_size=20")

    assert response.status_code == 200
    payload = response.json()
    assert payload["rows"]
    assert all(row["home_team"] == "France" for row in payload["rows"])
    assert all(row["result"] == "Gana local" for row in payload["rows"])
