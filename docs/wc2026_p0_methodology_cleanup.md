# WC2026 P0: limpieza metodologica y temporal

## Resultado

La fase P0 separa explicitamente el modelo 1X2 v4.1, la capa auxiliar de marcadores Poisson v3.1 y el motor de torneo. El predictor FastAPI, el backtest servido y el adaptador del simulador usan el contrato versionado `MatchDistribution`.

No se incorporaron APIs, proveedores ni features nuevas. Los cambios corrigen temporalidad, doble conteo live, contratos, defaults y claims; no constituyen aprobacion formal para produccion.

## Modos

| Modo | Uso | Cutoff y resultados live |
|---|---|---|
| `pre_tournament_frozen` | Simulacion completa previa al Mundial | Fija `as_of=2026-06-11`, desactiva overlay y usa el estado de equipo estrictamente anterior al inicio. No fija resultados reales. |
| `remaining_conditional` | Proyeccion actual del torneo | Fija resultados completados con fecha anterior a `as_of`; solo sortea pendientes. Overlay solo es elegible si el guard comprueba que no duplica el feature store. |
| `pre_match` | Prediccion de un partido | Usa exclusivamente eventos estrictamente anteriores a `forecast_date/as_of`. |
| `historical_replay_asof` | Replay y backtest temporal | Exige `as_of`, desactiva overlay y omite scorelines v3.1 porque no existe un snapshot historico point-in-time verificable de esos ratings. |

Los endpoints conservan aliases legacy (`team_a`, `prob_team_a_win`, `score_matrix`, etc.). Las rutas Poisson legacy aceptan `baseline_v1`, `fifa_weighted_v2`, `ensemble_v3` y `ensemble_v3_1`; v4.1 es el default del predictor 1X2 y del endpoint oficial fast, no del motor Poisson aislado. Las funciones Python fast de bajo nivel conservan `pre_tournament_frozen` como default por compatibilidad; el servicio/API y React envian explicitamente `remaining_conditional`.

## Temporalidad y overlay

`get_team_state_asof(team, as_of)` busca por fecha en el historial v4 y reconstruye Elo, forma y descanso usando solo eventos con `match_date < as_of`. Si no hay historia suficiente devuelve estado neutral y lo marca en `data_quality`.

El payload expone `data_cutoff`, `feature_store_cutoff`, `live_overlay_source_cutoff`, `live_overlay_enabled`, warnings estructurados y si el overlay se aplico. En modos frozen/replay nunca se aplica. En pre-match/remaining se desactiva cuando los resultados live ya aparecen en Elo/forma/feature store.

## Contrato servido

`backend/services/prediction_pipeline.py` es la ruta comun de prediccion y devuelve, entre otros:

- probabilidades raw y postprocesadas;
- lambdas Poisson y fuente de la matriz de marcador;
- versiones separadas para 1X2, scorelines y torneo;
- features, fuentes, cutoffs, warnings y calidad de datos;
- contrato `match_distribution_v1`.

El simulador fast incluye un adaptador `MatchDistribution` por matchup. La unificacion completa de todos los simuladores legacy queda fuera de P0.

## Comandos

Pruebas P0:

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests\test_p0_*.py
```

Backtest pequeno del payload realmente servido:

```powershell
.\.venv\Scripts\python.exe scripts\v4\backtest_served_payload.py --sample-size 25
```

Backtest por rango o completo:

```powershell
.\.venv\Scripts\python.exe scripts\v4\backtest_served_payload.py --min-date 2022-01-01 --max-date 2025-12-31 --sample-size 100
.\.venv\Scripts\python.exe scripts\v4\backtest_served_payload.py --full
```

Generar manifest de artefactos:

```powershell
.\.venv\Scripts\python.exe scripts\v4\generate_p0_manifest.py
```

El backtest escribe CSV, JSON y Markdown con accuracy, balanced accuracy, log loss, Brier, RPS, ECE y draw F1. Cada fila valida que `data_cutoff < as_of`.

## Riesgos que permanecen

- Poisson v3.1 no dispone de snapshots historicos completos; por eso `historical_replay_asof` no publica lambdas ni matrices de marcador.
- El snapshot frozen de v3.1 conserva la columna pre-live, pero la fecha efectiva de algunas fuentes secundarias no esta documentada a nivel fila. El manifest queda `approved_for_production=false`.
- La configuracion local de bracket conserva una aproximacion documentada para asignar mejores terceros.
- Los resultados eliminatorios empatados deben traer ganador o penales. Si faltan, el modo condicional falla de forma segura y no re-simula el partido.
- Los simuladores legacy conservan adaptadores por compatibilidad y no comparten aun toda la implementacion interna.

## P1: datos necesarios, no implementados aqui

- xG/xGA con cobertura 48/48;
- tiros y tiros a puerta;
- rosters verificables;
- lesiones y suspensiones;
- alineaciones;
- odds solo como benchmark externo;
- fixtures oficiales con kickoff y venue.

Tambien quedan para P1/P2 la validacion temporal de scorelines, fixtures/bracket totalmente oficiales, un model registry formal y modelos nuevos como Dixon-Coles o player-level. Ninguna de esas capas se simula con datos ficticios en P0.
