from fastapi.testclient import TestClient

from backend.api.main import app
from src.enrichment_status import build_enrichment_status

client = TestClient(app)


def test_enrichment_status_is_honest_about_missing_real_data() -> None:
    status = build_enrichment_status()

    assert "xg_recent" in status
    assert "market_value" in status
    assert status["xg_recent"]["label"] in {"No disponible", "Parcial", "Disponible"}
    if status["xg_recent"]["rows_with_data"] == 0:
        assert "No se ha ejecutado" in status["xg_recent"]["message"] or "no contiene datos reales" in status["xg_recent"]["message"]


def test_enrichment_status_endpoint() -> None:
    response = client.get("/data/enrichment/status")

    assert response.status_code == 200
    payload = response.json()
    assert "api_football" in payload
    assert "api_key_configured" in payload["api_football"]
