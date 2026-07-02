from __future__ import annotations

import pandas as pd
import pytest

from scripts.v4.ingest_international_results import (
    audit_existing_result_changes,
    normalize_results,
    validate_clean_matches,
)


def test_normalize_results_adds_required_pipeline_columns() -> None:
    raw = pd.DataFrame(
        [
            {
                "date": "2020-01-01",
                "home_team": "A",
                "away_team": "B",
                "home_score": 1,
                "away_score": 0,
                "tournament": "Friendly",
                "neutral": True,
                "country": "Mexico",
                "city": "Guadalajara",
            },
            {
                "date": "2020-01-01",
                "home_team": "A",
                "away_team": "B",
                "home_score": 2,
                "away_score": 1,
                "tournament": "Friendly",
                "neutral": True,
                "country": "Mexico",
                "city": "Guadalajara",
            },
        ]
    )

    clean = normalize_results(raw, source="test_source")
    validate_clean_matches(clean)

    required = {
        "match_id",
        "date",
        "match_date",
        "home_team",
        "away_team",
        "home_score",
        "away_score",
        "competition",
        "is_neutral",
        "venue",
        "source",
        "updated_at",
    }
    assert required.issubset(clean.columns)
    assert clean["match_id"].is_unique
    assert clean["match_id"].str.endswith(("|1", "|2")).all()


def test_validate_clean_matches_rejects_future_finalized_results() -> None:
    future = (pd.Timestamp.now(tz="UTC").normalize() + pd.Timedelta(days=2)).date().isoformat()
    clean = normalize_results(
        pd.DataFrame(
            [
                {
                    "date": future,
                    "home_team": "A",
                    "away_team": "B",
                    "home_score": 1,
                    "away_score": 0,
                    "tournament": "Friendly",
                    "neutral": True,
                }
            ]
        ),
        source="test_source",
    )

    with pytest.raises(ValueError, match="Future dated"):
        validate_clean_matches(clean)


def test_audit_existing_result_changes_records_score_corrections() -> None:
    old = normalize_results(
        pd.DataFrame(
            [
                {
                    "date": "2020-01-01",
                    "home_team": "A",
                    "away_team": "B",
                    "home_score": 1,
                    "away_score": 0,
                    "tournament": "Friendly",
                    "neutral": True,
                }
            ]
        ),
        source="old_source",
    )
    new = normalize_results(
        pd.DataFrame(
            [
                {
                    "date": "2020-01-01",
                    "home_team": "A",
                    "away_team": "B",
                    "home_score": 2,
                    "away_score": 0,
                    "tournament": "Friendly",
                    "neutral": True,
                }
            ]
        ),
        source="new_source",
    )

    audit = audit_existing_result_changes(old, new, source="new_source")

    assert len(audit) == 1
    assert audit.loc[0, "match_id"] == old.loc[0, "match_id"]
    assert audit.loc[0, "changed_fields"] == "home_score"
    assert audit.loc[0, "old_home_score"] == 1
    assert audit.loc[0, "new_home_score"] == 2


def test_normalize_results_is_idempotent_for_duplicate_rows() -> None:
    raw = pd.DataFrame(
        [
            {
                "date": "2020-01-01",
                "home_team": "A",
                "away_team": "B",
                "home_score": 1,
                "away_score": 0,
                "tournament": "Friendly",
                "neutral": True,
            },
            {
                "date": "2020-01-01",
                "home_team": "A",
                "away_team": "B",
                "home_score": 1,
                "away_score": 0,
                "tournament": "Friendly",
                "neutral": True,
            },
        ]
    )

    clean = normalize_results(raw, source="test_source")

    assert len(clean) == 1
    assert clean["match_key"].is_unique
