"""International and World Cup odds research layer.

This package is intentionally offline-first. It normalizes local exports from
approved sources into a canonical 1X2 odds store and reuses the shared P2A
probability, no-vig, EV, and CLV utilities.
"""

from src.odds.international.competition_mapping import (
    COMPETITION_TYPES,
    competition_scope_allows,
    infer_competition_type,
)
from src.odds.international.fixture_matching import (
    canonicalize_national_team,
    match_odds_to_draft_matches,
)
from src.odds.international.source_quality import source_quality_score
from src.odds.international.worldcup_schema import (
    WORLD_CUP_ODDS_COLUMNS,
    canonicalize_worldcup_odds,
    empty_worldcup_odds_frame,
)

__all__ = [
    "COMPETITION_TYPES",
    "WORLD_CUP_ODDS_COLUMNS",
    "canonicalize_national_team",
    "canonicalize_worldcup_odds",
    "competition_scope_allows",
    "empty_worldcup_odds_frame",
    "infer_competition_type",
    "match_odds_to_draft_matches",
    "source_quality_score",
]
