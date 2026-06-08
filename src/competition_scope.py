"""Competition-scope detection and filtering utilities."""

from __future__ import annotations

import pandas as pd

from src.config import DEFAULT_COMPETITION_SCOPE, SUPPORTED_COMPETITION_SCOPES


def normalize_competition_scope(scope: str | None) -> str:
    """Return a supported competition scope, defaulting to men's World Cup."""
    if scope is None:
        return DEFAULT_COMPETITION_SCOPE

    normalized_scope = str(scope).strip().casefold()
    if normalized_scope in SUPPORTED_COMPETITION_SCOPES:
        return normalized_scope

    supported = ", ".join(SUPPORTED_COMPETITION_SCOPES)
    raise ValueError(f"Unsupported competition scope: {scope}. Use one of: {supported}.")


def detect_tournament_scope(tournament_name: object) -> str:
    """Detect competition scope from a tournament name."""
    if tournament_name is None or pd.isna(tournament_name):
        return "unknown"

    normalized_name = str(tournament_name).casefold()
    if "women's world cup" in normalized_name or "womens world cup" in normalized_name:
        return "womens_world_cup"

    if "men's world cup" in normalized_name or "mens world cup" in normalized_name:
        return "mens_world_cup"

    if "fifa world cup" in normalized_name and "women" not in normalized_name:
        return "mens_world_cup"

    return "unknown"


def filter_tournaments_by_scope(
    tournaments_df: pd.DataFrame,
    scope: str = DEFAULT_COMPETITION_SCOPE,
) -> pd.DataFrame:
    """Filter tournaments to the requested competition scope."""
    normalized_scope = normalize_competition_scope(scope)
    tournaments = tournaments_df.copy()

    if normalized_scope == "all" or tournaments.empty:
        return tournaments

    if "tournament_name" not in tournaments.columns:
        # Without tournament names, the competition cannot be detected reliably.
        return tournaments

    detected_scopes = tournaments["tournament_name"].map(detect_tournament_scope)
    return tournaments[detected_scopes == normalized_scope].copy()


def _scoped_tournament_ids(
    tournaments_df: pd.DataFrame,
    scope: str,
) -> set[str]:
    if tournaments_df.empty or "tournament_id" not in tournaments_df.columns:
        return set()

    scoped_tournaments = filter_tournaments_by_scope(tournaments_df, scope)
    return set(scoped_tournaments["tournament_id"].dropna().astype(str))


def _scoped_match_ids(
    matches_df: pd.DataFrame,
    tournaments_df: pd.DataFrame,
    scope: str,
) -> set[str]:
    if matches_df.empty or "match_id" not in matches_df.columns:
        return set()

    scoped_matches = filter_matches_by_scope(matches_df, tournaments_df, scope)
    return set(scoped_matches["match_id"].dropna().astype(str))


def filter_matches_by_scope(
    matches_df: pd.DataFrame,
    tournaments_df: pd.DataFrame,
    scope: str = DEFAULT_COMPETITION_SCOPE,
) -> pd.DataFrame:
    """Filter matches by competition scope using tournament IDs or names."""
    normalized_scope = normalize_competition_scope(scope)
    matches = matches_df.copy()

    if normalized_scope == "all" or matches.empty:
        return matches

    tournament_ids = _scoped_tournament_ids(tournaments_df, normalized_scope)
    if tournament_ids and "tournament_id" in matches.columns:
        return matches[matches["tournament_id"].astype(str).isin(tournament_ids)].copy()

    if "tournament_name" in matches.columns:
        detected_scopes = matches["tournament_name"].map(detect_tournament_scope)
        return matches[detected_scopes == normalized_scope].copy()

    # Without tournament_id or tournament_name, match scope cannot be detected reliably.
    return matches


def filter_goals_by_scope(
    goals_df: pd.DataFrame,
    tournaments_df: pd.DataFrame,
    matches_df: pd.DataFrame | None = None,
    scope: str = DEFAULT_COMPETITION_SCOPE,
) -> pd.DataFrame:
    """Filter goals by competition scope."""
    normalized_scope = normalize_competition_scope(scope)
    goals = goals_df.copy()

    if normalized_scope == "all" or goals.empty:
        return goals

    tournament_ids = _scoped_tournament_ids(tournaments_df, normalized_scope)
    if tournament_ids and "tournament_id" in goals.columns:
        return goals[goals["tournament_id"].astype(str).isin(tournament_ids)].copy()

    if "tournament_name" in goals.columns:
        detected_scopes = goals["tournament_name"].map(detect_tournament_scope)
        return goals[detected_scopes == normalized_scope].copy()

    if matches_df is not None and "match_id" in goals.columns:
        match_ids = _scoped_match_ids(matches_df, tournaments_df, normalized_scope)
        if match_ids:
            return goals[goals["match_id"].astype(str).isin(match_ids)].copy()

    # Some derived datasets may lack tournament and match keys; keep a copy.
    return goals


def filter_penalty_kicks_by_scope(
    penalty_df: pd.DataFrame,
    tournaments_df: pd.DataFrame,
    matches_df: pd.DataFrame | None = None,
    scope: str = DEFAULT_COMPETITION_SCOPE,
) -> pd.DataFrame:
    """Filter penalty kicks by competition scope."""
    normalized_scope = normalize_competition_scope(scope)
    penalties = penalty_df.copy()

    if normalized_scope == "all" or penalties.empty:
        return penalties

    tournament_ids = _scoped_tournament_ids(tournaments_df, normalized_scope)
    if tournament_ids and "tournament_id" in penalties.columns:
        return penalties[penalties["tournament_id"].astype(str).isin(tournament_ids)].copy()

    if "tournament_name" in penalties.columns:
        detected_scopes = penalties["tournament_name"].map(detect_tournament_scope)
        return penalties[detected_scopes == normalized_scope].copy()

    if matches_df is not None and "match_id" in penalties.columns:
        match_ids = _scoped_match_ids(matches_df, tournaments_df, normalized_scope)
        if match_ids:
            return penalties[penalties["match_id"].astype(str).isin(match_ids)].copy()

    # Some derived datasets may lack tournament and match keys; keep a copy.
    return penalties


def filter_datasets_by_scope(
    datasets: dict[str, pd.DataFrame],
    scope: str = DEFAULT_COMPETITION_SCOPE,
) -> dict[str, pd.DataFrame]:
    """Filter a dataset collection to the requested competition scope."""
    normalized_scope = normalize_competition_scope(scope)
    if normalized_scope == "all":
        return {name: dataframe.copy() for name, dataframe in datasets.items()}

    tournaments = datasets.get("tournaments.csv", pd.DataFrame())
    matches = datasets.get("matches.csv", pd.DataFrame())
    filtered_tournaments = filter_tournaments_by_scope(tournaments, normalized_scope)
    filtered_matches = filter_matches_by_scope(
        matches,
        filtered_tournaments if not filtered_tournaments.empty else tournaments,
        normalized_scope,
    )

    scoped_tournament_ids = set()
    if "tournament_id" in filtered_tournaments.columns:
        scoped_tournament_ids = set(
            filtered_tournaments["tournament_id"].dropna().astype(str)
        )

    scoped_match_ids = set()
    if "match_id" in filtered_matches.columns:
        scoped_match_ids = set(filtered_matches["match_id"].dropna().astype(str))

    filtered: dict[str, pd.DataFrame] = {}
    for name, dataframe in datasets.items():
        current = dataframe.copy()

        if name == "tournaments.csv":
            filtered[name] = filtered_tournaments
        elif name == "matches.csv":
            filtered[name] = filtered_matches
        elif name == "goals.csv":
            filtered[name] = filter_goals_by_scope(
                current,
                filtered_tournaments,
                filtered_matches,
                normalized_scope,
            )
        elif name == "penalty_kicks.csv":
            filtered[name] = filter_penalty_kicks_by_scope(
                current,
                filtered_tournaments,
                filtered_matches,
                normalized_scope,
            )
        elif scoped_tournament_ids and "tournament_id" in current.columns:
            filtered[name] = current[
                current["tournament_id"].astype(str).isin(scoped_tournament_ids)
            ].copy()
        elif scoped_match_ids and "match_id" in current.columns:
            filtered[name] = current[
                current["match_id"].astype(str).isin(scoped_match_ids)
            ].copy()
        else:
            filtered[name] = current

    return filtered
