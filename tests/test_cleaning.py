from src.cleaning import clean_person_name, clean_team_name, clean_text


def test_clean_text_trims_and_normalizes_spaces() -> None:
    assert clean_text("  Brazil   ") == "Brazil"


def test_clean_text_maps_null_like_values_to_none() -> None:
    assert clean_text("not applicable") is None
    assert clean_text("not applicable Ronaldo") is None
    assert clean_text(None) is None


def test_clean_person_name_normalizes_spaces() -> None:
    assert clean_person_name("  Lionel   Messi ") == "Lionel Messi"


def test_clean_team_name_normalizes_spaces() -> None:
    assert clean_team_name("  Argentina ") == "Argentina"
