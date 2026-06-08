import pytest

from src.simulation.wc2026_bracket import (
    load_bracket_slots,
    resolve_bracket_slots,
    simulate_knockout_bracket,
    validate_bracket_slots,
)
from src.simulation.wc2026_group_stage import generate_group_matches, simulate_group_stage_once
from src.wc2026_official_data import load_official_groups


@pytest.fixture(scope="module")
def official_groups():
    return load_official_groups()


@pytest.fixture(scope="module")
def simulated_group_stage(official_groups):
    return simulate_group_stage_once(
        official_groups,
        model_version="ensemble_v3",
        random_seed=19,
    )


def test_generate_official_group_matches_creates_72_fixtures(official_groups) -> None:
    fixtures = generate_group_matches(official_groups)

    assert len(fixtures) == 72
    assert fixtures["group_name"].nunique() == 12
    assert fixtures.groupby("group_name").size().eq(6).all()


def test_group_stage_once_builds_standings_and_best_thirds(simulated_group_stage) -> None:
    standings = simulated_group_stage["group_standings"]
    third_place_table = simulated_group_stage["third_place_table"]
    qualified = simulated_group_stage["qualified_teams"]

    assert len(standings) == 48
    assert len(third_place_table) == 12
    assert third_place_table["qualified_as_third_place"].sum() == 8
    assert len(qualified) == 32
    assert set(standings["qualification_status"]).issubset(
        {"qualified_direct", "qualified_best_third", "eliminated"}
    )


def test_bracket_slots_validate_and_resolve_round_of_32(simulated_group_stage) -> None:
    bracket = load_bracket_slots()
    validation = validate_bracket_slots(bracket)
    resolved = resolve_bracket_slots(
        bracket,
        simulated_group_stage["group_standings"],
        simulated_group_stage["third_place_table"],
    )
    round_of_32 = resolved[resolved["round"] == "Round of 32"]

    assert validation["is_valid"] is True
    assert len(bracket) == 31
    assert len(round_of_32) == 16
    assert round_of_32[["team_a", "team_b"]].notna().all().all()


def test_knockout_bracket_simulates_through_final(simulated_group_stage) -> None:
    bracket = load_bracket_slots()
    resolved = resolve_bracket_slots(
        bracket,
        simulated_group_stage["group_standings"],
        simulated_group_stage["third_place_table"],
    )

    knockout = simulate_knockout_bracket(
        resolved,
        model_version="ensemble_v3",
        random_seed=23,
    )

    assert knockout["champion"]
    assert len(knockout["round_of_32"]) == 16
    assert len(knockout["round_of_16"]) == 8
    assert len(knockout["quarterfinals"]) == 4
    assert len(knockout["semifinals"]) == 2
    assert len(knockout["final"]) == 1
