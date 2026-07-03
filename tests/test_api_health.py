import hashlib

from fastapi.testclient import TestClient

from backend.api.main import app
from backend.api.routes import health as health_routes


client = TestClient(app)


def test_health_returns_ok() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["project"] == "Copa del Mundo 2026"


def test_data_version_reports_artifact_versions(tmp_path, monkeypatch) -> None:
    matches = tmp_path / "international_matches_clean.csv"
    dynamic_elo = tmp_path / "team_dynamic_elo_asof.csv"
    current_elo = tmp_path / "team_current_elo.csv"
    form = tmp_path / "team_form_asof_features.csv"
    feature_store = tmp_path / "match_feature_store_asof.csv"
    live_results = tmp_path / "live_worldcup_open_results.csv"
    report = tmp_path / "daily_pipeline_report.json"

    matches.write_text("match_date,home_team,away_team\n2026-06-24,A,B\n2026-07-01,C,D\n", encoding="utf-8")
    dynamic_elo.write_text("match_date,home_team,away_team\n2026-06-24,A,B\n2026-06-30,C,D\n", encoding="utf-8")
    current_elo.write_text("team,elo\nA,1510\n", encoding="utf-8")
    form.write_text("match_date,team\n2026-06-24,A\n", encoding="utf-8")
    feature_store.write_text("match_date,home_team,away_team\n2026-07-01,C,D\n", encoding="utf-8")
    live_results.write_text("match_date,home_team,away_team\n2026-06-24,A,B\n", encoding="utf-8")
    report.write_text(
        (
            '{"promotion": {"candidate_generated": true, '
            '"production_model_changed": false, "promotion_recommendation": "promotable"}}'
        ),
        encoding="utf-8",
    )

    monkeypatch.setattr(health_routes, "MATCHES_PATH", matches)
    monkeypatch.setattr(health_routes, "DYNAMIC_ELO_PATH", dynamic_elo)
    monkeypatch.setattr(health_routes, "CURRENT_ELO_PATH", current_elo)
    monkeypatch.setattr(health_routes, "TEAM_FORM_PATH", form)
    monkeypatch.setattr(health_routes, "FEATURE_STORE_PATH", feature_store)
    monkeypatch.setattr(health_routes, "LIVE_RESULTS_PATH", live_results)
    monkeypatch.setattr(health_routes, "DAILY_REPORT_PATH", report)
    monkeypatch.setattr(health_routes, "load_runtime_manifest_if_available", lambda: {})

    payload = health_routes.data_version()

    assert payload["status"] == "ok"
    assert payload["latest_processed_match_date"] == "2026-07-01"
    assert payload["processed_match_count"] == 2
    assert payload["latest_elo_date"] == "2026-06-30"
    assert payload["feature_store_hash"] == hashlib.sha256(feature_store.read_bytes()).hexdigest()
    assert payload["candidate_generated"] is True
    assert payload["production_model_changed"] is False
    assert payload["promotion_recommendation"] == "promotable"


def test_data_version_prefers_runtime_manifest(monkeypatch) -> None:
    manifest = {
        "content_version": "abc123",
        "latest_processed_match_date": "2026-07-01",
        "processed_match_count": 1234,
        "latest_elo_date": "2026-07-01",
        "feature_store_hash": "hash",
        "runtime_state": {"sha256": "statehash", "bytes": 42},
        "sources": {
            "international_matches": {"rows": 1234, "latest_date": "2026-07-01"},
            "match_feature_store_asof": {"sha256": "hash"},
        },
    }
    monkeypatch.setattr(health_routes, "load_runtime_manifest_if_available", lambda: manifest)

    payload = health_routes.data_version()

    assert payload["status"] == "ok"
    assert payload["processed_match_count"] == 1234
    assert payload["runtime_artifact_content_version"] == "abc123"
    assert payload["artifact_storage"] == "runtime_manifest"
