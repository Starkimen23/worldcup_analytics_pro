# Data Enrichment Roadmap

Esta fase agrega una capa de robustez de datos sin cambiar la logica dominante del modelo publico.

## Principio de producto

`model_score_v3` sigue siendo FIFA-dominante:

- 95% `fifa_component`
- 5% `supporting_data_component`

xG reciente y valor de plantilla solo alimentan diagnosticos, cobertura de datos y soporte opcional dentro del 5%.

## Outputs

- `data/processed/enrichment/team_xg_features.csv`
- `data/processed/enrichment/team_enrichment_features.csv`
- `data/processed/diagnostics/team_enrichment_unmatched.csv`
- `data/processed/enrichment/statsbomb_shots_xg.csv`
- `data/processed/enrichment/player_xg_features.csv`
- `data/processed/enrichment/player_advanced_stats.csv`
- `data/processed/enrichment/official_squads_statsbomb.csv`
- `data/processed/enrichment/team_market_value_features.csv`
- `data/processed/enrichment/player_market_value.csv`
- `data/processed/diagnostics/enrichment_provenance.csv`
- `data/processed/diagnostics/enrichment_validation_report.csv`

## Comandos

```powershell
python scripts/ingest_statsbomb_open_data.py
python scripts/ingest_transfermarkt_open_data.py
python scripts/build_team_enrichment_features.py
python scripts/search_model_v31_weights.py
python scripts/refresh_injuries_and_suspensions.py --league 1 --season 2026
python scripts/remove_empty_datasets.py --delete
python scripts/ingest_recent_xg_and_market_values.py --dry-run
python scripts/ingest_recent_xg_and_market_values.py --provider manual_csv
python scripts/refresh_xg_data.py --provider manual_csv
python scripts/rebuild_enrichment_and_validate.py
python scripts/build_team_model_ratings_v3.py
python scripts/build_team_model_ratings_v31.py
python scripts/backtest_model_v31.py
```

## Limitaciones

No se fabrican datos de xG ni valor de mercado. Si un proveedor no esta disponible, la app debe mostrar cobertura pendiente.

Los CSV procesados de enriquecimiento no se guardan cuando no tienen filas reales. Esto evita placeholders y schemas vacios en `data/`.

## Fuentes reales evaluadas

- StatsBomb Open Data: fuente principal de xG historico de selecciones, xG de jugadores, lineups/plantillas de partido y estadisticas avanzadas de eventos. Es automatizable desde GitHub, cacheable localmente y requiere atribucion a StatsBomb. Su cobertura gratuita es limitada a competiciones publicadas, no live 2026.
- dcaribou/transfermarkt-datasets: fuente principal de valor de mercado de jugadores y seleccion agregada. Dataset preparado con licencia CC0-1.0, actualizado semanalmente y descargable desde Cloudflare R2. Team value usa `national_teams.total_market_value` cuando existe; si falta, agrega top-26 jugadores por valor de mercado de esa seleccion. Debe revisarse riesgo comercial porque deriva de Transfermarkt.
- ScraperFC: se mantiene como adapter defensivo opcional. La documentacion publica expone scrapers de FBref, Sofascore, Transfermarkt y Understat, pero no se usa como fuente primaria si no hay cobertura estable/legal para selecciones.
- API-Football: legal via API key y plan gratuito limitado; util para live, lesiones y suspendidos cuando `API_FOOTBALL_KEY` esta configurada. No se usa para fabricar datos cuando no hay key.
- FBref/Sports Reference: no se automatiza por restricciones de uso/scraping y necesidad de permiso.
- Understat: no cubre Mundial/selecciones; se limita a ligas europeas via scraping no oficial. No se usa para este producto.
- Kaggle: puede contener mirrors utiles, pero requiere credenciales y licencias por dataset. Se prefiere el origen GitHub/R2 CC0 de dcaribou.
- World Cup Data repos/CSVs actuales: siguen siendo base historica de partidos, goles, tarjetas y apariciones; no contienen xG ni mercado.

## Estado real de implementacion

- Existing CSV canonical data: implementado y visible.
- Player analytics: implementado; apariciones, goles y tarjetas disponibles desde CSVs actuales.
- Match results: implementado; marcador calculado desde `matches.score` y scores local/visitante.
- xG ScraperFC: foundation implementada; ingesta real pendiente de proveedor estable/instalacion.
- xG StatsBomb Open Data: implementado; `team_xg_features.csv`, `statsbomb_shots_xg.csv`, `player_xg_features.csv`, `player_advanced_stats.csv` y `official_squads_statsbomb.csv` se generan solo con datos reales.
- Market value: implementado desde `dcaribou/transfermarkt-datasets`.
- Market value normalizado: implementado en `player_market_value.csv`; se muestra solo cuando contiene valores reales.
- `ensemble_v3_1`: implementado como capa conservadora. Si xG/market estan vacios, cae exactamente a `ensemble_v3`.
- `team_enrichment_features.csv`: implementado como tabla canonica de cruce por seleccion. Distingue datos disponibles, datos cruzados y datos usados por v3.1.
- Weight search v3.1: implementado con variantes A/B/C y salida en `model_v31_weight_search.csv` + `model_v31_selected_config.json`.
- Backtest v3 vs v3.1: implementado con Accuracy, Log Loss, Brier Score, calibration error y buckets de calibracion en el search CSV.
- API-Football: cliente, dry-run e ingesta de lesiones/suspensiones implementados; requiere `API_FOOTBALL_KEY` para uso real y no escribe CSV si la respuesta viene vacia.
- PDF reports: implementados como PDFs beta compactos; reportes editoriales avanzados pendientes.

## Ultima ejecucion validada

Fecha: 2026-06-04.

- StatsBomb World Cup masculino disponible: 8 temporadas (1958, 1962, 1970, 1974, 1986, 1990, 2018, 2022), 147 partidos, 3,904 tiros con xG, 890 jugadores con xG, 1,387 jugadores con eventos avanzados, 6,966 filas de lineups/plantillas de partido, 44 selecciones con xG.
- Transfermarkt Open Data: 47,701 jugadores descargados, 507,815 valuaciones historicas descargadas, 27,987 valores normalizados por jugador, 118 selecciones con valor agregado.
- Team enrichment canonico: 221 selecciones del modelo, 43 con xG cruzado, 115 con valor de plantilla cruzado, 41 con ambas senales, 104 en fallback sin enriquecimiento.
- Datasets vacios bajo `data/`: 0 despues de `python scripts/remove_empty_datasets.py`.
- v3.1 pesos seleccionados: 78% v3, 14% xG, 8% market value.
- v3.1 backtest aceptado: Accuracy 0.5264, Log Loss 1.019340, Brier 0.602482, calibration error 0.037001.
