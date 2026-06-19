# P1A — auditoría de data y scripts existentes

**Corte local:** 18 de junio de 2026. **Rama:** `main` en `398fd2d`, limpia y alineada con `origin/main` al inicio de P1A. **Política:** no se descargó data nueva, no se usaron APIs nuevas y no se modificaron artefactos P0/v4.1/v3.1.

## Resumen ejecutivo

El repositorio ya contiene un núcleo histórico útil: 49,421 partidos internacionales (1872-11-30 a 2026-06-16), Elo dinámico, forma as-of, 67,894 snapshots FIFA por puntos (1992-12-31 a 2024-09-19) y 3,904 tiros StatsBomb con xG match-level. Esto alcanza para construir forma con decay, ataque/defensa separados, ajuste por rival, FIFA as-of y un pequeño bloque xG con coverage flags.

No es defendible usar market value como feature histórica de selección en P1A. Aunque `player_market_value.csv` contiene fechas de valoración, la asociación a selección/convocatoria no tiene vigencia temporal por partido y no permite reconstruir una plantilla nacional as-of sin supuestos. El snapshot agregado 2026 es explícitamente forecast-only. Fixtures, lineups, bajas y odds normalizados siguen vacíos.

Hallazgos de calidad importantes:

- `fifa_rankings_asof.csv` tiene puntos históricos, pero su columna `rank` está 100% vacía; P1A deriva el rango por orden descendente de puntos dentro de cada fecha sin alterar el archivo v4.
- Hay 140 grupos equipo-fecha con más de un registro. Como no existe kickoff time, P1A calcula todas las features de una fecha antes de actualizar el estado de ese día.
- StatsBomb permite reconstruir xG as-of por partido, pero solo cubre 44 selecciones históricas y aproximadamente 30/48 WC2026.
- El live open-data contiene 23 resultados a este corte; pertenece a la ruta live/P0 y no se usa para introducir features especiales en el training P1A.

## A. Datasets existentes

La cobertura 48/48 es una aproximación por nombres normalizados contra `world_cup_2026_groups_official.csv`; aliases como Korea Republic/South Korea pueden mover el conteo bruto en una unidad. “Histórico usable” significa que existe una ruta temporal defendible, no que toda fila tenga cobertura.

| Ruta | Filas | Fechas / entidades | Timestamp efectivo | Histórico usable | Forecast-only | Riesgo de leakage | Cobertura WC2026 | Uso actual |
|---|---:|---|---|---|---|---|---:|---|
| `data/processed/v4/international_matches_clean.csv` | 49,421 | 1872-11-30–2026-06-16; 339 equipos | `match_date` | Sí, target y eventos | No | Bajo si el cutoff es estricto; riesgo intradía sin batching | 48/48 | Base de Elo, forma, v4.1 y serving |
| `data/processed/v4/team_dynamic_elo_asof.csv` | 49,421 | mismo rango; 339 equipos | `match_date` | Sí; columnas prepartido | No | Medio por orden secuencial en fechas duplicadas | 48/48 | `elo_diff` de v4.1 |
| `data/processed/v4/team_form_asof_features.csv` | 98,842 | mismo rango; equipo-partido | `match_date` | Sí | No | Medio por orden intradía; resto bajo | 48/48 | puntos10, DG10, rival y descanso de v4.1 |
| `data/processed/v4/match_feature_store_asof.csv` | 49,421 | 1872-11-30–2026-06-16 | match + FIFA dates | Core sí | Market no | Alto si se consumen columnas `current_snapshot_feature` | 48/48 core | Training v4/v4.1; market/FIFA no entran al vector actual |
| `data/processed/v4/fifa_rankings_asof.csv` | 67,894 | 1992-12-31–2024-09-19; 230 equipos | `ranking_date` | Sí para puntos; rank derivable | No | Bajo con join `< match_date`; stale después de 2024 | ~44/48 por nombre | Presente en store; no usado por v4.1 |
| `data/external/fifa/fifa_mens_ranking_latest.csv` | 211 | snapshot actual; 211 equipos | `fifa_last_updated` vacío | No | Sí | Alto en backtest histórico | ~46/48 por nombre | v3/v3.1, ranking/UI y heurísticas del torneo |
| `data/processed/v4/team_squad_market_asof_features.csv` | 221 | snapshot 2026-06-04 | `last_updated` | No | Sí | Alto histórico | ~45/48 por nombre; valores reales ~42/48 | Contexto y v3.1 indirecto; no v4.1 |
| `data/processed/enrichment/player_market_value.csv` | 27,987 | valoraciones 2005-12-02–2026-02-27; 1,093 entidades de selección/club | `as_of_date` | No todavía: falta roster nacional efectivo as-of | Sí/contexto | Alto si se agrega por selección histórica usando afiliación actual | ~41/48 | Agregado de mercado y UI |
| `data/processed/enrichment/statsbomb_shots_xg.csv` | 3,904 tiros | 1958-06-24–2022-12-18; 44 selecciones | `match_date` | Sí, match-level y estricto | No | Bajo si se agrega solo con fechas previas | ~30/48 | Contexto/v3.1; P1A lo usa con coverage |
| `data/processed/enrichment/team_xg_features.csv` | 44 | snapshot agregado, sin fecha por fila | Ninguno | No como histórico | Sí/contexto | Alto histórico | ~30/48 | `recent_xg_score` indirecto en v3.1 |
| `data/processed/enrichment/official_squads_statsbomb.csv` | 6,966 | 1958-06-24–2022-12-18; 44 selecciones | `match_date` | Sí para estudios históricos de alineación | No para WC2026 | Medio: minutos/lineup deben cortarse antes del target | ~30/48 histórico | UI/contexto, no v4.1 |
| `data/processed/squads.csv` | 13,843 | plantillas de Mundiales; 88 selecciones | torneo/año implícito | Sí para Mundiales históricos | No | Bajo con torneo correcto | ~40/48 histórico | UI/analytics histórica |
| `data/processed/v4/wc2026_context_features.csv` | 72 | cruces de grupos; 48 equipos | fechas vacías | No | Scaffold forecast | N/A; señales vacías | 48/48 nombres | No modelado |
| `data/processed/v4/wc2026_venue_context.csv` | 16 | sedes host | sin effective/retrieved | No todavía | Scaffold forecast | Medio si se inventan clima/altitud; hoy vacíos | 0 equipos (dataset de sedes) | No modelado |
| `data/processed/v4/fixtures_latest.csv` | 0 | schema solamente | `match_date`, `updated_at` vacíos | No | Sí | N/A | 0/48 | Ninguno |
| `data/processed/v4/lineups_latest.csv` | 0 | schema solamente | `availability_time`, `updated_at` vacíos | No | Sí | N/A | 0/48 | Ninguno |
| `data/processed/v4/injuries_suspensions_latest.csv` | 0 | schema solamente | `fixture_date`, `updated_at` vacíos | No | Sí | N/A | 0/48 | Ninguno |
| `data/processed/v4/odds_latest.csv` | 0 | schema solamente | `updated_at` vacío | No | Sí/benchmark | N/A | 0/48 | Ninguno |
| `data/processed/v4/football_data_odds_benchmark.csv` | 0 | schema solamente | `match_date` vacío | No | Benchmark | N/A | 0/48 | Ninguno |
| `data/processed/live/live_worldcup_open_results.csv` | 23 | 2026-06-11–2026-06-17; 46 equipos observados | `match_date`, `updated_at=2026-06-18` | Solo replay/live con cutoff | Sí/live | Alto si se mezcla con backtest o se cuenta dos veces | 46/48 observados | calibración/live P0 y guardrail overlay |

### Columnas auditadas

- `international_matches_clean.csv`: `match_date`, `home_team`, `away_team`, `home_score`, `away_score`, `tournament`, `neutral`, `country`, `city`, `source`, `match_importance`, `is_friendly`, `is_qualifier`, `is_major_tournament`, `team_name_normalized_home`, `team_name_normalized_away`, `match_key`.
- `team_dynamic_elo_asof.csv`: `match_index`, match/score/result fields, `match_importance`, `neutral`, `home_advantage_points`, `elo_pre_home`, `elo_pre_away`, `elo_diff_pre`, `expected_home_result`, `k_factor`, `elo_change_home`, `elo_post_home`, `elo_post_away`, normalized names, `leakage_safe_feature`.
- `team_form_asof_features.csv`: match/team/opponent/side fields, `last_5_points`, `last_10_points`, `last_20_points`, GF/GA/DG10, win/clean-sheet rates, opponent-adjusted points/DG, average opponent Elo, rest, competitive/friendly/major form, matches available, opponent Elo y leakage flag.
- `match_feature_store_asof.csv`: identidad/target, Elo, forma10, rival/rest, FIFA rank/points/date/status, squad market/top5, status temporal y flags leakage/current/forecast/missing (41 columnas).
- `fifa_rankings_asof.csv`: `ranking_date`, `team`, `rank`, `points`, `confederation`, `source`, `team_normalized`, `asof_completeness`.
- `fifa_mens_ranking_latest.csv`: `fifa_rank`, `fifa_team_name`, `fifa_points`, `fifa_confederation`, `fifa_last_updated`, `fifa_source_url`, `fifa_team_key`.
- `team_squad_market_asof_features.csv`: equipo, total/top26/mediana, cobertura de jugadores, dependencia top5, depth proxy, age/club proxies, status/source/date y flags temporales (17 columnas).
- `player_market_value.csv`: `player_id`, `player_name`, `team`, `national_team`, `market_value_eur`, `source`, `as_of_date`.
- `statsbomb_shots_xg.csv`: competición/temporada/partido/fecha/equipos/marcador, evento/minuto/equipo/jugador/posición, `statsbomb_xg`, outcome/body part/shot type/source (22 columnas).
- `team_xg_features.csv`: `team_name`, `matches_with_xg`, xG for/against/diff por partido, recent/coverage score y status.
- `official_squads_statsbomb.csv`: competición/temporada/partido/fecha/equipos/marcador, equipo/jugador/dorsal/país/posición/minutos/source (20 columnas).
- `squads.csv`: IDs de torneo/equipo/jugador, nombres, código, dorsal y posición (12 columnas).
- Los cinco scaffolds `fixtures`, `lineups`, `injuries`, `odds` y benchmark contienen exactamente los schemas visibles en sus headers; todos tienen cero filas. `wc2026_context_features` tiene 19 columnas de fecha, venue, clima, travel, rest y ventajas, pero las señales aún están vacías.

## B. Scripts existentes

`RUN_NOW` significa seguro y útil con inputs locales para P1A. `RUN_DRY_ONLY` significa que el dry-run es seguro pero la ejecución real toca rutas existentes o red. No se ejecutaron conectores web/API en esta fase.

| Script | Función / inputs → outputs | Internet / secrets | Dry-run y sobrescritura | Recomendación |
|---|---|---|---|---|
| `scripts/v4/ingest_international_results.py` | local/martj42/live → `international_matches_clean.csv` | opcional GitHub | Sí; `--force` reemplaza v4 | `RUN_DRY_ONLY` |
| `scripts/v4/build_dynamic_elo_asof.py` | matches v4 → Elo v4 | No | Sí; `--force` reemplaza | `RUN_DRY_ONLY` (P1A usa builder versionado) |
| `scripts/v4/build_team_form_asof_features.py` | matches+Elo → form v4 | No | Sí; `--force` reemplaza; orden intradía | `NEEDS_FIX_BEFORE_RUN` |
| `scripts/v4/build_v4_feature_store.py` | matches/Elo/form/FIFA/market → store+diagnósticos v4 | No | Sí; `--force` reemplaza | `RUN_DRY_ONLY` |
| `scripts/v4/ingest_fifa_rankings_history.py` | current/local/Dato-Futbol → FIFA as-of | opcional GitHub; sin secret | Sí; reemplaza v4 y no deriva rank faltante | `RUN_DRY_ONLY` |
| `scripts/update_fifa_ranking.py` | manual/best-effort FIFA → latest | opcional web; sin secret | Sí; escribe snapshot existente | `RUN_DRY_ONLY` |
| `scripts/merge_fifa_rankings.py` | latest+ratings → ratings FIFA | No | No; sobrescribe ruta ratings | `LEGACY_ONLY` |
| `scripts/v4/build_squad_market_asof_features.py` | enrichment market → snapshot v4 | No | Sí; `--force`; forecast-only | `RUN_DRY_ONLY` |
| `scripts/ingest_statsbomb_open_data.py` | StatsBomb open → events/lineups/xG/squads | Sí, open data; sin secret | No dry-run; `--refresh` | `NEEDS_FIX_BEFORE_RUN` |
| `scripts/ingest_transfermarkt_open_data.py` | dcaribou/Transfermarkt → players/valuations | Sí; sin secret | No dry-run; `--refresh` | `NEEDS_FIX_BEFORE_RUN` |
| `scripts/ingest_recent_xg_and_market_values.py` | ScraperFC/manual → xG/market/enrichment | proveedor opcional | Sí; ejecución escribe rutas actuales | `RUN_DRY_ONLY` |
| `scripts/refresh_xg_data.py` | wrapper manual/ScraperFC | opcional | Sí | `RUN_DRY_ONLY` |
| `scripts/build_team_enrichment_features.py` | xG+market+ratings → team enrichment | No | No dry-run; reemplaza enrichment | `LEGACY_ONLY` |
| `scripts/rebuild_enrichment_and_validate.py` | rebuild xG/market y ratings v3 | No | No; reemplaza v3 | `DO_NOT_RUN` |
| `scripts/v4/ingest_api_football_pre_match.py` | intenta fixtures y crea schemas de fixtures/lineups/injuries/odds | `API_FOOTBALL_KEY` | Sí, pero ejecución termina escribiendo outputs vacíos/scaffold | `DO_NOT_RUN` |
| `scripts/check_api_football_config.py` | revisa configuración; ping opt-in | key solo si ping | Sin escritura; no usar `--ping` | `RUN_NOW` solo diagnóstico, fuera de P1A |
| `scripts/refresh_injuries_and_suspensions.py` | API-Football → enrichment injuries | `API_FOOTBALL_KEY` | Sí; puede borrar output vacío | `DO_NOT_RUN` |
| `scripts/v4/ingest_football_data_odds.py` | URL/local football-data → benchmark | Sí si URL | Sí; escribe benchmark v4 | `DO_NOT_RUN` en P1A |
| `scripts/check_scraperfc_availability.py` | inspecciona paquete/adapters sin scraping | No | No escribe | `RUN_NOW` diagnóstico |
| `scripts/update_v4_data_daily.py` | orquesta live, API, FIFA y rebuild v4 con snapshots | Internet y API env | Sí; real reemplaza stack v4 aunque crea backup | `DO_NOT_RUN` durante P1A |
| `scripts/v4/train_v4_candidate_model.py` | store v4 → softmax legacy | No | Sí; real reemplaza diagnósticos v4 | `LEGACY_ONLY` |
| `scripts/v4/train_v4_1_weighted_model.py` | store v4 → v4.1 weights/metrics | No | Sí; real reemplaza artefactos activos | `DO_NOT_RUN` |
| `scripts/backtest_model_v31.py` | ratings actuales → backtest v3.1 | No | Escribe diagnostics; baseline con leakage | `LEGACY_ONLY` |
| `scripts/backtest_poisson.py`, `backtest_poisson_diagnostics.py` | histórico Mundial + ratings → reportes | No | Escriben rutas existentes | `LEGACY_ONLY` |
| `scripts/audit_model_scientific.py` | inventario/calibración v3.x | No | No dry-run; reemplaza múltiples diagnostics/docs | `NEEDS_FIX_BEFORE_RUN` |
| `scripts/audit_model_calibration_temporal.py` | auditoría segmentada/calibración v3.1 | No | No dry-run; reemplaza múltiples diagnostics/docs | `NEEDS_FIX_BEFORE_RUN` |
| `scripts/build_team_model_ratings_v2.py`, `v3.py`, `v31.py` | construyen ratings legacy | No | reemplazan `data/processed/ratings` | `LEGACY_ONLY` |
| `scripts/v4/backtest_served_payload.py` | backtest del contrato P0 servido | No | outputs diagnósticos v4 | `RUN_DRY_ONLY` / conservar P0 |
| `scripts/v4/generate_p0_manifest.py` | hashes/cutoffs de P0 | No | puede escribir manifest actual | `RUN_DRY_ONLY` |
| `scripts/v4/build_p1a_feature_store.py` | data local existente → store P1A versionado | No | Sí; solo `v4_2` | `RUN_NOW` |
| `scripts/v4/train_v4_2_p1a_model.py` | store P1A → ablations/model/report | No | Sí; solo P1A/v4_2 | `RUN_NOW` |
| `scripts/v4/train_p1a_goal_model.py` | store P1A → Poisson entrenado/report | No | Sí; solo P1A/v4_2 | `RUN_NOW` |
| `scripts/v4/build_p1a_segmented_backtest.py` | predictions P1A → segmentos | No | outputs P1A/v4_2 | `RUN_NOW` |
| `scripts/ingest_worldcup_data.py`, `build_processed_tables.py`, `build_canonical_tables.py`, `build_team_features.py`, `build_elo_ratings.py` | pipeline histórico Mundial original | open/local según entrypoint | rutas legacy, sin versionado P1A | `LEGACY_ONLY` |

## C. Fuentes ya conectadas o semi-conectadas

| Fuente | Estado en repo | Requisitos | Utilidad P1/P2 |
|---|---|---|---|
| martj42 international results (GitHub raw) | Conectada y materializada | Internet solo al refrescar; sin secret | Muy alta para resultados/Elo/forma |
| Dato-Futbol FIFA historical (GitHub raw) | Conectada y materializada hasta 2024-09-19 | Internet solo al refrescar | Alta; falta actualización 2025-2026 y rango explícito |
| FIFA ranking official/manual | Semi-conectada; best-effort + CSV manual | sin secret; parser frágil | Alta para snapshot vigente con effective date |
| StatsBomb Open Data | Conectada y cacheada en JSON local | Internet al refrescar; sin secret | Alta pero cobertura parcial; útil match-level sin leakage |
| dcaribou/transfermarkt-datasets | Conectada y cacheada | Internet al refrescar; sin secret | Media; requiere roster/afiliación as-of para training nacional |
| Wikipedia WC2026 open results | Conectada a la ruta live | Internet; sin secret | Alta para resultados live, no para mejorar training histórico |
| API-Football | Cliente y snapshots raw presentes; normalización v4 incompleta | `API_FOOTBALL_KEY`, league/season IDs | Potencialmente alta en P1B; explícitamente fuera de P1A |
| football-data odds | Ingestor existe; output 0 filas | URL/dataset compatible | Alta para benchmark, no disponible hoy |
| ScraperFC | Adapter/manual fallback; disponibilidad depende del paquete/proveedor | paquete y adapter estable; quizá credenciales/cookies del proveedor | Media; incompleto para selecciones |
| Fixtures/lineups/injuries/odds v4 | Schemas scaffold, sin filas | proveedor, IDs estables, timestamps y normalizador | Muy alta para P1B/P1C, inutilizable hoy |

Variables de entorno detectadas para fuentes fuera de P1A: `API_FOOTBALL_KEY`, `API_FOOTBALL_BASE_URL`, `API_FOOTBALL_WORLD_CUP_LEAGUE_ID` y `API_FOOTBALL_WORLD_CUP_SEASON`. Los conectores open-data usados por los artefactos locales no requieren secrets. R2/Supabase/Stripe existen en el producto, pero no aportan features y quedan fuera de este inventario predictivo.

## Recomendación operativa

Ejecutar únicamente los cuatro scripts P1A versionados y checks de disponibilidad sin red. Mantener congelados v4.1/v3.1. Antes de refrescar StatsBomb o Transfermarkt, agregar `--dry-run`, outputs versionados y validación de no-vacío. Antes de usar API-Football, completar la normalización (hoy la ruta v4 puede acabar en schemas vacíos) y diseñar effective/retrieved timestamps.
