# Data Explorer

El explorador de datos expone datasets mediante una lista blanca segura en FastAPI.

## Endpoints

- `GET /data/catalog`
- `GET /data/table/{table_name}`
- `GET /data/table/{table_name}/schema`
- `GET /data/team/{team}/profile`
- `GET /data/team/{team}/matches`
- `GET /data/team/{team}/goals`
- `GET /data/team/{team}/players`
- `GET /data/team/{team}/model-features`

## Seguridad

No se aceptan rutas de archivo arbitrarias. Solo se exponen CSVs historicos esperados y tablas procesadas registradas por nombre.

## Frontend

React usa:

- `/data-explorer`
- `/players`
- `/matches`
- `/goals`
- `/model-features`

Todos los textos visibles deben usar etiquetas profesionales en español.

## Estado real de implementacion

- CSV canonical historicos: implementado y visible mediante `/data/catalog` y `/data/table/{table_name}`.
- Historial de partidos: implementado como vista analitica en `/data/matches/summary`; el marcador se lee de `matches.score` con fallback a `home_team_score` y `away_team_score`.
- Filtros premium de partidos: torneo, anio, seleccion, fase, resultado y local/visitante.
- Busqueda optimizada: se limita a columnas textuales/relevantes en lugar de convertir todo el dataframe con `df.astype(str)` por request.
- Player analytics: implementado en `/data/players/summary`; posicion limpia, edad, apariciones, goles y tarjetas se agregan desde CSVs existentes.
- Player market value: se integra solo si existe `data/processed/enrichment/player_market_value.csv` con valores reales.
- Minutos de jugador: pendiente; los CSVs actuales no traen total de minutos jugados por jugador.
- Goles: implementado en `/data/goals/summary`; impacto de marcador queda pendiente porque no hay secuencia directa de score en la tabla.
- Explorador de Datos: mantiene allowlist segura, pero prioriza columnas visibles de usuario final y evita columnas de bajo valor como `female` o `key_id`.

## Paywall mock

Las rutas premium de datos usan guard por feature en backend con plan mock:

- `data_explorer`: Premium
- `players_explorer`: Premium
- `exports`: Pro, reservado para exportaciones avanzadas

El plan default de beta es `premium`. Para pruebas:

```text
X-Mock-Plan: free
MOCK_PLAN=free
```
