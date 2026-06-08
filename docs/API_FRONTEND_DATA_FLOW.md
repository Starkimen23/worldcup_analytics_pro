# API y flujo frontend

Generado: 2026-06-06 15:52:01 UTC

## Principio de flujo

```text
CSV/JSON local
-> backend service
-> API route
-> frontend lib/api.ts
-> frontend adapters
-> page/component
```

El frontend define `ensemble_v3_1` como modelo default visible. El backend puede
usar v3 si el cliente no manda version; por eso las pantallas de Match Center y
Simulator mandan explicitamente la version seleccionada.

## Mapa por modulo

| modulo | endpoints | datasets/servicios | visualizacion |
| --- | --- | --- | --- |
| Rankings | GET /rankings/model | team_model_ratings_v31/v3/v2, groups | Rankings page, Teams |
| Match Center | POST /predict/match, POST /simulate/match | ratings, Poisson, enrichment | 1X2, xG, scorelines, heatmap |
| Simulator | POST /simulate/world-cup-2026/official, /official/once | official groups, bracket slots, cache | Tournament probabilities |
| Groups | GET /world-cup-2026/official-groups | official group CSV | Group tables |
| Data Explorer | GET /data/catalog, GET /data/table/{table_name} | allowlisted processed tables | Tables and summaries |
| Players | GET /data/players/summary, /data/players/{id} | StatsBomb/market player tables | Player profiles |
| Reports | GET /reports/* | ratings, groups, predictions | PDF downloads |

## Transformaciones backend

- `model_service.py` carga ratings y construye modelos Poisson por version.
- `simulation_service.py` une prediccion, enrichment, explicaciones, warnings y
  disclaimers.
- `ranking_service.py` prefiere v3.1 y cae a v3/v2/ranking si falta una columna.
- `data.py` expone solo tablas allowlisted para Data Explorer.
- `world_cup_2026.py` expone grupos y partidos locales oficiales.
- `reports.py` genera PDFs desde servicios y datasets ya procesados.

## Transformaciones frontend

- `frontend/react_app/src/lib/api.ts` centraliza requests y token auth.
- `frontend/react_app/src/lib/adapters.ts` normaliza respuestas para graficas y
  tablas, eligiendo el primer score disponible entre v3.1, v3, v2 y ranking.
- Las paginas aplican filtros, ordenamientos y formatos de porcentaje/moneda.

## Riesgos de comunicacion

- No presentar una probabilidad como certeza.
- Mostrar cobertura xG/mercado cuando afecte la interpretacion.
- Distinguir simulador oficial aproximado de bracket oficial definitivo.
- Evitar comparar metricas de validacion con scopes distintos.
