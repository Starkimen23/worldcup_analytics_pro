# API-Football Live Updates

Esta capa prepara actualizaciones live sin consumir cuota accidentalmente.

## Variables

```env
API_FOOTBALL_KEY=
API_FOOTBALL_BASE_URL=https://v3.football.api-sports.io
```

No subas claves reales al repositorio.

## Dry-run

```powershell
python scripts/update_worldcup_live_data.py --dry-run --max-requests 5
```

El dry-run imprime endpoints planeados y no escribe archivos.

## Outputs

- `data/external/api_football/*.json`
- `data/processed/live/live_matches.csv`
- `data/processed/live/live_goals.csv`
- `data/processed/live/live_group_standings.csv`

## Reglas

- Usar `--max-requests` para limitar cuota.
- No descargar en loops agresivos.
- No exponer API keys en logs.

## Estado real de implementacion

- Cliente API-Football: implementado en `src/data_ingestion/api_football_client.py`.
- Dry-run sin cuota: implementado en `scripts/update_worldcup_live_data.py --dry-run`.
- Diagnostico de configuracion: implementado en `scripts/check_api_football_config.py`.
- Ping real: solo con `--ping`; puede gastar una solicitud.
- API key: pendiente si `API_FOOTBALL_KEY` no esta configurada.
- Tournament IDs / fixtures oficiales live: pendientes de definir cuando se use proveedor real.
- Frontend: estado visible en `Features del Modelo`.
