from scripts.check_api_football_config import check_api_football_config


def test_api_football_config_check_does_not_ping_by_default(monkeypatch) -> None:
    monkeypatch.delenv("API_FOOTBALL_KEY", raising=False)

    status = check_api_football_config()

    assert status["ping_executed"] is False
    assert status["ping_status"] == "not_requested"
    assert status["api_key_configured"] is False
