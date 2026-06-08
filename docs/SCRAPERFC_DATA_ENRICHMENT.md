# ScraperFC Data Enrichment

La integracion de ScraperFC queda como foundation defensiva para datos opcionales, no como fuente primaria.

- xG reciente por seleccion.
- Valor de mercado por jugador y plantilla.
- Reporte de cobertura por seleccion.

Las fuentes primarias reales actuales son:

- StatsBomb Open Data para xG historico, xG de jugadores, lineups de partido y estadisticas avanzadas.
- dcaribou/transfermarkt-datasets para valor de mercado de jugadores y seleccion.

## Dry-run

```powershell
python scripts/ingest_recent_xg_and_market_values.py --dry-run
```

El dry-run no ejecuta requests ni escribe archivos.

## Archivos esperados

- `data/external/scraperfc/xg_recent.csv`
- `data/external/scraperfc/player_market_values.csv`
- `data/external/scraperfc/xg_manual.csv` opcional para fallback manual
- `data/external/scraperfc/player_market_values_manual.csv` opcional para fallback manual
- `data/external/scraperfc/squad_market_values.csv`
- `data/processed/diagnostics/scraperfc_coverage_report.csv`
- `data/processed/diagnostics/enrichment_provenance.csv`
- `data/processed/enrichment/player_market_value.csv`

Si ScraperFC no esta instalado o cambia su API, el pipeline no debe romperse ni escribir CSVs vacios.

## Estado real de implementacion

- Cliente defensivo: implementado en `src/data_ingestion/scraperfc_client.py`.
- Ingesta real xG via ScraperFC: pendiente de proveedor estable; no se inventa data.
- Ingesta real market value via ScraperFC: pendiente de proveedor estable; no se inventa data.
- Script dry-run: implementado en `scripts/ingest_recent_xg_and_market_values.py`.
- Diagnostico de disponibilidad: implementado en `scripts/check_scraperfc_availability.py`.
- Outputs procesados: `team_xg_features.csv` y `team_market_value_features.csv` no se guardan si no contienen filas reales.
- Frontend: estado visible en `Features del Modelo` como "Cobertura de enriquecimiento".

## FASE 4 - fallback manual y provenance

El proveedor ScraperFC se trata como opcional. Si no esta instalado o no ofrece cobertura estable para Mundial/selecciones, el pipeline usa estado explicito `not_available_by_provider` y no fabrica datos.

Refresh manual de xG:

```powershell
python scripts/refresh_xg_data.py --provider manual_csv
```

Ingesta completa xG + market value:

```powershell
python scripts/ingest_recent_xg_and_market_values.py --provider manual_csv
```

Si existen los CSV manuales, el adapter los normaliza. Si no existen, registra provenance y elimina cualquier output vacio:

- `team_xg_features.csv`
- `team_market_value_features.csv`
- `player_market_value.csv`
- `enrichment_provenance.csv`

Schema normalizado de valor de mercado:

```text
player_id, player_name, team, national_team, market_value_eur, source, as_of_date
```

La UI solo muestra columnas de valor de mercado cuando hay valores reales.

## Pipelines primarios actuales

```powershell
python scripts/ingest_statsbomb_open_data.py --season 2022
python scripts/ingest_transfermarkt_open_data.py
python scripts/remove_empty_datasets.py --delete
```

`scripts/remove_empty_datasets.py` debe quedar en cero despues de cualquier refresh productivo.
