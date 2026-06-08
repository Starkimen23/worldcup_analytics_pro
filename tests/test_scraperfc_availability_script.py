from scripts.check_scraperfc_availability import check_scraperfc_availability


def test_scraperfc_check_script_returns_clear_status() -> None:
    status = check_scraperfc_availability()

    assert "installed" in status
    assert "message" in status
    assert "providers" in status
