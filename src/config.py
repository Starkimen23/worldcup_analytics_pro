"""Central project configuration."""

PROJECT_NAME = "DraftAnalytica WC2026"
APP_VERSION = "0.1.0"
RANDOM_SEED = 42
DEFAULT_ENCODING = "utf-8"
DEFAULT_COMPETITION_SCOPE = "mens_world_cup"
FIFA_MENS_RANKING_URL = "https://inside.fifa.com/fifa-world-ranking/men"

SUPPORTED_COMPETITION_SCOPES = {
    "mens_world_cup": "FIFA Men's World Cup",
    "womens_world_cup": "FIFA Women's World Cup",
    "all": "All available tournaments",
}

EXPECTED_RAW_CSV_FILES: list[str] = [
    "award_winners.csv",
    "awards.csv",
    "bookings.csv",
    "confederations.csv",
    "goals.csv",
    "group_standings.csv",
    "groups.csv",
    "host_countries.csv",
    "manager_appearances.csv",
    "manager_appointments.csv",
    "managers.csv",
    "matches.csv",
    "penalty_kicks.csv",
    "player_appearances.csv",
    "players.csv",
    "qualified_teams.csv",
    "referee_appearances.csv",
    "referee_appointments.csv",
    "referees.csv",
    "squads.csv",
    "stadiums.csv",
    "substitutions.csv",
    "team_appearances.csv",
    "teams.csv",
    "tournament_stages.csv",
    "tournament_standings.csv",
    "tournaments.csv",
]
