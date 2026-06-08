# Datasets principales explicados

Generado: 2026-06-06 15:52:01 UTC

## fact_matches

Representa partidos canonicos del Mundial. Cada fila es un partido con torneo,
fecha, etapa, grupo, equipos, goles, penales, sede y ganador. Filas actuales:
964. Columnas clave: `match_id`, `tournament_id`, `tournament_name`, `match_date`, `stage_name`, `group_name`, `home_team_id`, `home_team_name`, `away_team_id`, `away_team_name`, `home_team_score`, `away_team_score`, `extra_time`, `penalty_shootout`, `home_team_score_penalties`, `away_team_score_penalties`, `result`, `winning_team_id`, `winning_team_name`, `stadium_id`, `... 4 mas`.

Uso: reconstruye resultados historicos, alimenta backtests, genera features por
equipo, sirve al Data Explorer y permite reportes de historial. En backtesting,
el resultado real 1X2 se infiere desde goles home/away. Para ratings historicos
se expande cada partido a dos registros por equipo.

## dim_teams

Representa selecciones canonicas. Filas actuales: 85. Se usa para
joins con partidos, features, perfiles de equipo y normalizacion. Los IDs
historicos no bastan para proveedores externos, por eso el pipeline usa aliases
y claves normalizadas (`team_normalized`, funciones de FIFA y enrichment).

## FIFA/ranking data

Fuente: CSV manual/latest bajo `data/external/fifa`. Filas actuales en latest:
211. Columnas: `fifa_rank`, `fifa_team_name`, `fifa_points`, `fifa_confederation`, `fifa_last_updated`, `fifa_source_url`, `fifa_team_key`. El ranking se transforma con
normalizacion de nombres y min-max de puntos FIFA; si faltan puntos, puede
apoyarse en rank. Entra al modelo como `fifa_current_strength_score`.

Limitacion: es snapshot actual. Es adecuado para forecast WC2026, pero no para
validacion historica libre de leakage si se aplica a torneos pasados.

## Elo y power ratings

`team_elo_ratings.csv` se calcula cronologicamente desde resultados del Mundial:
Elo inicial 1500, K=40, resultado esperado logistico y multiplicador por margen.
`team_internal_ratings.csv` usa features historicas: ataque, defensa,
experiencia, penales, exito de torneo y fortaleza historica.

Diferencias:

- `elo_rating`: rating secuencial historico tipo Elo.
- `power_rating`: score interno de fortaleza historica antes de shrinkage.
- `adjusted_power_rating`: `power_rating` acercado a 50 segun confiabilidad.
- `ranking_score`: score elegible para equipos con suficiente historial.
- `model_score_v2/v3/v31`: scores productivos por version.

## xG StatsBomb

StatsBomb aporta competencias, eventos y lineups cubiertos. En este repo se
usa para Mundiales masculinos cubiertos por el proveedor, no para todos los
anos. Se extraen tiros con `statsbomb_xg`, equipo, jugador, minuto, outcome y
contexto. Luego se agregan:

- `statsbomb_shots_xg.csv`: una fila por tiro.
- `player_xg_features.csv`: una fila jugador/equipo con shots, goals, xG.
- `player_advanced_stats.csv`: eventos avanzados por jugador.
- `team_xg_features.csv`: xG for, xG against, xG diff y score por equipo.

Limitacion: cobertura parcial por ano/equipo; no se rellenan faltantes con datos
inventados.

## player_xg_features

Agrega tiros por jugador y equipo: partidos, tiros, goles, xG total y xG medio
por tiro. Sirve a perfiles de jugadores, Data Explorer y explicabilidad de
cobertura; no reemplaza el rating de seleccion.

## player_advanced_stats

Resume eventos StatsBomb por jugador: eventos, tiros, goles, presiones,
conducciones, dribbles, key passes y asistencias cuando existen en el proveedor.
Uso principal: perfiles, auditoria de cobertura y contexto de scouting.

## official_squads_statsbomb

Contiene jugadores/lineups historicos de partidos StatsBomb. No debe
interpretarse como convocatoria oficial 2026. Sirve para listar cobertura
historica y unir jugador-equipo cuando StatsBomb lo permite.

## player_market_value

Normaliza valores de mercado de jugadores desde Transfermarkt Open Data:
jugador, club/equipo, seleccion, valor EUR, fuente y fecha/snapshot si existe.
Se usa para features agregadas de seleccion.

## team_market_value_features

Agrega valor por seleccion: valor total de plantilla o top 26, valor promedio,
mediana, conteo de jugadores y score 0-100. Limitacion: sensibilidad a
snapshot, cobertura y criterio de top players.

## team_enrichment_features

Archivo canonico de enriquecimiento. Filas actuales: 221.
Combina xG y mercado alineados por nombre normalizado. Cobertura actual: 221 equipos, 43 con xG, 115 con mercado, 41 con ambas senales.
Columnas: `team`, `team_normalized`, `has_xg`, `xg_for_per_match`, `xg_against_per_match`, `xg_diff_per_match`, `shots_for_per_match`, `goals_for_per_match`, `xg_matches`, `has_market_value`, `squad_market_value_eur`, `top26_market_value_eur`, `avg_player_market_value_eur`, `median_player_market_value_eur`, `players_with_market_value`, `xg_source`, `market_source`, `last_updated`, `recent_xg_score`, `market_value_score`, `xg_coverage_score`, `market_value_coverage_score`.

Uso: fuente directa para v3.1, rankings enriquecidos, Match Center, perfiles de
equipo y explainability.

## Diagnosticos

Los diagnosticos bajo `data/processed/diagnostics` documentan backtests,
calibracion, draw audit, cobertura, leakage, segmentacion, plots y decisiones de
pesos/configuracion. No son datos de entrenamiento productivo; son evidencia de
auditoria y validacion.
