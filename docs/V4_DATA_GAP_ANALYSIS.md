# V4 Data Gap Analysis

El objetivo de v4 es pasar de un modelo vendible a uno superior, temporalmente
defendible y calibrable. La matriz completa esta en `data/processed/diagnostics/v4_data_gap_matrix.csv`.

| gap | expected_importance | availability | candidate_source | legal_risk | technical_difficulty | probable_model_impact | priority |
| --- | --- | --- | --- | --- | --- | --- | --- |
| recent national-team form | high | partial_local_worldcup_only | martj42 international_results | low | medium | high | P0 |
| strength of schedule | high | partial_local_worldcup_only | martj42 + dynamic Elo | low | medium | high | P0 |
| FIFA rankings historical as-of | high | partial_historical_1992_2024_ingested | Dato-Futbol / FIFA official history or licensed API | medium | high | high | P0 |
| dynamic full international Elo | high | scaffold_built | martj42 international_results | low | medium | high | P0 |
| fixtures outside World Cups | high | missing_complete_source | martj42 international_results | low | medium | high | P0 |
| qualifiers and continental tournaments | high | missing_complete_source | martj42 / API-Football | low_to_medium | medium | high | P0 |
| injuries/suspensions | medium_high | api_key_required | API-Football | low_if_plan | medium | medium | P1 |
| final squad/current squad | high | partial_current_snapshot | API-Football / Transfermarkt open | medium | medium | high_forecast | P1 |
| probable XI/confirmed lineups | medium_high | api_key_required | API-Football lineups | low_if_plan | medium | medium_live | P1 |
| market odds benchmark | medium | not_configured | Football-Data.co.uk / odds API | medium | medium | medium | P2 |
| venue/home advantage | medium | venue_seed_only | FIFA schedule + verified geocoding | medium | medium | medium | P1 |
| travel/distance | medium | pending_schedule_geocode | FIFA schedule + geocoder | medium | medium | medium | P2 |
| rest days | medium_high | pending_schedule_dates | FIFA schedule | medium | low | medium | P1 |
| weather/climate/altitude | medium | pending_provider | Open-Meteo paid/commercial or licensed weather | medium | medium | medium | P2 |
| referee | low_medium | missing | API-Football if covered | low_if_plan | medium | low | P3 |
| penalty shootout tendency | medium | partial_worldcup | historical shootouts + martj42 shootouts | low | low | medium | P2 |
| confederation strength | medium | partial | dynamic Elo by confederation | low | low | medium | P2 |
| player availability | high_forecast | api_key_required | API-Football injuries/lineups | low_if_plan | medium | high_forecast | P1 |
| squad depth | medium_high | current_snapshot_only | Transfermarkt valuation dates | medium | medium | medium_high | P1 |
| star dependency | medium | current_snapshot_only | Transfermarkt player values | medium | low | medium | P2 |

## Interpretation

Las brechas P0 son bloqueantes para un v4 que supere de forma honesta a v3.1:
resultados internacionales completos, strength of schedule, Elo dinamico y FIFA
as-of historico. Sin esas piezas, v4 puede existir como scaffold/research, pero
no debe reemplazar produccion.
