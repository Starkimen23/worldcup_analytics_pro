import pandas as pd

from src.entities import (
    coalesce_columns,
    make_slug,
    normalize_entity_name,
    normalize_person_name,
    normalize_team_name,
)


def test_normalize_entity_name_trims_spaces() -> None:
    assert normalize_entity_name("  Brazil  ") == "Brazil"


def test_normalize_entity_name_maps_not_applicable_phrase_to_none() -> None:
    assert normalize_entity_name("not applicable Ronaldo") is None


def test_normalize_team_name_trims_spaces() -> None:
    assert normalize_team_name("  Argentina ") == "Argentina"


def test_normalize_person_name_normalizes_spaces() -> None:
    assert normalize_person_name(" Lionel   Messi ") == "Lionel Messi"


def test_make_slug() -> None:
    assert make_slug("Brazil") == "brazil"
    assert make_slug("United States") == "united-states"
    assert make_slug(None) is None


def test_coalesce_columns_returns_first_non_null_candidate() -> None:
    dataframe = pd.DataFrame(
        {
            "primary_name": [None, "Brazil"],
            "fallback_name": ["Argentina", "Germany"],
        }
    )

    result = coalesce_columns(dataframe, ["primary_name", "fallback_name"])

    assert result is not None
    assert result.tolist() == ["Argentina", "Brazil"]
