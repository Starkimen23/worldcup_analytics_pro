import pandas as pd

from src.wc2026_official_data import (
    apply_team_aliases,
    build_official_scenario,
    compare_official_teams_against_ratings,
    load_official_groups,
    validate_official_groups,
)


def test_official_groups_validate_48_teams() -> None:
    groups = load_official_groups()
    validation = validate_official_groups(groups)

    assert validation["is_valid"] is True
    assert validation["team_count"] == 48
    assert validation["group_count"] == 12
    assert all(count == 4 for count in validation["teams_per_group"].values())


def test_official_group_hosts_are_valid() -> None:
    groups = load_official_groups()
    hosts = groups[groups["is_host"].astype(str).str.casefold().isin(["true", "1", "yes"])]

    assert set(hosts["team_name"]) == {"Mexico", "Canada", "United States"}


def test_aliases_apply_expected_canonical_names() -> None:
    df = pd.DataFrame({"team_name": ["United States", "Korea Republic", "Türkiye", "Côte d'Ivoire", "Curaçao", "DR Congo"]})
    aliased = apply_team_aliases(df)

    assert aliased["canonical_team_name"].tolist() == [
        "USA",
        "South Korea",
        "Turkey",
        "Ivory Coast",
        "Curacao",
        "DR Congo",
    ]


def test_build_official_scenario_returns_simulator_shape() -> None:
    scenario = build_official_scenario(load_official_groups())

    assert len(scenario) == 48
    assert {"tournament_id", "tournament_name", "group_name", "team_name", "seed"}.issubset(scenario.columns)
    assert scenario["team_name"].nunique() == 48


def test_official_teams_have_v3_rating_coverage() -> None:
    groups = load_official_groups()
    ratings = pd.read_csv("data/processed/ratings/team_model_ratings_v3.csv")

    coverage = compare_official_teams_against_ratings(groups, ratings)

    assert coverage["coverage_rate"] == 1.0
    assert coverage["teams_missing"] == []
