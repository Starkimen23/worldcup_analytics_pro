from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from scripts.update_dynamic_elo import update_dynamic_elo
from scripts.v4.build_dynamic_elo_asof import derive_rating_state


def _write_matches(path: Path, rows: list[dict[str, object]]) -> None:
    pd.DataFrame(rows).to_csv(path, index=False)


def _rows() -> list[dict[str, object]]:
    return [
        {
            "match_date": "2020-01-01",
            "home_team": "A",
            "away_team": "B",
            "home_score": 1,
            "away_score": 0,
            "tournament": "Friendly",
            "neutral": True,
            "match_importance": "friendly",
        },
        {
            "match_date": "2020-01-03",
            "home_team": "B",
            "away_team": "C",
            "home_score": 0,
            "away_score": 0,
            "tournament": "Qualifier",
            "neutral": True,
            "match_importance": "qualifier",
        },
    ]


def test_incremental_dynamic_elo_is_idempotent(tmp_path: Path) -> None:
    input_path = tmp_path / "matches.csv"
    output_path = tmp_path / "team_dynamic_elo_asof.csv"
    current_path = tmp_path / "team_current_elo.csv"
    summary_path = tmp_path / "summary.json"
    _write_matches(input_path, _rows())

    first = update_dynamic_elo(
        input_path=input_path,
        output_path=output_path,
        current_path=current_path,
        summary_path=summary_path,
    )
    first_bytes = {
        "history": output_path.read_bytes(),
        "current": current_path.read_bytes(),
        "summary": summary_path.read_bytes(),
    }
    second = update_dynamic_elo(
        input_path=input_path,
        output_path=output_path,
        current_path=current_path,
        summary_path=summary_path,
    )

    assert first["new_matches_processed"] == 2
    assert second["new_matches_processed"] == 0
    assert not second["changed"]
    assert output_path.read_bytes() == first_bytes["history"]
    assert current_path.read_bytes() == first_bytes["current"]
    assert summary_path.read_bytes() == first_bytes["summary"]

    history = pd.read_csv(output_path)
    assert not history["match_key"].duplicated().any()
    assert len(history) == 2


def test_incremental_dynamic_elo_appends_only_new_matches(tmp_path: Path) -> None:
    input_path = tmp_path / "matches.csv"
    output_path = tmp_path / "team_dynamic_elo_asof.csv"
    current_path = tmp_path / "team_current_elo.csv"
    summary_path = tmp_path / "summary.json"
    _write_matches(input_path, _rows())
    update_dynamic_elo(
        input_path=input_path,
        output_path=output_path,
        current_path=current_path,
        summary_path=summary_path,
    )
    first_history = pd.read_csv(output_path)
    prior_ratings, _, _, _, _ = derive_rating_state(first_history)

    updated_rows = _rows() + [
        {
            "match_date": "2020-01-05",
            "home_team": "A",
            "away_team": "C",
            "home_score": 2,
            "away_score": 0,
            "tournament": "Copa America",
            "neutral": True,
            "match_importance": "major_tournament",
        }
    ]
    _write_matches(input_path, updated_rows)
    summary = update_dynamic_elo(
        input_path=input_path,
        output_path=output_path,
        current_path=current_path,
        summary_path=summary_path,
    )

    history = pd.read_csv(output_path)
    appended = history.iloc[-1]
    assert summary["new_matches_processed"] == 1
    assert len(history) == 3
    assert appended["home_team"] == "A"
    assert appended["away_team"] == "C"
    assert appended["elo_pre_home"] == pytest.approx(prior_ratings["a"], abs=0.001)
    assert appended["elo_pre_away"] == pytest.approx(prior_ratings["c"], abs=0.001)
    assert not history["match_key"].duplicated().any()


def test_incremental_dynamic_elo_rejects_backfilled_matches(tmp_path: Path) -> None:
    input_path = tmp_path / "matches.csv"
    output_path = tmp_path / "team_dynamic_elo_asof.csv"
    current_path = tmp_path / "team_current_elo.csv"
    summary_path = tmp_path / "summary.json"
    _write_matches(input_path, _rows())
    update_dynamic_elo(
        input_path=input_path,
        output_path=output_path,
        current_path=current_path,
        summary_path=summary_path,
    )

    backfilled = _rows() + [
        {
            "match_date": "2019-12-31",
            "home_team": "D",
            "away_team": "E",
            "home_score": 3,
            "away_score": 1,
            "tournament": "Friendly",
            "neutral": True,
            "match_importance": "friendly",
        }
    ]
    _write_matches(input_path, backfilled)

    with pytest.raises(ValueError, match="unprocessed matches"):
        update_dynamic_elo(
            input_path=input_path,
            output_path=output_path,
            current_path=current_path,
            summary_path=summary_path,
        )


def test_dynamic_elo_supports_full_rebuild_mode(tmp_path: Path) -> None:
    input_path = tmp_path / "matches.csv"
    output_path = tmp_path / "team_dynamic_elo_asof.csv"
    current_path = tmp_path / "team_current_elo.csv"
    summary_path = tmp_path / "summary.json"
    _write_matches(input_path, _rows())

    summary = update_dynamic_elo(
        mode="full-rebuild",
        input_path=input_path,
        output_path=output_path,
        current_path=current_path,
        summary_path=summary_path,
    )

    assert summary["mode"] == "full-rebuild"
    assert summary["new_matches_processed"] == 2
    assert output_path.exists()
    assert current_path.exists()


def test_incremental_dynamic_elo_can_rebuild_on_backfill_when_enabled(tmp_path: Path) -> None:
    input_path = tmp_path / "matches.csv"
    output_path = tmp_path / "team_dynamic_elo_asof.csv"
    current_path = tmp_path / "team_current_elo.csv"
    summary_path = tmp_path / "summary.json"
    _write_matches(input_path, _rows())
    update_dynamic_elo(
        input_path=input_path,
        output_path=output_path,
        current_path=current_path,
        summary_path=summary_path,
    )
    backfilled = _rows() + [
        {
            "match_date": "2019-12-31",
            "home_team": "D",
            "away_team": "E",
            "home_score": 3,
            "away_score": 1,
            "tournament": "Friendly",
            "neutral": True,
            "match_importance": "friendly",
        }
    ]
    _write_matches(input_path, backfilled)

    summary = update_dynamic_elo(
        input_path=input_path,
        output_path=output_path,
        current_path=current_path,
        summary_path=summary_path,
        rebuild_on_backfill=True,
    )

    assert summary["mode"] == "full-rebuild"
    assert summary["reason"] == "incremental_backfill_detected"
    assert summary["backfill_match_count"] == 1
    assert summary["backfill_min_match_date"] == "2019-12-31"
    assert summary["new_matches_processed"] == 3
    assert len(pd.read_csv(output_path)) == 3
