import json

import pandas as pd

from scripts.calibrate_wc2026_model_from_results import (
    latest_complete_group_matchday,
    read_calibration_state,
)


def _official_groups() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"group_name": f"Group {group}", "team_name": f"{group}{team}"}
            for group in "ABCDEFGHIJKL"
            for team in range(1, 5)
        ]
    )


def _matchdays(count: int) -> pd.DataFrame:
    rows = []
    for matchday in range(1, count + 1):
        for group in "ABCDEFGHIJKL":
            rows.extend(
                [
                    {"group_name": f"Group {group}", "matchday_in_group": matchday},
                    {"group_name": f"Group {group}", "matchday_in_group": matchday},
                ]
            )
    return pd.DataFrame(rows)


def test_matchday_gate_requires_every_official_group() -> None:
    incomplete = _matchdays(1).iloc[:-1].copy()

    assert latest_complete_group_matchday(incomplete, _official_groups()) == 0
    assert latest_complete_group_matchday(_matchdays(1), _official_groups()) == 1


def test_matchday_gate_advances_only_after_next_complete_round() -> None:
    two_complete = _matchdays(2)
    second_incomplete = two_complete.iloc[:-1].copy()

    assert latest_complete_group_matchday(second_incomplete, _official_groups()) == 1
    assert latest_complete_group_matchday(two_complete, _official_groups()) == 2


def test_calibration_state_reader_handles_missing_and_valid_json(tmp_path) -> None:
    state_path = tmp_path / "state.json"

    assert read_calibration_state(state_path) == {}

    state_path.write_text(json.dumps({"latest_complete_matchday": 1}), encoding="utf-8")
    assert read_calibration_state(state_path)["latest_complete_matchday"] == 1
