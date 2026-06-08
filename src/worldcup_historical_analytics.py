"""Historical World Cup analytics built from raw CSV tables."""

from __future__ import annotations

import pandas as pd


def build_tournament_overview(
    matches_df: pd.DataFrame,
    tournaments_df: pd.DataFrame,
    teams_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Build tournament-level match, team and goal summaries."""
    if tournaments_df.empty:
        return pd.DataFrame()
    tournaments = tournaments_df.copy()
    if "year" not in tournaments.columns:
        tournaments["year"] = _year_from_tournament_name(tournaments.get("tournament_name"))

    if matches_df.empty or "tournament_id" not in matches_df.columns:
        overview = tournaments[["tournament_id", "tournament_name", "year"]].copy()
        overview["matches_count"] = 0
        overview["goals_total"] = 0
        overview["goals_per_match"] = 0
        return overview

    matches = matches_df.copy()
    matches["home_team_score"] = pd.to_numeric(matches.get("home_team_score"), errors="coerce").fillna(0)
    matches["away_team_score"] = pd.to_numeric(matches.get("away_team_score"), errors="coerce").fillna(0)
    matches["goals_total_match"] = matches["home_team_score"] + matches["away_team_score"]
    group_stage = _bool_series(matches, "group_stage")
    knockout_stage = _bool_series(matches, "knockout_stage")

    summary = matches.groupby("tournament_id").agg(
        matches_count=("match_id", "nunique"),
        goals_total=("goals_total_match", "sum"),
        knockout_matches=("match_id", lambda values: int(knockout_stage.loc[values.index].sum())),
        group_matches=("match_id", lambda values: int(group_stage.loc[values.index].sum())),
    ).reset_index()
    summary["goals_per_match"] = (summary["goals_total"] / summary["matches_count"]).round(3)

    team_counts = _team_counts_by_tournament(matches)
    overview = tournaments.merge(summary, on="tournament_id", how="left").merge(
        team_counts,
        on="tournament_id",
        how="left",
    )
    overview["teams_count"] = overview.get("teams_count", pd.Series(dtype="float")).fillna(
        overview.get("count_teams", 0)
    )
    output_columns = [
        "tournament_id",
        "tournament_name",
        "year",
        "host_country",
        "matches_count",
        "teams_count",
        "goals_total",
        "goals_per_match",
        "knockout_matches",
        "group_matches",
    ]
    for column in output_columns:
        if column not in overview.columns:
            overview[column] = None
    return overview[output_columns].sort_values("year", na_position="last").reset_index(drop=True)


def build_team_historical_profile(
    matches_df: pd.DataFrame,
    teams_df: pd.DataFrame | None = None,
    goals_df: pd.DataFrame | None = None,
    team_appearances_df: pd.DataFrame | None = None,
    tournament_standings_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Build team-level historical World Cup profiles."""
    appearances = _build_team_match_rows(matches_df, team_appearances_df)
    if appearances.empty:
        return pd.DataFrame()

    appearances["match_date"] = pd.to_datetime(appearances.get("match_date"), errors="coerce")
    appearances["year"] = appearances["match_date"].dt.year
    grouped = appearances.groupby("team_name").agg(
        tournaments_played=("tournament_id", "nunique"),
        matches_played=("match_id", "nunique"),
        wins=("win", "sum"),
        draws=("draw", "sum"),
        losses=("lose", "sum"),
        goals_for=("goals_for", "sum"),
        goals_against=("goals_against", "sum"),
        knockout_matches=("knockout_stage", "sum"),
        last_tournament_year=("year", "max"),
        first_tournament_year=("year", "min"),
    ).reset_index()
    grouped["goal_difference"] = grouped["goals_for"] - grouped["goals_against"]
    grouped["win_rate"] = (grouped["wins"] / grouped["matches_played"]).round(4)
    grouped["goals_per_match"] = (grouped["goals_for"] / grouped["matches_played"]).round(3)

    if tournament_standings_df is not None and not tournament_standings_df.empty:
        titles = tournament_standings_df.copy()
        if {"team_name", "position"}.issubset(titles.columns):
            titles["position"] = pd.to_numeric(titles["position"], errors="coerce")
            title_counts = titles[titles["position"] == 1].groupby("team_name").size().reset_index(name="titles")
            finals = titles[titles["position"].isin([1, 2])].groupby("team_name").size().reset_index(name="finals_played")
            grouped = grouped.merge(title_counts, on="team_name", how="left").merge(finals, on="team_name", how="left")
    for column in ["titles", "finals_played"]:
        if column not in grouped.columns:
            grouped[column] = 0
        grouped[column] = grouped[column].fillna(0).astype(int)

    return grouped.sort_values(["matches_played", "win_rate"], ascending=[False, False]).reset_index(drop=True)


def build_goal_analytics(
    goals_df: pd.DataFrame,
    matches_df: pd.DataFrame | None = None,
    players_df: pd.DataFrame | None = None,
    teams_df: pd.DataFrame | None = None,
) -> dict[str, pd.DataFrame]:
    """Build goal scorer, tournament, team, minute and type summaries."""
    if goals_df.empty:
        empty = pd.DataFrame()
        return {
            "top_scorers": empty,
            "goals_by_tournament": empty,
            "goals_by_team": empty,
            "minute_distribution": empty,
            "goal_type_distribution": empty,
        }
    goals = goals_df.copy()
    player_name = _person_name(goals)
    goals["player_name"] = player_name

    top_scorers = goals.groupby(["player_id", "player_name", "team_name"], dropna=False).size().reset_index(name="goals")
    top_scorers = top_scorers.sort_values(["goals", "player_name"], ascending=[False, True]).head(50)
    goals_by_tournament = goals.groupby("tournament_name").size().reset_index(name="goals").sort_values("goals", ascending=False)
    goals_by_team = goals.groupby("team_name").size().reset_index(name="goals").sort_values("goals", ascending=False)

    if "minute_regulation" in goals.columns:
        minute_distribution = goals.copy()
        minute_distribution["minute_regulation"] = pd.to_numeric(minute_distribution["minute_regulation"], errors="coerce")
        minute_distribution["minute_bucket"] = pd.cut(
            minute_distribution["minute_regulation"],
            bins=[0, 15, 30, 45, 60, 75, 90, 130],
            labels=["1-15", "16-30", "31-45", "46-60", "61-75", "76-90", "90+"],
            include_lowest=True,
        )
        minute_distribution = minute_distribution.groupby("minute_bucket", observed=False).size().reset_index(name="goals")
    else:
        minute_distribution = pd.DataFrame()

    type_rows = []
    for column in ["own_goal", "penalty"]:
        if column in goals.columns:
            type_rows.append({"goal_type": column, "goals": int(_bool_series(goals, column).sum())})
    goal_type_distribution = pd.DataFrame(type_rows)

    return {
        "top_scorers": top_scorers.reset_index(drop=True),
        "goals_by_tournament": goals_by_tournament.reset_index(drop=True),
        "goals_by_team": goals_by_team.reset_index(drop=True),
        "minute_distribution": minute_distribution.reset_index(drop=True),
        "goal_type_distribution": goal_type_distribution,
    }


def build_discipline_analytics(
    bookings_df: pd.DataFrame,
    matches_df: pd.DataFrame | None = None,
    teams_df: pd.DataFrame | None = None,
) -> dict[str, pd.DataFrame]:
    """Build booking/card summaries with graceful fallbacks."""
    if bookings_df.empty:
        empty = pd.DataFrame()
        return {
            "cards_by_team": empty,
            "cards_by_tournament": empty,
            "cards_by_match": empty,
            "red_cards": empty,
        }
    bookings = bookings_df.copy()
    bookings["yellow_card"] = _bool_series(bookings, "yellow_card").astype(int)
    bookings["red_card"] = _bool_series(bookings, "red_card").astype(int)
    bookings["second_yellow_card"] = _bool_series(bookings, "second_yellow_card").astype(int)
    bookings["total_cards"] = bookings["yellow_card"] + bookings["red_card"] + bookings["second_yellow_card"]
    cards_by_team = bookings.groupby("team_name").agg(
        yellow_cards=("yellow_card", "sum"),
        red_cards=("red_card", "sum"),
        total_cards=("total_cards", "sum"),
    ).reset_index().sort_values("total_cards", ascending=False)
    cards_by_tournament = bookings.groupby("tournament_name").agg(
        yellow_cards=("yellow_card", "sum"),
        red_cards=("red_card", "sum"),
        total_cards=("total_cards", "sum"),
    ).reset_index().sort_values("total_cards", ascending=False)
    cards_by_match = bookings.groupby(["match_id", "match_name", "tournament_name"], dropna=False).agg(
        total_cards=("total_cards", "sum"),
        red_cards=("red_card", "sum"),
    ).reset_index().sort_values("total_cards", ascending=False)
    red_cards = bookings[bookings["red_card"] > 0].copy()
    return {
        "cards_by_team": cards_by_team.reset_index(drop=True),
        "cards_by_tournament": cards_by_tournament.reset_index(drop=True),
        "cards_by_match": cards_by_match.reset_index(drop=True),
        "red_cards": red_cards.reset_index(drop=True),
    }


def build_player_analytics(
    players_df: pd.DataFrame,
    player_appearances_df: pd.DataFrame | None = None,
    goals_df: pd.DataFrame | None = None,
    squads_df: pd.DataFrame | None = None,
) -> dict[str, pd.DataFrame]:
    """Build player and squad summaries."""
    players_by_country = pd.DataFrame()
    top_appearance_players = pd.DataFrame()
    player_goals = pd.DataFrame()
    squad_age_summary = pd.DataFrame()

    if players_df is not None and not players_df.empty and "player_id" in players_df.columns:
        players = players_df.copy()
        players["player_name"] = _person_name(players)
        if "country_name" in players.columns:
            players_by_country = players.groupby("country_name").size().reset_index(name="players").sort_values("players", ascending=False)

    if player_appearances_df is not None and not player_appearances_df.empty:
        appearances = player_appearances_df.copy()
        appearances["player_name"] = _person_name(appearances)
        top_appearance_players = appearances.groupby(["player_id", "player_name", "team_name"], dropna=False).size().reset_index(name="appearances")
        top_appearance_players = top_appearance_players.sort_values("appearances", ascending=False).head(50)

    if goals_df is not None and not goals_df.empty:
        goals = goals_df.copy()
        goals["player_name"] = _person_name(goals)
        player_goals = goals.groupby(["player_id", "player_name", "team_name"], dropna=False).size().reset_index(name="goals")
        player_goals = player_goals.sort_values("goals", ascending=False).head(50)

    return {
        "players_by_country": players_by_country.reset_index(drop=True),
        "top_appearance_players": top_appearance_players.reset_index(drop=True),
        "player_goals": player_goals.reset_index(drop=True),
        "squad_age_summary": squad_age_summary,
    }


def build_manager_analytics(
    managers_df: pd.DataFrame,
    manager_appearances_df: pd.DataFrame | None = None,
    manager_appointments_df: pd.DataFrame | None = None,
) -> dict[str, pd.DataFrame]:
    """Build manager summaries."""
    managers_by_country = pd.DataFrame()
    manager_appearances = pd.DataFrame()
    manager_tournament_counts = pd.DataFrame()
    if managers_df is not None and not managers_df.empty and "country_name" in managers_df.columns:
        managers_by_country = managers_df.groupby("country_name").size().reset_index(name="managers").sort_values("managers", ascending=False)
    if manager_appearances_df is not None and not manager_appearances_df.empty:
        apps = manager_appearances_df.copy()
        apps["manager_name"] = _person_name(apps)
        manager_appearances = apps.groupby(["manager_id", "manager_name", "country_name"], dropna=False).size().reset_index(name="appearances")
        manager_appearances = manager_appearances.sort_values("appearances", ascending=False)
        manager_tournament_counts = apps.groupby(["manager_id", "manager_name"], dropna=False)["tournament_id"].nunique().reset_index(name="tournaments")
        manager_tournament_counts = manager_tournament_counts.sort_values("tournaments", ascending=False)
    return {
        "manager_appearances": manager_appearances.reset_index(drop=True),
        "managers_by_country": managers_by_country.reset_index(drop=True),
        "manager_tournament_counts": manager_tournament_counts.reset_index(drop=True),
    }


def build_stadium_host_analytics(
    stadiums_df: pd.DataFrame,
    matches_df: pd.DataFrame | None = None,
    host_countries_df: pd.DataFrame | None = None,
) -> dict[str, pd.DataFrame]:
    """Build venue and host summaries."""
    matches_by_stadium = pd.DataFrame()
    matches_by_city = pd.DataFrame()
    host_country_summary = pd.DataFrame()
    if matches_df is not None and not matches_df.empty:
        matches = matches_df.copy()
        if "stadium_name" in matches.columns:
            matches_by_stadium = matches.groupby(["stadium_name", "city_name", "country_name"], dropna=False).size().reset_index(name="matches")
            matches_by_stadium = matches_by_stadium.sort_values("matches", ascending=False)
        if "city_name" in matches.columns:
            matches_by_city = matches.groupby(["city_name", "country_name"], dropna=False).size().reset_index(name="matches").sort_values("matches", ascending=False)
    if host_countries_df is not None and not host_countries_df.empty:
        host_country_summary = host_countries_df.groupby("team_name").size().reset_index(name="host_tournaments").sort_values("host_tournaments", ascending=False)
    return {
        "matches_by_stadium": matches_by_stadium.reset_index(drop=True),
        "matches_by_city": matches_by_city.reset_index(drop=True),
        "host_country_summary": host_country_summary.reset_index(drop=True),
    }


def build_qualified_teams_2026_context(
    qualified_teams_df: pd.DataFrame,
    teams_df: pd.DataFrame | None = None,
    ratings_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Build 2026 qualified-team context without inventing official qualifiers."""
    if qualified_teams_df.empty or "tournament_name" not in qualified_teams_df.columns:
        return pd.DataFrame(columns=["message"])
    mask = qualified_teams_df["tournament_name"].astype(str).str.contains("2026", na=False)
    context = qualified_teams_df[mask].copy()
    if context.empty:
        return pd.DataFrame([{"message": "Los CSV historicos no incluyen una lista completa de clasificados 2026."}])
    if ratings_df is not None and not ratings_df.empty and "model_team_name" in ratings_df.columns:
        context = context.merge(
            ratings_df,
            left_on="team_name",
            right_on="model_team_name",
            how="left",
        )
    return context.reset_index(drop=True)


def _build_team_match_rows(matches_df: pd.DataFrame, team_appearances_df: pd.DataFrame | None) -> pd.DataFrame:
    if team_appearances_df is not None and not team_appearances_df.empty:
        appearances = team_appearances_df.copy()
        for column in ["goals_for", "goals_against", "win", "draw", "lose"]:
            if column in appearances.columns:
                appearances[column] = pd.to_numeric(appearances[column], errors="coerce").fillna(0)
            else:
                appearances[column] = 0
        appearances["knockout_stage"] = _bool_series(appearances, "knockout_stage").astype(int)
        return appearances
    if matches_df.empty:
        return pd.DataFrame()
    rows = []
    for _, match in matches_df.iterrows():
        for side, opponent in [("home", "away"), ("away", "home")]:
            team_score = pd.to_numeric(pd.Series([match.get(f"{side}_team_score")]), errors="coerce").iloc[0]
            opponent_score = pd.to_numeric(pd.Series([match.get(f"{opponent}_team_score")]), errors="coerce").iloc[0]
            rows.append(
                {
                    "tournament_id": match.get("tournament_id"),
                    "tournament_name": match.get("tournament_name"),
                    "match_id": match.get("match_id"),
                    "match_date": match.get("match_date"),
                    "team_name": match.get(f"{side}_team_name"),
                    "goals_for": team_score or 0,
                    "goals_against": opponent_score or 0,
                    "win": int((team_score or 0) > (opponent_score or 0)),
                    "draw": int((team_score or 0) == (opponent_score or 0)),
                    "lose": int((team_score or 0) < (opponent_score or 0)),
                    "knockout_stage": int(bool(match.get("knockout_stage"))),
                }
            )
    return pd.DataFrame(rows)


def _team_counts_by_tournament(matches: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for tournament_id, group in matches.groupby("tournament_id"):
        teams = set(group.get("home_team_name", pd.Series(dtype="object")).dropna())
        teams.update(set(group.get("away_team_name", pd.Series(dtype="object")).dropna()))
        rows.append({"tournament_id": tournament_id, "teams_count": len(teams)})
    return pd.DataFrame(rows)


def _person_name(df: pd.DataFrame) -> pd.Series:
    family = df.get("family_name", pd.Series("", index=df.index)).fillna("")
    given = df.get("given_name", pd.Series("", index=df.index)).fillna("")
    family = family.replace({"not applicable": "", "Not Applicable": ""})
    given = given.replace({"not applicable": "", "Not Applicable": ""})
    return (given.astype(str).str.strip() + " " + family.astype(str).str.strip()).str.strip()


def _bool_series(df: pd.DataFrame, column: str) -> pd.Series:
    if column not in df.columns:
        return pd.Series(False, index=df.index)
    series = df[column]
    if pd.api.types.is_bool_dtype(series):
        return series.fillna(False)
    if pd.api.types.is_numeric_dtype(series):
        return series.fillna(0).astype(float) != 0
    return series.astype(str).str.casefold().isin(["true", "1", "yes", "y"])


def _year_from_tournament_name(series: pd.Series | None) -> pd.Series:
    if series is None:
        return pd.Series(dtype="float")
    return series.astype(str).str.extract(r"(\d{4})", expand=False).astype(float)
