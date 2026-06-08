from fastapi.testclient import TestClient

from backend.api.main import app

client = TestClient(app)


def test_data_catalog_endpoint_returns_allowlisted_datasets() -> None:
    response = client.get("/data/catalog")

    assert response.status_code == 200
    payload = response.json()
    assert "datasets" in payload
    assert any(row["dataset"] == "matches" for row in payload["datasets"])
    assert "allowlist_note" in payload


def test_data_table_endpoint_paginates_rows() -> None:
    response = client.get("/data/table/matches?page=1&page_size=5")

    assert response.status_code == 200
    payload = response.json()
    assert payload["page"] == 1
    assert payload["page_size"] == 5
    assert len(payload["rows"]) <= 5


def test_data_table_rejects_arbitrary_files() -> None:
    response = client.get("/data/table/..%2F..%2F.env")

    assert response.status_code == 404


def test_data_table_search_uses_relevant_columns() -> None:
    response = client.get("/data/table/matches?page=1&page_size=5&search=France")

    assert response.status_code == 200
    payload = response.json()
    assert payload["filtered_rows"] > 0
