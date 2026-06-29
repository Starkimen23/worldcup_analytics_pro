from pathlib import Path

from src.odds.international.fixture_matching import canonicalize_national_team
from src.odds.international.source_contracts import SOURCE_CONTRACTS
from src.odds.international.source_quality import source_quality_score
from src.odds.no_vig import multiplicative_no_vig, power_no_vig, shin_no_vig


def test_source_contracts_cover_expected_local_adapters() -> None:
    assert set(SOURCE_CONTRACTS) == {
        "sportmonks",
        "thestatsapi",
        "theoddsapi",
        "local_csv",
        "local_xlsx",
    }
    assert "*.json" in SOURCE_CONTRACTS["sportmonks"].expected_path
    assert ".xlsx" in SOURCE_CONTRACTS["local_xlsx"].file_types


def test_national_team_alias_normalization() -> None:
    aliases = Path("data/mappings/national_team_aliases.yml")

    assert canonicalize_national_team("USMNT", aliases) == "united states"
    assert canonicalize_national_team("Korea Republic", aliases) == "south korea"
    assert canonicalize_national_team("IR Iran", aliases) == "iran"
    assert canonicalize_national_team("Congo DR", aliases) == "dr congo"


def test_source_quality_score_rules() -> None:
    assert (
        source_quality_score(
            {
                "bookmaker": "pinnacle",
                "collected_at": "2026-01-01T00:00:00Z",
                "odds_home_open": 2.2,
                "odds_draw_open": 3.2,
                "odds_away_open": 3.4,
                "odds_home_close": 2.0,
                "odds_draw_close": 3.1,
                "odds_away_close": 3.8,
            }
        )
        == 1.0
    )
    assert source_quality_score({"source": "local_csv", "bookmaker": "manual"}) == 0.2


def test_no_vig_methods_still_sum_to_one() -> None:
    odds = (2.1, 3.3, 3.7)

    for result in (
        multiplicative_no_vig(odds),
        shin_no_vig(odds),
        power_no_vig(odds),
    ):
        assert round(sum(result.probabilities), 10) == 1.0
