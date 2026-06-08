import pandas as pd

from src.competition_scope import (
    detect_tournament_scope,
    filter_datasets_by_scope,
    filter_matches_by_scope,
    filter_tournaments_by_scope,
    normalize_competition_scope,
)


def _mock_tournaments() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "tournament_id": ["WC-1930", "WC-1991", "WC-2022"],
            "tournament_name": [
                "1930 FIFA Men's World Cup",
                "1991 FIFA Women's World Cup",
                "2022 FIFA Men's World Cup",
            ],
            "year": [1930, 1991, 2022],
        }
    )


def _mock_matches() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "match_id": ["M-1", "M-2", "M-3"],
            "tournament_id": ["WC-1930", "WC-1991", "WC-2022"],
            "tournament_name": [
                "1930 FIFA Men's World Cup",
                "1991 FIFA Women's World Cup",
                "2022 FIFA Men's World Cup",
            ],
        }
    )


def test_normalize_competition_scope_defaults_to_mens_world_cup() -> None:
    assert normalize_competition_scope(None) == "mens_world_cup"


def test_normalize_competition_scope_accepts_supported_scopes() -> None:
    assert normalize_competition_scope("mens_world_cup") == "mens_world_cup"
    assert normalize_competition_scope("womens_world_cup") == "womens_world_cup"
    assert normalize_competition_scope("all") == "all"


def test_detect_tournament_scope() -> None:
    assert detect_tournament_scope("1930 FIFA Men's World Cup") == "mens_world_cup"
    assert detect_tournament_scope("1991 FIFA Women's World Cup") == "womens_world_cup"
    assert detect_tournament_scope("FIFA World Cup") == "mens_world_cup"


def test_filter_tournaments_by_scope_filters_mens_and_womens() -> None:
    tournaments = _mock_tournaments()

    mens = filter_tournaments_by_scope(tournaments, "mens_world_cup")
    womens = filter_tournaments_by_scope(tournaments, "womens_world_cup")

    assert mens["tournament_id"].tolist() == ["WC-1930", "WC-2022"]
    assert womens["tournament_id"].tolist() == ["WC-1991"]


def test_filter_matches_by_scope_keeps_only_mens_matches() -> None:
    matches = filter_matches_by_scope(
        _mock_matches(),
        _mock_tournaments(),
        "mens_world_cup",
    )

    assert matches["match_id"].tolist() == ["M-1", "M-3"]


def test_filter_matches_by_scope_all_does_not_filter() -> None:
    matches = _mock_matches()

    filtered = filter_matches_by_scope(matches, _mock_tournaments(), "all")

    assert filtered.equals(matches)
    assert filtered is not matches


def test_filter_datasets_by_scope_filters_tournaments_and_matches() -> None:
    datasets = {
        "tournaments.csv": _mock_tournaments(),
        "matches.csv": _mock_matches(),
    }

    filtered = filter_datasets_by_scope(datasets, "mens_world_cup")

    assert filtered["tournaments.csv"]["tournament_id"].tolist() == [
        "WC-1930",
        "WC-2022",
    ]
    assert filtered["matches.csv"]["match_id"].tolist() == ["M-1", "M-3"]
