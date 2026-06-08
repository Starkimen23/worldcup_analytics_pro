import pandas as pd

from src.enrichment_features.market_value_features import normalize_player_market_values


def test_normalize_player_market_values_returns_product_schema() -> None:
    raw = pd.DataFrame(
        {
            "player_id": ["p1"],
            "player_name": ["Jugador Premium"],
            "club": ["Club A"],
            "team_name": ["France"],
            "value_eur": [50_000_000],
            "source": ["manual_csv"],
            "source_updated_at": ["2026-06-01"],
        }
    )

    normalized = normalize_player_market_values(raw)

    assert normalized.to_dict("records")[0] == {
        "player_id": "p1",
        "player_name": "Jugador Premium",
        "team": "Club A",
        "national_team": "France",
        "market_value_eur": 50_000_000,
        "source": "manual_csv",
        "as_of_date": "2026-06-01",
    }
