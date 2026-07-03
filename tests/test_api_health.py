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
    monkeypatch.setattr(health_routes, "LIVE_RESULTS_CANDIDATE_PATHS", (live_results,))
    monkeypatch.setattr(health_routes, "DAILY_REPORT_PATH", report)
    monkeypatch.setattr(health_routes, "load_runtime_manifest_if_available", lambda: {})

    payload = health_routes.data_version()

    assert payload["status"] == "ok"
    assert payload["backend_alive"] is True
    assert payload["model_ready"] is True
    assert payload["simulation_ready"] is True
    assert payload["missing_required_artifacts"] == []
    assert payload["data_source"] == "local"
    assert payload["latest_processed_match_date"] == "2026-07-01"
    assert payload["processed_match_count"] == 2
    assert payload["latest_elo_date"] == "2026-06-30"
    assert payload["latest_live_results_date"] == "2026-06-24"
    assert payload["feature_store_hash"] == hashlib.sha256(feature_store.read_bytes()).hexdigest()
    assert payload["candidate_generated"] is True
    assert payload["production_model_changed"] is False
    assert payload["promotion_recommendation"] == "promotable"


def test_data_version_prefers_runtime_manifest(tmp_path, monkeypatch) -> None:
    state = tmp_path / "inference_state_v4.json.gz"
    runtime_manifest = tmp_path / "inference_state_v4.manifest.json"
    state.write_bytes(b"state")
    runtime_manifest.write_text("{}", encoding="utf-8")
    manifest = {
        "content_version": "abc123",
        "latest_processed_match_date": "2026-07-01",
        "processed_match_count": 1234,
        "latest_elo_date": "2026-07-01",
        "feature_store_hash": "hash",
        "runtime_state": {"sha256": "statehash", "bytes": 42},
        "sources": {
            "international_matches": {"rows": 1234, "latest_date": "2026-07-01"},
            "live_worldcup_open_results": {"latest_date": "2026-06-27"},
            "match_feature_store_asof": {"sha256": "hash"},
        },
        "models": {
            "v4_1_weighted_softmax_elo_form": {
                "model_name": "WeightedSoftmaxEloFormModel",
            }
        },
    }
    monkeypatch.setattr(health_routes, "load_runtime_manifest_if_available", lambda: manifest)
    monkeypatch.setattr(health_routes, "runtime_state_path", lambda: state)
    monkeypatch.setattr(health_routes, "runtime_manifest_path", lambda: runtime_manifest)

    payload = health_routes.data_version()

    assert payload["status"] == "ok"
    assert payload["backend_alive"] is True
    assert payload["model_ready"] is True
    assert payload["simulation_ready"] is True
    assert payload["missing_required_artifacts"] == []
    assert payload["data_source"] == "local"
    assert payload["processed_match_count"] == 1234
    assert payload["latest_live_results_date"] == "2026-06-27"
    assert payload["runtime_artifact_content_version"] == "abc123"
    assert payload["artifact_storage"] == "runtime_manifest"


def test_data_version_reports_missing_runtime_requirements(tmp_path, monkeypatch) -> None:
    missing_state = tmp_path / "missing_state.json.gz"
    missing_manifest = tmp_path / "missing_manifest.json"
    manifest = {
        "content_version": "abc123",
        "runtime_state": {},
        "sources": {},
        "models": {},
    }
    monkeypatch.setattr(health_routes, "load_runtime_manifest_if_available", lambda: manifest)
    monkeypatch.setattr(health_routes, "runtime_state_path", lambda: missing_state)
    monkeypatch.setattr(health_routes, "runtime_manifest_path", lambda: missing_manifest)

    payload = health_routes.data_version()

    assert payload["status"] == "degraded"
    assert payload["backend_alive"] is True
    assert payload["model_ready"] is False
    assert payload["simulation_ready"] is False
    assert "runtime_state.sha256" in payload["missing_required_artifacts"]
    assert "model:v4_1_weighted_softmax_elo_form" in payload["missing_required_artifacts"]
