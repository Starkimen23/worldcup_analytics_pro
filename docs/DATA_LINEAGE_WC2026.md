# Linaje de datos WC2026

Generado: 2026-06-06 15:52:01 UTC

## Pipeline historico base

```text
data/raw/*.csv
-> scripts/build_processed_tables.py
-> data/processed/*.csv
-> src/canonical.py
-> data/processed/canonical/fact_matches.csv + dim_teams.csv
-> src/features.py
-> data/processed/features/team_historical_features.csv
-> src/ratings.py
-> data/processed/ratings/team_internal_ratings.csv
-> src/team_lineage.py
-> adjusted_power_rating / ranking_score
```

Transformaciones clave: limpieza ligera de strings, canonicalizacion de
partidos/equipos, expansion de partidos a registros por equipo, agregados
historicos, componentes de ataque/defensa/experiencia/penales/exito y
shrinkage por confiabilidad.

Validaciones esperadas: presencia de scores, fechas, equipos, IDs de partido,
rangos de goles, cobertura de equipos y no duplicacion accidental de joins.

Consumo: ratings, backtests, data explorer, perfiles de equipo y reportes.

## Pipeline FIFA y v2

```text
data/external/fifa/fifa_mens_ranking_manual.csv or latest.csv
-> src/fifa_ranking.py
-> FIFA points/rank normalized to fifa_current_strength_score
-> src/model_ratings_v2.py
-> data/processed/ratings/team_model_ratings_v2.csv
```

El join usa normalizacion de nombres y aliases. La formula v2 combina FIFA,
historico y confiabilidad; si no hay FIFA, aplica fallback conservador sobre
historico.

Consumo: v3, v3.1, rankings, Poisson, Match Center y Simulator.

## Pipeline Elo

```text
fact_matches
-> src/elo_ratings.py
-> chronological Elo updates
-> data/processed/ratings/team_elo_ratings.csv
```

Transformaciones: Elo inicial 1500, K=40, multiplicador por diferencia de
goles y actualizacion cronologica por resultado. El score normalizado 0-100 se
usa como soporte, no como unico modelo productivo.

## Pipeline StatsBomb xG

```text
data/external/statsbomb/competitions.json + events/*.json + lineups/*.json
-> src/data_ingestion/statsbomb_open_data.py
-> statsbomb_shots_xg.csv
-> player_xg_features.csv
-> player_advanced_stats.csv
-> official_squads_statsbomb.csv
-> team_xg_features.csv
```

Transformaciones: filtros de Mundial masculino cubierto, extraccion de tiros
con `statsbomb_xg`, agregados jugador/equipo, xG for/against/diff por partido y
scores 0-100 de soporte. Validacion: no inventar eventos ausentes; equipos sin
cobertura quedan como fallback.

## Pipeline Transfermarkt / mercado

```text
Transfermarkt open datasets
-> src/data_ingestion/transfermarkt_open_data.py
-> player_market_value.csv
-> src/enrichment_features/market_value_features.py
-> team_market_value_features.csv
```

Transformaciones: normalizacion de jugador/equipo, seleccion de valores
actuales, agregado por seleccion o top 26, score 0-100 y diagnosticos de
cobertura.

## Pipeline enriquecimiento canonico

```text
team_model_ratings_v3.csv
-> team_xg_features.csv + team_market_value_features.csv
-> src/enrichment_features/team_enrichment_features.py
-> team_enrichment_features.csv
-> src/model_ratings_v31.py
-> team_model_ratings_v31.csv
```

El enriquecimiento canonico alinea proveedores con nombres normalizados. Equipos
sin xG/mercado no reciben datos ficticios: conservan v3 como fallback.

## Pipeline modelo a probabilidades

```text
team_model_ratings_v31.csv
-> backend/services/model_service.py
-> src/models/poisson.py
-> lambdas por equipo
-> score matrix
-> 1X2 probabilities
-> backend/services/simulation_service.py
-> API
-> frontend/react_app
```

Endpoints principales:

- `POST /predict/match`: prediccion Poisson de partido.
- `POST /simulate/match`: Monte Carlo de partido.
- `POST /simulate/world-cup-2026/official`: simulador oficial aproximado.
- `GET /rankings/model`: rankings.
- `GET /data/catalog` y `GET /data/table/{table_name}`: Data Explorer.
- `GET /world-cup-2026/official-groups`: grupos oficiales locales.
- `GET /reports/*`: reportes PDF.

## Consumo frontend

- Rankings: rankings v3.1/v3/v2 y grupos oficiales.
- Match Center: ranking, prediccion, simulacion, xG, scorelines y heatmap.
- Simulator: grupos, bracket local, Monte Carlo oficial y muestras.
- Groups/Teams/Players/Data Explorer/Reports: tablas procesadas, perfiles y
  descargas autenticadas.
