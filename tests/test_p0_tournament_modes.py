from __future__ import annotations

import numpy as np

from src.simulation import world_cup_2026_fast as fast


def _package() -> dict:
    return {
        "team_a": "A",
        "team_b": "B",
        "team_a_win_probability": 0.5,
        "draw_probability": 0.25,
        "team_b_win_probability": 0.25,
        "expected_goals_team_a": 1.5,
        "expected_goals_team_b": 1.0,
    }


def test_remaining_conditional_does_not_resimulate_completed_match(monkeypatch) -> None:
    package = _package()
    monkeypatch.setattr(fast, "get_match_package_from_cache", lambda *_: package)

    def fail_sampler(*args, **kwargs):
        raise AssertionError("completed match was re-simulated")

    monkeypatch.setattr(fast, "sample_match_outcome_mode", fail_sampler)
    completed = {
        ("a", "b"): {
            "home_team": "A",
            "away_team": "B",
            "home_score": 2,
            "away_score": 1,
            "source": "test",
        }
    }
    groups = {
        "Group A": [
            {"team_name": "A", "original_team_name": "A", "seed": 1},
            {"team_name": "B", "original_team_name": "B", "seed": 2},
        ]
    }
    cache = {
        "team_name_lookup": {},
        "team_strengths": {"A": {"rating_value": 60}, "B": {"rating_value": 50}},
    }
    result = fast._simulate_group_stage_fast(
        groups,
        cache,
        np.random.default_rng(1),
        "monte_carlo",
        completed_results=completed,
    )
    match = result["group_matches"][0]
    assert match["team_a_goals"] == 2
    assert match["team_b_goals"] == 1
    assert match["fixed_real_result"] is True


def test_tournament_mode_rejects_pre_match() -> None:
    try:
        fast.simulate_official_world_cup_once_fast(simulation_mode="pre_match")
    except ValueError as exc:
        assert "pre_tournament_frozen or remaining_conditional" in str(exc)
    else:
        raise AssertionError("pre_match should not be accepted for tournament simulation")


def test_remaining_conditional_does_not_resimulate_completed_knockout(monkeypatch) -> None:
    package = _package()
    monkeypatch.setattr(fast, "get_match_package_from_cache", lambda *_: package)

    def fail_sampler(*args, **kwargs):
        raise AssertionError("completed knockout was re-simulated")

    monkeypatch.setattr(fast, "sample_match_outcome_mode", fail_sampler)
    completed = {
        ("a", "b"): {
            "home_team": "A",
            "away_team": "B",
            "home_score": 1,
            "away_score": 0,
            "source": "test",
        }
    }
    result = fast._simulate_bracket_fast(
        group_standings=[
            {"group_name": "Group A", "group_position": 1, "team_name": "A"},
            {"group_name": "Group B", "group_position": 1, "team_name": "B"},
        ],
        third_place_table=[],
        cache={},
        rng=np.random.default_rng(1),
        sampling_mode="monte_carlo",
        bracket_slots=[
            {
                "round": "Round of 32",
                "match_id": "R32-1",
                "slot_a": "1A",
                "slot_b": "1B",
            }
        ],
        completed_results=completed,
    )
    match = result["round_of_32"][0]
    assert match["winner"] == "A"
    assert match["fixed_real_result"] is True


def test_completed_rematch_is_selected_by_tournament_stage() -> None:
    completed = {
        ("a", "b"): [
            {
                "home_team": "A",
                "away_team": "B",
                "home_score": 1,
                "away_score": 0,
                "group_name": "Group A",
                "phase": "Fase de grupos",
            },
            {
                "home_team": "B",
                "away_team": "A",
                "home_score": 2,
                "away_score": 1,
                "group_name": None,
                "phase": "Quarter-finals",
            },
        ]
    }
    group = fast._completed_result_for_pair(completed, "A", "B", stage="group")
    knockout = fast._completed_result_for_pair(completed, "A", "B", stage="knockout")
    assert group["team_a_goals"] == 1
    assert knockout["team_a_goals"] == 1
    assert knockout["team_b_goals"] == 2
