import pandas as pd

from src.odds.international.local_csv_adapter import load_local_csv_exports
from src.odds.international.local_xlsx_adapter import load_local_xlsx_exports
from src.odds.international.worldcup_schema import (
    WORLD_CUP_ODDS_COLUMNS,
    canonicalize_worldcup_odds,
)


def test_worldcup_odds_store_schema_and_no_vig_columns() -> None:
    raw = pd.DataFrame(
        [
            {
                "source": "local_csv",
                "source_fixture_id": "m1",
                "match_date": "2026-06-12",
                "competition": "FIFA World Cup 2026",
                "home_team_raw": "Mexico",
                "away_team_raw": "Canada",
                "bookmaker": "pinnacle",
                "market": "1x2",
                "odds_home": 2.10,
                "odds_draw": 3.30,
                "odds_away": 4.20,
            }
        ]
    )

    store = canonicalize_worldcup_odds(raw)
    row = store.iloc[0]

    for column in WORLD_CUP_ODDS_COLUMNS:
        assert column in store.columns
    assert row["competition_type"] == "fifa_world_cup"
    assert round(
        row["p_home_novig_mult"]
        + row["p_draw_novig_mult"]
        + row["p_away_novig_mult"],
        10,
    ) == 1.0


def test_local_csv_import_supports_generic_schema(tmp_path) -> None:
    path = tmp_path / "worldcup.csv"
    pd.DataFrame(
        [
            {
                "match_date": "2026-06-12",
                "competition": "FIFA World Cup 2026",
                "home_team": "Mexico",
                "away_team": "Canada",
                "bookmaker": "Pinnacle",
                "market": "1X2",
                "odds_home": 2.1,
                "odds_draw": 3.3,
                "odds_away": 4.2,
            }
        ]
    ).to_csv(path, index=False)

    frame, warnings = load_local_csv_exports(path)

    assert len(frame) == 1
    assert frame.iloc[0]["bookmaker"] == "pinnacle"
    assert frame.iloc[0]["market"] == "1x2"
    assert warnings.empty


def test_local_xlsx_import_supports_generic_schema(tmp_path) -> None:
    path = tmp_path / "worldcup.xlsx"
    pd.DataFrame(
        [
            {
                "match_date": "2026-06-12",
                "competition": "FIFA World Cup 2026",
                "home_team": "Mexico",
                "away_team": "Canada",
                "bookmaker": "Pinnacle",
                "market": "1X2",
                "odds_home": 2.1,
                "odds_draw": 3.3,
                "odds_away": 4.2,
            }
        ]
    ).to_excel(path, index=False)

    frame, warnings = load_local_xlsx_exports(path)

    assert len(frame) == 1
    assert frame.iloc[0]["bookmaker"] == "pinnacle"
    assert frame.iloc[0]["market"] == "1x2"
    assert warnings.empty
