# Auditoría profesional del modelo WC2026 — Draft Analytica

**Fecha de corte:** 18 de junio de 2026 (America/Mexico_City)  
**Alcance:** repositorio local `worldcup_analytics_pro`; auditoría de solo lectura.  
**Único archivo creado por esta auditoría:** este reporte. No se modificó código, datos, configuración ni producción.  
**Pruebas ejecutadas:** 64 pruebas focalizadas; 64 pasaron.

## Convenciones

- **EXISTE Y SE USA EN MODELO:** participa numéricamente en una predicción servida.
- **EXISTE PERO NO SE USA:** hay columna/artefacto, pero no llega al modelo indicado.
- **EXISTE SOLO EN UI/TEXTO:** aparece como claim o visualización, no como señal modelada.
- **PARCIAL:** cobertura, granularidad, actualidad o integración incompleta.
- **NO EXISTE:** no se encontró dato o lógica implementada.
- **RIESGO DE LEAKAGE:** existe, pero su uso histórico o temporal no es defendible as-of-date.
- **NO APLICA:** no corresponde al target/capa concreta.

Cuando se usa “modelo principal” se refiere al 1X2 público v4.1. “Motor auxiliar” se refiere al Poisson/rating v3.1. “Sistema servido” incluye postprocesos, overlay live y simulación.

## 1. Executive summary

### Dictamen

Hoy Draft Analytica está en **5/10** para predicción seria de selecciones. No es un prototipo vacío: existe un clasificador 1X2 entrenado, un feature store prepartido, Elo dinámico, forma reciente, split temporal, métricas probabilísticas, calibración por temperatura, seeds y un simulador completo de 48 equipos. Sin embargo, todavía no llega a un estándar fuerte porque el producto final no es un único modelo validado end-to-end: mezcla v4.1, Poisson v3.1, ratings actuales, heurísticas FIFA, simetrización neutral y un overlay live. Las métricas publicadas cubren solo el clasificador base antes de varios de esos postprocesos.

Para llegar a 8/10 necesita, como mínimo: congelar predicciones por `as_of`, eliminar doble conteo live, validar exactamente la ruta servida, unificar 1X2 y scorelines en una metodología coherente, completar y versionar datos prepartido, incorporar xG/plantillas con snapshots históricos, medir por confederación/tier y comparar contra odds.

### Cinco fortalezas reales

1. **Feature engineering core temporalmente correcto en entrenamiento:** Elo prepartido y forma se calculan antes de actualizar con el resultado actual (`build_dynamic_elo_asof.py:76-115`, `build_team_form_asof_features.py:72-107`).
2. **Split temporal explícito:** train `<2010`, validation `2010–2017`, test `>=2018`; no hay split aleatorio (`train_v4_candidate_model.py:126-150`).
3. **Evaluación probabilística útil:** Accuracy, Balanced Accuracy, Log Loss, Brier, RPS, ECE y Draw F1 están materializados.
4. **Transparencia parcial bien resuelta en React:** xG y mercado se describen como contexto, y Poisson como auxiliar (`frontend/react_app/src/app/methodology/page.tsx:44-69`).
5. **Simulador reproducible y estructuralmente completo:** grupos A–L, mejores terceros, ronda de 32, bracket, seed y separación de 90 minutos vs avance en knockout.

### Diez brechas principales

1. La predicción servida añade simetrización neutral y overlay live que no están incluidos en las métricas v4.1.
2. El overlay live cuenta resultados ya incorporados en Elo/forma, creando doble conteo.
3. El `forecast_date` no recorta el historial: `_team_state` siempre usa el último estado disponible.
4. El simulador de torneo es híbrido v4.1 + Poisson v3.1 + heurísticas FIFA; no tiene backtest integral.
5. No hay modelo de goles entrenado ni Dixon–Coles/bivariate Poisson; los lambdas son una fórmula parametrizada manualmente.
6. No existen lineups, lesiones, suspensiones, odds ni fixtures normalizados: los CSV tienen cero filas.
7. xG/shots solo cubren 30/48 selecciones y provienen de cobertura histórica limitada de StatsBomb.
8. No hay plantilla WC2026 confirmada ni profundidad por posición; el “depth index” es solo cobertura de valores/26.
9. No hay benchmark real contra mercado ni performance v4.1 por confederación, tier o tipo de partido.
10. Frontend React, Streamlit, README y documentos antiguos describen modelos/defaults distintos.

### Riesgos más graves

1. **Crítico:** simulaciones “desde el inicio” pueden usar resultados WC2026 ya jugados mediante Elo/forma y overlay, y luego vuelven a simular esos partidos.
2. **Alto:** backtests v3/v3.1 usan ratings FIFA/xG/mercado actuales sobre partidos históricos; no prueban capacidad ex ante.
3. **Alto:** métricas del clasificador no representan la predicción final servida tras postprocesos.
4. **Alto:** no existe un cutoff único entre resultados live, feature store y ratings; hoy hay 19 resultados live pero solo 17 integrados al v4/rating calibrado.
5. **Alto:** claims de “modelo integral v4.1” para torneo ocultan una composición de varios motores y heurísticas.

## 2. Qué modelo existe hoy

### Flujo real

```mermaid
flowchart LR
    A["/predict/match"] --> B["v4.1 weighted softmax: 1X2"]
    A --> C["Poisson v3.1: lambdas y scorelines"]
    B --> D["Payload combinado"]
    C --> D
    E["/simulate/world-cup-2026/official"] --> F["Cache Poisson v3.1"]
    F --> G["Calibración heurística FIFA-strict"]
    G --> H["Reponderación de buckets 1X2 con v4.1"]
    H --> I["Monte Carlo de torneo y prior de knockout"]
```

### Inventario de modelos y capas predictivas

| Nombre real | Archivo principal | Qué predice | Features/señales reales | Datos consumidos | Outputs | Exposición |
|---|---|---|---|---|---|---|
| `v4_1_weighted_softmax_elo_form` / `WeightedSoftmaxEloFormModel` | `scripts/v4/train_v4_1_weighted_model.py`; serving en `backend/services/v4_prediction_service.py` | 1X2 | 9 features: Elo diff, puntos forma 10, DG forma 10, Elo medio de rivales, descanso, neutral, friendly, qualifier, major tournament | `match_feature_store_asof.csv`; en serving reconstruye desde `international_matches_clean.csv` y `team_dynamic_elo_asof.csv` | P(home/draw/away), clase, confianza, features y explicación | Default de `POST /predict/match`; React Match Center; torneo React solicita esta versión |
| `v4_trained_softmax_elo_form` / `SoftmaxEloFormModel` | `scripts/v4/train_v4_candidate_model.py`; mismo serving | 1X2 legacy | Las mismas 9 features, cross-entropy no ponderada | Mismos artefactos | P(1X2) | API soportada, no default React |
| `v4_dynamic_elo_form_logistic` | `scripts/v4/build_v4_feature_store.py` | 1X2 diagnóstico | Fórmula logística de Elo/forma | Feature store | Métricas comparativas | Solo CSV diagnóstico |
| `v4_poisson_dynamic_lambdas` | `scripts/v4/build_v4_feature_store.py` | 1X2 diagnóstico desde lambdas | Elo/forma convertidos heurísticamente a goles | Feature store | Métricas comparativas | Solo CSV diagnóstico |
| `v4_ensemble_research` | `scripts/v4/build_v4_feature_store.py` | 1X2 diagnóstico | Ensemble de candidatos de investigación | Feature store | Métricas comparativas | Solo CSV diagnóstico |
| `model_score_v3` / `ensemble_v3` | `src/model_ratings_v3.py` | Ranking/fuerza 0–100; luego alimenta Poisson | 95% componente FIFA + 5% soporte; soporte mezcla Elo, histórico, calidad y pequeñas señales xG/mercado | ratings v2, FIFA actual, Elo histórico del Mundial, enriquecimientos | Score/rank por selección | Rankings, Poisson v3 y simuladores legacy |
| `model_score_v31` / `ensemble_v3_1` | `src/model_ratings_v31.py` | Ranking/fuerza 0–100; luego alimenta Poisson | Config actual 0.78 v3 + 0.14 `recent_xg_score` + 0.08 `market_value_score`, con imputación por señal disponible | `team_model_ratings_v3.csv`, `team_enrichment_features.csv` | Score/rank y status de cobertura | Motor auxiliar de scorelines, Match Center y torneo híbrido |
| `PoissonGoalModel` (`baseline_v1`, `fifa_weighted_v2`, `ensemble_v3`, `ensemble_v3_1`) | `src/models/poisson.py`; parámetros en `backend/services/model_service.py` | Goles esperados, score matrix y 1X2 | `avg_goals_for`, `avg_goals_against`, rating seleccionado; parámetros/clips manuales | Tabla de ratings preferida, hoy v3.1 | Lambdas, scorelines, 1X2, warnings | Match simulation; fallback del predictor; torneo |
| Overlay live WC2026 | `backend/services/v4_prediction_service.py:353-407` | Ajuste ad hoc de logits 1X2 | rating v3.1 live, puntos y DG WC2026 | `team_model_ratings_v31.csv` | P(1X2) ajustada | Se aplica automáticamente al predictor v4 |
| `fifa_strict` / `favorite_path` | `src/simulation/fifa_dominance_calibration.py` | Repondera lambdas/scorelines | model_score, FIFA rank/points, Elo | ratings v3.1 actuales | Distribución de scorelines calibrada heurísticamente | Simulador fast |
| Prior de avance knockout | `src/simulation/knockout_probabilities.py` | P(avanzar tras empate en 90') | rating gap y etiqueta de dominancia | paquete del partido | P(avanzar), split prórroga/penales | Simulador fast |

No se encontró XGBoost, LightGBM, CatBoost, red neuronal, modelo player-level, Dixon–Coles ni bivariate Poisson. El nombre “ensemble” corresponde principalmente a una combinación manual de scores, no a un ensemble entrenado de modelos base.

### Artefactos y versionado

- El softmax se guarda como **CSV de pesos** y metadata JSON, no como objeto serializado ni registro formal de modelos.
- La metadata v4.1 registra generación `2026-06-17T00:29:29Z`, hiperparámetros y temperatura 0.8.
- No hay hash de dataset, commit SHA, manifest de fuentes, firma del modelo ni comparación automatizada entre código de training y serving.
- La inicialización en cero hace el entrenamiento determinista sin seed. Monte Carlo sí usa `numpy.default_rng(seed)`.
- Las dependencias principales están fijadas en `requirements.txt`; `boto3` es una excepción con rango.

## 3. Qué datos existen hoy

| Dataset | Filas / rango | Qué contiene | Procesamiento | Uso real |
|---|---:|---|---|---|
| `data/processed/v4/international_matches_clean.csv` | 49,421; 1872-11-30 a 2026-06-16 | resultados internacionales, torneo, neutral, país, ciudad, importancia | limpio y normalizado | Base de Elo, forma, target y serving v4 |
| `team_dynamic_elo_asof.csv` | 49,421 | Elo pre/post, home advantage, K por competición | as-of por partido | `elo_diff` v4; latest Elo en serving |
| `team_form_asof_features.csv` | 98,842 | ventanas 5/10/20, GF/GA, rival, descanso, friendly/competitive | as-of por equipo-partido | v4 usa solo puntos10, DG10, Elo rival medio y descanso |
| `match_feature_store_asof.csv` | 49,421 × 41 | core temporal + FIFA as-of + mercado snapshot + flags | feature store | training v4 usa solo 9 columnas; FIFA/mercado no entran |
| `fifa_rankings_asof.csv` | 67,894; 1992-12-31 a 2024-09-19 | ranking y puntos históricos | as-of disponible | no usado por v4; presente en feature store |
| `fifa_mens_ranking_latest.csv` | 211 | ranking/puntos actuales | snapshot sin fecha verificable en `fifa_last_updated` | domina v3/v3.1 y heurística FIFA-strict |
| `team_squad_market_asof_features.csv` | 221 | total, top26, mediana, top5 share y “depth” | snapshot 2026-06-04, marcado forecast-only | no v4; mercado resumido entra v3.1 |
| `player_market_value.csv` | 27,987 | jugador, club, selección, valor y fecha | normalizado | agrega market score; no es convocatoria WC2026 |
| `statsbomb_shots_xg.csv` | 3,904 shots | shot xG de cobertura World Cup Open Data | agregado a team/player | contexto; `recent_xg_score` entra v3.1 |
| `team_xg_features.csv` | 44 equipos | xG/xGA/xG diff medio | agregado, no as-of histórico | 30/48 equipos WC2026; entra indirectamente a v3.1 |
| `official_squads_statsbomb.csv` | 6,966 | alineaciones/squads históricos 1958–2022 | normalizado | UI/contexto; no plantilla WC2026 |
| `squads.csv` | 13,843 | plantillas históricas de Mundiales | processed | UI/histórico; no modelo v4 |
| `wc2026_context_features.csv` | 72 | schema de fixtures/contexto | scaffold | todas las columnas de fecha, venue, clima, travel y rest están vacías |
| `wc2026_venue_context.csv` | 16 | ciudades y estadios host | scaffold | lat/lon, altitud, zona horaria y clima vacíos |
| `fixtures_latest.csv` | 0 | schema de fixtures | no normalizado | ninguno |
| `lineups_latest.csv` | 0 | schema de lineups | no normalizado | ninguno |
| `injuries_suspensions_latest.csv` | 0 | schema de bajas | no normalizado | ninguno |
| `odds_latest.csv` | 0 | schema de odds | no normalizado | ninguno |
| `football_data_odds_benchmark.csv` | 0 | schema benchmark | no ingerido | ninguno |
| `live_worldcup_open_results.csv` | 19; hasta 2026-06-16 | resultados WC2026 | live processed | ratings/feature store solo habían incorporado 17 al corte de sus artefactos |

La ingesta API-Football es un scaffold: incluso después de intentar requests, el script llama `write_empty_outputs()` y declara que la normalización queda pendiente (`ingest_api_football_pre_match.py:106-117`).

## 4. Qué features usa realmente

### Modelo principal v4.1

El vector real tiene exactamente nueve features (`v4_prediction_service.py:30-40`; `train_v4_candidate_model.py:105-121`):

| Feature de training/serving | Construcción | Observación |
|---|---|---|
| `elo_diff` | `(Elo A + 50 si no neutral − Elo B)/400` | Core más fuerte; K varía por importancia |
| `form_points_diff` | `(puntos últimos 10 A − B)/30` | No pondera recencia dentro de la ventana |
| `form_goal_diff` | `(DG últimos 10 A − B)/30` | Usa goles reales, no xG |
| `opponent_elo_diff` | diferencia del Elo medio de rivales en últimos 10 | Ajuste de calendario simple |
| `rest_diff` | diferencia de `log1p(days_since_last_match)/4` | En API no se pasa fixture date; usa fecha actual/máxima |
| `is_neutral` | binaria | React/API de predictor la fija en `True` |
| `is_friendly` | binaria | Predictor público la fija en 0 |
| `is_qualifier` | binaria | Predictor público la fija en 0 |
| `is_major_tournament` | binaria | Predictor público la fija en 1 |

No usa FIFA rank, FIFA points, xG, market value, squads, players, injuries, lineups, travel, climate ni odds.

### Motor Poisson/v3.1

Los lambdas se calculan con media histórica de GF/GA y un ajuste por `model_score_v31`; no se ajustan por máxima verosimilitud sobre goles. `model_score_v31` sí incorpora xG/mercado cuando existen, pero es un snapshot actual y su backtest histórico tiene leakage.

### UI/contexto

La API adjunta xG y mercado como `team_*_enrichment` y los muestra en explicaciones. Eso no convierte esas columnas en features del softmax. El campo `estimated_xg_team_*` es el lambda del Poisson, no el xG observado de StatsBomb.

## 5. Gap contra un modelo profesional

El core actual es comparable a un baseline Elo+forma calibrado, no a una plataforma completa de forecasting de selecciones. Un sistema fuerte debería tener:

- feature store point-in-time con cutoff reproducible para **todas** las señales;
- snapshots históricos de rankings, xG, plantillas y disponibilidad;
- modelo de goles entrenado y validado, o un modelo tabular 1X2 con scoreline coherente;
- calibración del payload final, no solo de un componente previo;
- benchmarks contra Elo simple y mercado en el mismo holdout;
- evaluación por era, confederación, calidad de dato, neutralidad, competición y fuerza;
- monitoreo live con predicciones congeladas antes del kickoff;
- separación explícita entre pre-tournament, pre-match y live-update.

## 6. Matriz feature actual vs deseada

| Categoría | Feature/grupo | Estado | Archivos / evidencia | Impacto | Prioridad | Recomendación |
|---|---|---|---|---|---|---|
| A Históricos | `match_id` | PARCIAL | `fact_matches.csv` tiene ID; v4 genera entero secuencial en feature store | Bajo | P2 | ID estable por fuente + hash de deduplicación |
| A Históricos | date, home/away, goals | EXISTE Y SE USA EN MODELO | `international_matches_clean.csv`; target y rolling features | Alto | P0 | Mantener tests point-in-time y dedupe |
| A Históricos | competition | EXISTE Y SE USA EN MODELO | `tournament` se reduce a cinco clases de importancia | Medio | P1 | Taxonomía versionada de competición |
| A Históricos | stage | EXISTE PERO NO SE USA | `fact_matches.csv.stage_name`; no está en v4 internacional | Medio | P1 | Integrarla con semántica consistente |
| A Históricos | neutral_site | EXISTE Y SE USA EN MODELO | `neutral`; feature binaria | Alto | P0 | Verificar calidad y host real |
| A Históricos | country_host, city | EXISTE PERO NO SE USA | `country`, `city` en clean; scaffolds WC2026 | Medio | P1 | Transformar a host/region/travel |
| A Históricos | stadium | PARCIAL | histórico en `matches.csv`; WC2026 solo nombres de venue | Bajo | P2 | Unir schedule oficial y geocoding |
| A Históricos | friendly/qualifier/major | EXISTE Y SE USA EN MODELO | clasificación por texto; tres binarias | Alto | P1 | Validar mapeo y añadir “competitive other” |
| A Históricos | confederation home/away | PARCIAL | FIFA actual/official groups; no por partido en v4 | Medio | P2 | Tabla temporal de membresía/confederación |
| B Ratings | Elo pre home/away/diff | EXISTE Y SE USA EN MODELO | `team_dynamic_elo_asof.csv`; v4 | Alto | P0 | Mantener; validar K y home advantage |
| B Ratings | FIFA rank pre/diff | EXISTE PERO NO SE USA | histórico as-of hasta 2024; no está en vector v4 | Alto | P1 | Extender snapshots y probar lift temporal |
| B Ratings | confederation strength | NO EXISTE | solo confederación nominal; no rating as-of | Medio | P2 | Derivar rating jerárquico sin doble contar Elo |
| C Forma | points last 5 | EXISTE PERO NO SE USA | `team_form_asof_features.csv` | Medio | P2 | Comparar ventanas/decay |
| C Forma | points last 10 | EXISTE Y SE USA EN MODELO | v4 | Alto | P0 | Mantener con decay y shrinkage |
| C Forma | GF/GA/GD last 5 | NO EXISTE | hay GF/GA/GD last 10 | Medio | P2 | Añadir si CV temporal lo justifica |
| C Forma | GF/GA/GD last 10 | PARCIAL | existen; v4 usa solo DG10 | Alto | P1 | Probar ataque/defensa separados |
| C Forma | weighted form last 10 | NO EXISTE | suma uniforme | Alto | P1 | Decay por días y competición |
| C Forma | opponent-adjusted form | PARCIAL | adjusted points/GD existen; v4 usa solo Elo medio rival | Alto | P1 | Usar residual vs expectativa Elo |
| C Forma | competitive/friendly form | EXISTE PERO NO SE USA | columnas calculadas as-of | Medio | P1 | Separar con mínimo de muestra |
| D xG | xG for/against/diff | RIESGO DE LEAKAGE | agregado StatsBomb; entra a v3.1 snapshot, no v4 | Alto | P1 | Snapshots match-level as-of y cobertura reciente |
| D xG | non-penalty xG | NO EXISTE | `shot_type` existe raw, no feature npxG | Alto | P2 | Derivarlo por partido/equipo |
| D xG | xG per shot | PARCIAL | solo player `avg_xg_per_shot`; no team defense | Medio | P2 | Agregar team for/against as-of |
| D xG | big chances for/against | NO EXISTE | sin definición/columna | Medio | P3 | Solo con proveedor consistente |
| D xG | xG last 5 | NO EXISTE | agregado de cobertura, no rolling | Alto | P1 | Feature store point-in-time |
| D xG | opponent-adjusted xG | NO EXISTE | — | Alto | P2 | Residualizar por fuerza rival |
| E Ataque | shots for | PARCIAL | `shots_for_per_match` para 30/48; no v4 | Medio | P2 | Match-level rolling y coverage flag |
| E Ataque | shots against / SOT for/against | NO EXISTE | — | Alto | P2 | Comprar/ingerir proveedor completo |
| E Ataque | inside/outside box | PARCIAL | eventos raw podrían derivarlo, no feature | Bajo | P3 | Derivar solo si cobertura uniforme |
| E Ataque | conversion rates | NO EXISTE | goals/shots disponibles parcialmente | Medio | P2 | Rolling con shrinkage |
| E Ataque | corners, possession | NO EXISTE | — | Medio | P2 | Proveedor event/fixture internacional |
| F Defensa | goals against | EXISTE Y SE USA EN MODELO | DG10 v4; `avg_goals_against` Poisson | Alto | P0 | Separar corto/largo plazo |
| F Defensa | xGA/shots against/SOT against | PARCIAL | xGA 30/48; resto no | Alto | P1 | Cobertura completa y as-of |
| F Defensa | clean-sheet rate | EXISTE PERO NO SE USA | rolling last10 | Medio | P2 | Probar con regularización |
| F Defensa | corners/fouls/cards | NO EXISTE | bookings históricos no equivalen a rolling internacional actual | Bajo | P3 | No priorizar antes de xGA/SOT |
| F Defensa | keeper save rate | NO EXISTE | — | Alto | P2 | Requiere player/minutes/keeper data |
| F Defensa | defensive errors | NO EXISTE | — | Medio | P3 | Requiere proveedor event-level fiable |
| F Defensa | opponent-adjusted defense | NO EXISTE | solo Elo medio rival global | Alto | P2 | Modelo jerárquico ataque/defensa |
| G Disponibilidad | squad list WC2026 | NO EXISTE | solo squads históricas y player market pool | Alto | P0 | Ingerir convocatoria oficial versionada |
| G Disponibilidad | probable/confirmed XI | NO EXISTE | `lineups_latest.csv` 0 filas | Alto | P1 | Normalizar API y timestamps pre-kickoff |
| G Disponibilidad | injuries/suspensions | NO EXISTE | CSV 0 filas | Alto | P0 | Proveedor + reglas de fiabilidad |
| G Jugadores | position, club | PARCIAL | posición histórica/StatsBomb; club en market pool | Alto | P1 | Roster actual con IDs canónicos |
| G Jugadores | age, caps, goals | PARCIAL | edad histórica en `players`; no caps actuales robustos | Medio | P2 | Snapshot por convocatoria |
| G Jugadores | minutes last/current season | NO EXISTE | — | Alto | P1 | Comprar proveedor de club minutes |
| G Jugadores | market value | RIESGO DE LEAKAGE | 42/48, fechas heterogéneas; entra v3.1 | Medio | P1 | Snapshot por fecha y recency weighting |
| G Jugadores | league/club strength | NO EXISTE | `club_strength_proxy` vacío | Alto | P2 | Rating de ligas/clubes temporal |
| G Jugadores | international experience | PARCIAL | histórico de apariciones, no roster actual | Medio | P2 | Agregar caps/minutos de selección |
| H Plantilla | total/top26/median value | EXISTE PERO NO SE USA EN V4 | entra resumido como market score en v3.1 | Medio | P1 | Construir top11/top15/top23 por convocatoria |
| H Plantilla | top11/top15/top23 | NO EXISTE | solo top26 | Alto | P1 | Depende de roster y XI probable |
| H Plantilla | GK/DEF/MID/ATT strength | NO EXISTE | — | Alto | P1 | Modelo por posición y minutos |
| H Plantilla | bench strength | NO EXISTE | — | Alto | P2 | Definir tras top XI |
| H Plantilla | squad depth index | EXISTE SOLO EN UI/TEXTO | índice = `min(players_with_value/26,1)*100`; no calidad | Medio | P1 | Renombrar “coverage” o rediseñar |
| H Plantilla | average age/experience | PARCIAL | `age_profile` está vacío; histórico no actual | Medio | P2 | Roster snapshot |
| H Plantilla | top league/UCL/Big5 minutes | NO EXISTE | — | Alto | P2 | Proveedor de club minutes |
| I Contexto | rest days | EXISTE Y SE USA EN MODELO | días desde último partido; no schedule WC2026 | Medio | P1 | Calcular al kickoff real |
| I Contexto | travel distances | NO EXISTE | columnas scaffold 0/72 | Medio | P2 | Team base + venue geocoded |
| I Contexto | host/continent advantage | PARCIAL | +50 Elo si no neutral; predictor fija neutral | Alto | P0 | Host flag real y evaluación separada |
| I Contexto | altitude/temp/humidity | NO EXISTE | columnas vacías | Bajo/medio | P3 | Datos meteorológicos as-of forecast |
| I Contexto | stadium | PARCIAL | 16 venues nominales; no fixture join | Bajo | P2 | Schedule oficial |
| I Contexto | time-zone difference | NO EXISTE | scaffold vacío | Medio | P2 | Team base + timezone |
| I Contexto | stage importance | PARCIAL | major tournament; no fase | Medio | P1 | Group/knockout/match number |
| I Contexto | knockout flag | EXISTE PERO NO SE USA EN MODELO | simulador cambia resolución, no probabilidades 90' | Medio | P2 | Modelo de 90' separado de advance |
| I Contexto | group match number / must-win | NO EXISTE | — | Alto live | P2 | Estado de grupo prepartido, sin usar futuro |
| J Mercado | opening/closing odds | NO EXISTE | ambos CSV de odds 0 filas | Alto | P1 | Comprar fuente con timestamps |
| J Mercado | implied probs/overround | NO EXISTE | — | Alto | P1 | Pipeline reproducible de benchmark |
| J Mercado | odds movement/confidence | NO EXISTE | — | Medio | P2 | Solo después de opening/closing fiables |

## 7. Cobertura por selección

### Criterio

- **Fuerte:** core completo + FIFA + Elo v3 + market + xG/shots + player market.
- **Media:** core completo y market/player, sin xG.
- **Débil:** core completo, pero falta market/player o Elo además de xG.
- **Casi fallback auxiliar:** core v4 sí existe, pero Poisson/v3.1 depende principalmente de FIFA/histórico por falta de Elo v3 y enriquecimientos.

La clasificación es de **cobertura**, no de calidad futbolística ni accuracy demostrada.

### Resumen 48 selecciones

| Tier | Selecciones |
|---|---|
| Fuerte (30) | Mexico, Korea Republic, Canada, Qatar, Switzerland, Brazil, Morocco, United States, Australia, Germany, Ecuador, Netherlands, Japan, Sweden, Tunisia, Belgium, Egypt, Iran, Spain, Saudi Arabia, Uruguay, France, Senegal, Argentina, Portugal, Colombia, England, Croatia, Ghana, Panama |
| Media (10) | South Africa, Czechia, Scotland, Paraguay, Türkiye, New Zealand, Iraq, Norway, Algeria, Austria |
| Débil (5) | Bosnia and Herzegovina, Haiti, Côte d'Ivoire, Jordan, Uzbekistan |
| Casi fallback auxiliar (3) | Curaçao, Cape Verde, DR Congo |

### Matriz compacta

`✓` disponible; `—` no disponible. “Squad” significa convocatoria WC2026 actual, no plantillas históricas.

| Grupo | Selección | Elo v3 | FIFA | Hist./forma | Market | Squad | xG/xGA | Shots | Prof. pos. | Players | Tier |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| A | Mexico | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| A | South Africa | ✓ | ✓ | ✓ | ✓ | — | — | — | — | ✓ | Media |
| A | Korea Republic | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| A | Czechia | ✓ | ✓ | ✓ | ✓ | — | — | — | — | ✓ | Media |
| B | Canada | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| B | Bosnia and Herzegovina | ✓ | ✓ | ✓ | — | — | — | — | — | — | Débil |
| B | Qatar | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| B | Switzerland | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| C | Brazil | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| C | Morocco | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| C | Haiti | ✓ | ✓ | ✓ | — | — | — | — | — | — | Débil |
| C | Scotland | ✓ | ✓ | ✓ | ✓ | — | — | — | — | ✓ | Media |
| D | United States | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| D | Paraguay | ✓ | ✓ | ✓ | ✓ | — | — | — | — | ✓ | Media |
| D | Australia | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| D | Türkiye | ✓ | ✓ | ✓ | ✓ | — | — | — | — | ✓ | Media |
| E | Germany | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| E | Curaçao | — | ✓ | ✓ | — | — | — | — | — | — | Casi fallback |
| E | Côte d'Ivoire | ✓ | ✓ | ✓ | — | — | — | — | — | — | Débil |
| E | Ecuador | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| F | Netherlands | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| F | Japan | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| F | Sweden | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| F | Tunisia | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| G | Belgium | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| G | Egypt | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| G | Iran | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| G | New Zealand | ✓ | ✓ | ✓ | ✓ | — | — | — | — | ✓ | Media |
| H | Spain | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| H | Cape Verde | — | ✓ | ✓ | — | — | — | — | — | — | Casi fallback |
| H | Saudi Arabia | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| H | Uruguay | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| I | France | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| I | Senegal | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| I | Iraq | ✓ | ✓ | ✓ | ✓ | — | — | — | — | ✓ | Media |
| I | Norway | ✓ | ✓ | ✓ | ✓ | — | — | — | — | ✓ | Media |
| J | Argentina | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| J | Algeria | ✓ | ✓ | ✓ | ✓ | — | — | — | — | ✓ | Media |
| J | Austria | ✓ | ✓ | ✓ | ✓ | — | — | — | — | ✓ | Media |
| J | Jordan | — | ✓ | ✓ | ✓ | — | — | — | — | ✓ | Débil |
| K | Portugal | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| K | DR Congo | — | ✓ | ✓ | — | — | — | — | — | — | Casi fallback |
| K | Uzbekistan | — | ✓ | ✓ | ✓ | — | — | — | — | ✓ | Débil |
| K | Colombia | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| L | England | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| L | Croatia | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| L | Ghana | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |
| L | Panama | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | — | ✓ | Fuerte |

Totales: Elo v3 43/48; FIFA 48/48; resultados y forma10 48/48; market y player-market 42/48; xG/xGA y shots-for 30/48; squad WC2026 0/48; posesión/corners 0/48; profundidad por posición 0/48.

### Huecos por confederación

| Confederación | Equipos | xG | Market | Lectura de sesgo |
|---|---:|---:|---:|---|
| UEFA | 16 | 10 | 15 | market fuerte; xG desigual |
| CAF | 10 | 5 | 7 | mayor riesgo de infravalorar equipos sin enriquecimiento |
| AFC | 9 | 6 | 9 | market amplio, xG parcial |
| CONMEBOL | 6 | 5 | 6 | cobertura más homogénea |
| CONCACAF | 6 | 4 | 4 | dos equipos sin market/xG |
| OFC | 1 | 0 | 1 | no permite inferencias de segmento |

El sesgo probable es doble: StatsBomb favorece selecciones presentes en competiciones abiertas cubiertas; mercado favorece jugadores/ligas con buena observabilidad. Como v3.1 imputa señales faltantes, “no tener dato” no siempre produce un vacío visible, pero sí cambia la semántica del score entre equipos.

## 8. Riesgos de leakage y consistencia temporal

| Riesgo | Evidencia | Gravedad | Corrección | Test preventivo |
|---|---|---|---|---|
| Doble conteo de resultados WC2026 | Los resultados live entran a `international_matches_clean`/Elo/forma y además `_apply_wc2026_live_overlay` vuelve a usar rating/puntos/DG (`v4_prediction_service.py:106-116,353-407`) | Crítica | Elegir una sola actualización; preferible rebuild as-of y eliminar overlay o entrenarlo/validarlo como capa separada | Predicción antes/después de un resultado: atribución de delta por una sola ruta |
| Simular desde inicio con información posterior | El simulador React re-simula todos los grupos con v4.1 actual; v4 contiene partidos ya jugados y overlay live | Crítica | Modos separados: `pre_tournament_frozen`, `remaining_tournament_conditional`, `historical_replay_asof` | Snapshot pre-11-jun y assert de que fixtures ya jugados no se re-simulan en modo conditional |
| `forecast_date` no recorta historial | `_team_state` usa `history[-10:]`, `latest_elo` y `latest_date` sin filtrar por `forecast_ts` (`v4_prediction_service.py:320-340`) | Alta | Resolver team state con binary search `date < forecast_ts` | Forecast 2018 idéntico antes/después de añadir partidos 2022 |
| Backtest v3/v3.1 con snapshot actual | `backtest_model_v31.py:27-40` carga ratings actuales y evalúa todos los Mundiales | Alta | Reconstruir rating/xG/market por fecha de cada fold | Falla si cualquier feature timestamp `>= kickoff` |
| Deployed transform no validado | Métricas usan `predict_proba` directo; serving añade neutral symmetrization y live overlay | Alta | Generar backtest llamando al mismo pipeline puro y parametrizable que producción | Paridad training-serving y métricas post-transform |
| Cutoffs inconsistentes | Live CSV tiene 19 resultados; feature store/rating state registra 17 | Alta | Manifest de run con `as_of`, row counts y atomic publish de todos los artefactos | Gate de publicación: conteos/cutoff coherentes entre capas |
| Market snapshot en histórico | 48,156/49,421 filas del feature store están marcadas `current_snapshot_feature=True`; no entra v4, pero sí v3.1 | Alta | Excluir de cualquier histórico o adquirir snapshots | Test de columnas permitidas por modo de evaluación |
| FIFA actual sin fecha verificable | `fifa_mens_ranking_latest.csv.fifa_last_updated` está vacío | Media | Fecha de publicación efectiva obligatoria | Rechazar snapshot sin `effective_from` y `retrieved_at` |
| Mismo día procesado secuencialmente | Elo/forma ordenan por fecha y nombres; hay 140 grupos team-date duplicados | Media | Actualizar ratings por batch de timestamp o incluir hora/orden real | Dos partidos mismo día deben ver el mismo estado pre-batch |
| Misma masa 1X2, scorelines de otro modelo | Reponderación v4 conserva distribución condicional Poisson dentro de win/draw/loss (`poisson_probability_cache.py:255-300`) | Media | Modelo de goles coherente o calibración conjunta | Backtest de scoreline/total goals del híbrido final |

Los builders core son correctos en el orden normal: registran Elo/forma antes de añadir el partido actual. El problema principal no está ahí, sino en serving, snapshots actuales y composición live.

## 9. Evaluación de métricas y calibración

### Resultado v4.1 materializado

| Split | N | Accuracy | Balanced acc. | Log Loss | Brier | RPS | ECE | Draw F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Train | 33,588 | 0.5507 | 0.4923 | 0.9462 | 0.5601 | 0.5393 | 0.0709 | 0.2673 |
| Validation | 7,709 | 0.5671 | 0.5073 | 0.9183 | 0.5395 | 0.5019 | 0.0283 | 0.2621 |
| Test | 8,124 | 0.5905 | 0.5202 | 0.8806 | 0.5169 | 0.4845 | 0.0196 | 0.2271 |

### Lectura

- El test temporal es una fortaleza real y Log Loss/Brier son apropiados.
- El modelo legacy tiene mejores métricas globales en su artefacto test, pero Draw F1 0; v4.1 sacrifica algo de Accuracy/Log Loss para recuperar empates. Los N no son idénticos, por lo que no es una comparación estrictamente común.
- La aceptación v4.1 se basa en tres gates de validation: home-win argmax no neutral, Draw F1 y ECE. Pasó los tres.
- La temperatura 0.8 se selecciona en validation; el test no participa explícitamente en `select_acceptance_temperature`.
- No hay intervalo de confianza ni bootstrap; con deriva por eras, los promedios globales pueden ocultar inestabilidad.
- La calibración reportada no incluye simetrización neutral, overlay live, FIFA-strict, prior knockout ni el scoreline híbrido.

### Checklist estadístico

| Elemento | Estado |
|---|---|
| Baseline Elo | Sí; dinámico v4 y diagnósticos |
| Modelo 1X2 tabular | Sí; regresión logística multinomial regularizada |
| Modelo de goles entrenado | No; fórmula Poisson manual |
| Poisson | Sí; independiente |
| Dixon–Coles / bivariate Poisson | No |
| Ensemble | Parcial; combinación manual/híbrida, no stacking entrenado end-to-end |
| Calibrador | Sí para softmax base: temperature scaling discreto |
| Benchmark odds | No; archivo 0 filas |
| Log Loss / Brier / Accuracy | Sí |
| Calibration curve / ECE | Buckets/ECE sí; no curva del payload final |
| Confusion matrix | Existe para diagnósticos v3; v4.1 tiene métricas por clase, no matriz completa |
| Por tipo de partido | Venue audit sí; segmentación completa por competition/stage no |
| Por confederación | No verificado/no encontrado para v4.1 |
| Por strength/data tier | Diagnósticos v3.x existen pero son leakage-prone; no v4.1 final |
| Reproducibilidad | Parcial: código/datos/pesos presentes, sin hash/registry/manifest completo |

### Qué está bien diseñado

- Target 1X2 claro y tratamiento explícito del empate.
- Regularización L2 y class weighting visibles.
- Standardization aprendida sobre train.
- Split cronológico y calibración solo con validation.
- Artefactos de pesos legibles y tests unitarios.

### Qué es frágil

- La desviación training-serving.
- Weights CSV + metadata sin contrato/hash.
- `standardization_stats` usa desviación NumPy (ddof=0) mientras training usa pandas (ddof=1); diferencia pequeña pero rompe paridad exacta.
- No hay tuneo temporal anidado ni incertidumbre estadística.
- Las features son simples y no modelan interacción equipo–contexto de manera rica.
- Los resultados live se usan en fórmulas no calibradas.

## 10. Simulador de torneo vs simulador de partido

### Match predictor (`/predict/match`)

- 1X2: v4.1.
- Scorelines/lambdas/heatmap: Poisson v3.1.
- Payload: sobrescribe el 1X2 Poisson con v4.1 y conserva scorelines Poisson (`simulation_service.py:38-99`).
- Contexto: siempre neutral + major tournament.

### Match simulator (`/simulate/match`)

- Default del schema: `ensemble_v3`, no v4.1.
- Muestrea N goles desde Poisson independiente.
- `performance_backend` se reporta, pero esta ruta usa NumPy CPU; el valor es más informativo que operativo.

### Tournament simulator React

- React fija `v4_1_weighted_softmax_elo_form` (`simulator/page.tsx:64-78,642-654`).
- El cache crea Poisson v3.1, aplica `fifa_strict`, después reescala cada bucket win/draw/loss a las probabilidades v4.1.
- Los scorelines dentro de cada bucket siguen siendo Poisson/v3.1.
- En knockout, el draw de 90 minutos se reparte con un prior Elo acotado 45–55%, con bonus hasta 58%; no simula explícitamente prórroga ni tanda.
- El bracket local es una aproximación; el propio código lo declara.
- El motor fast ignora `n_match_simulations`; una corrida de torneo muestrea un scoreline por partido desde un cache analítico. Solo `n_tournaments` controla el Monte Carlo real (`world_cup_2026_fast.py:150-170`).
- Seeds: reproducibles si se conserva el seed. La UI genera un seed aleatorio por ejecución y lo muestra.

### Inconsistencias

1. El endpoint oficial tiene default `ensemble_v3`, mientras React pide v4.1.
2. La corrida única puede devolver `model_version=ensemble_v3_1` desde el cache aunque los paquetes hayan sido reponderados con v4.1.
3. React muestra “Modelo predictivo integral v4.1”, pero el resultado es híbrido.
4. La metodología React dice que el torneo conserva Poisson/v3.1; el código actual sí usa Poisson para scorelines, pero también v4.1 para 1X2.
5. El fallback de React a `/sample` pasa v4.1 a una ruta cuyo `get_poisson_model` no soporta v4.1; el fallback puede volver a fallar.

### Recomendación de unificación

Definir un `MatchDistribution` único y versionado con: `P(1X2)`, matriz de scoreline, lambdas, cutoff, features, calibrador y source model. O bien entrenar un modelo de goles y derivar 1X2, o entrenar 1X2 + modelo condicional de scoreline y calibrarlos conjuntamente. El torneo debe consumir exactamente ese contrato; no volver a aplicar heurísticas invisibles.

## 11. Claims metodológicos correctos e incorrectos

### Correctos

- “v4.1 usa Elo dinámico, forma, fuerza de rivales, descanso y tipo de partido.”
- “xG y market value se muestran como contexto y no como señales centrales de v4.”
- “Poisson v3.1 genera scorelines/lambdas auxiliares.”
- “No garantiza resultados ni es consejo de apuestas.”
- “El bracket usa una aproximación documentada.”

### Deben corregirse

| Claim | Ubicación | Problema | Redacción recomendada |
|---|---|---|---|
| “Modelo de torneo: Draft Analytica v4.1 — Modelo predictivo integral” | `simulator/page.tsx:279-283` | Es híbrido v4.1 + Poisson v3.1 + heurísticas | “Simulador híbrido: v4.1 para 1X2 y Poisson v3.1 para marcadores” |
| “72 partidos generados desde calendario oficial” | `simulator/page.tsx:280-282` | Se generan combinaciones de grupos; no hay fechas/venues en fixture | “72 cruces de fase de grupos generados desde los grupos oficiales” |
| “El modelo combina ... ranking FIFA ...” | `i18n.tsx:131` | El softmax v4.1 no usa FIFA; solo capas auxiliares/live | “El producto muestra FIFA y lo usa en capas auxiliares; el 1X2 v4.1 base usa Elo y forma” |
| “Ensemble profesional” | Streamlit pages, p. ej. `03_match_predictor.py:54-70` | UI legacy usa v3 y lenguaje no sustentado | “Modelo legacy v3 basado en ratings; resultados experimentales” |
| “Probabilidades calibradas con backtesting histórico” | `docs/MODEL_AUDIT_WC2026.md:117` | v3.x histórico tiene leakage; v4 base sí tiene calibration temporal | Especificar versión, split y postprocesos no validados |
| “xG” en pricing/feature gates | React pricing | Puede confundirse StatsBomb observado con lambda Poisson estimado | Separar “xG observado (cobertura parcial)” de “goles esperados del motor Poisson” |

### Necesitan matiz

- “Machine learning” es defendible para la regresión softmax entrenada, pero no para todas las capas. La simulación FIFA-strict y ratings v3.x contienen fórmulas heurísticas.
- “Calibrado” debe significar “softmax base calibrado con temperature scaling en validation”; no todo el sistema live/tournament.
- “Grupos oficiales” sí; “fixture/calendario oficial” no verificado en el artefacto de simulación.

### Texto metodológico recomendado

> Draft Analytica v4.1 estima probabilidades 1X2 con una regresión multinomial entrenada sobre resultados internacionales, Elo prepartido, forma reciente, fuerza media de rivales, descanso y tipo de partido. La calibración por temperatura se ajustó en un periodo de validación temporal y se evaluó en un holdout posterior. Para marcadores y simulación de torneo, el producto combina esas probabilidades con una matriz Poisson auxiliar basada en ratings v3.1; esta capa de scorelines y los ajustes live no tienen todavía la misma validación temporal end-to-end. xG observado, valor de mercado y datos de jugadores se muestran o incorporan solo donde hay cobertura, que no es uniforme entre selecciones. Las salidas son estimaciones, no garantías.

## 12. Roadmap P0/P1/P2/P3

### P0 — Crítico antes de vender más

1. Separar modos `pre_tournament`, `remaining_conditional` y `pre_match`; congelar cutoffs.
2. Eliminar el doble conteo live o demostrar/entrenar un overlay único.
3. Hacer que `forecast_date` recorte Elo, forma e historial realmente.
4. Publicar atómicamente resultados, ratings, feature store, pesos y manifest con el mismo `as_of`.
5. Backtest del payload exacto servido, incluyendo simetrización y cualquier overlay.
6. Corregir claims de “integral”, “calendario oficial”, FIFA en v4 y “xG”.
7. Alinear defaults/labels de API, React, Streamlit y docs.
8. Añadir tests de no-futuro, paridad training-serving, cutoff y replay histórico.

### P1 — Mejora predictiva de alto impacto

1. Comprar/ingerir fixtures oficiales con kickoff y venue.
2. Snapshot de convocatorias, bajas y lineups con timestamps.
3. xG/xGA match-level reciente para 48/48, con npxG y shots/SOT.
4. FIFA histórico actualizado después de 2024 y snapshot vigente con fecha efectiva.
5. Modelo de goles entrenado: Poisson jerárquico/Dixon–Coles como baseline; comparar con tabular 1X2.
6. Weighted form con decay, rival y competición; ataque/defensa separados.
7. Backtest rolling/expanding por competición, confederación, tier y cobertura.
8. Benchmark con opening/closing odds, sin usar closing odds como feature si el objetivo es independencia pre-market.

### P2 — Profesionalización

1. Feature store point-in-time con claves `entity_id`, `event_time`, `created_time`, `source_version`.
2. Data contracts y checks: unicidad, schema, freshness, cobertura, aliases, no-futuro.
3. Registry de datasets/modelos con hash, commit, config, métricas y aprobación.
4. Reporte automático de Log Loss, Brier, ECE, calibration, drift y segmentos.
5. Shadow predictions congeladas antes del kickoff y evaluación posterior.
6. Monitoreo de fallbacks y diferencias por confederación.
7. CI de replay: reconstruir una fecha histórica y verificar identidad.

### P3 — Diferenciadores avanzados

1. Player-level availability/minutes y ratings por posición.
2. Profundidad top11/top15/top23, bench, age/experience y league strength.
3. Travel desde team base, timezone, altitud y clima real.
4. Modelo específico de penales/prórroga.
5. Explicabilidad local estable (contribuciones en logits) y model cards por versión.
6. Ensemble entrenado con stacking temporal solo si supera baselines y odds de forma estable.

## 13. Recomendación final: qué comprar, qué construir y qué no vale la pena todavía

### Comprar/licenciar

1. **Proveedor internacional prepartido completo:** fixtures, lineups, injuries/suspensions, rosters e IDs de jugadores.
2. **Stats de partido 48/48:** xG/xGA, npxG, shots/SOT, possession, corners con histórico y timestamps.
3. **Odds históricas y live con opening/closing:** principalmente para benchmark y calibración externa.
4. **Minutos/club/posición de jugadores:** si el roadmap player-level es comercialmente prioritario.

Antes de comprar, exigir: cobertura de selecciones, derechos comerciales, histórico, timestamps efectivos, IDs estables, SLA y posibilidad de snapshots.

### Construir

1. Feature store as-of y manifests atómicos.
2. Pipeline único de `MatchDistribution` compartido por API y torneo.
3. Modelo de goles jerárquico y calibración end-to-end.
4. Backtesting rolling con replay y segmentos.
5. Data quality/monitoring/fallback observability.
6. Texto metodológico generado desde metadata de la versión activa.

### No priorizar todavía

- Redes neuronales profundas, transformers o tracking sin datos completos.
- Clima hipergranular antes de tener schedule, lineups y xG 48/48.
- Referee/card microfeatures antes de resolver snapshots y validación.
- Un ensemble más complejo sobre features actuales; aumentaría opacidad sin corregir leakage.
- Claims de edge contra mercado hasta tener benchmark de odds fuera de muestra.

## Conclusión

**Hoy Draft Analytica está en nivel 5/10 para predicción profesional de selecciones.** Tiene un baseline 1X2 entrenado y temporalmente evaluado mejor que una fórmula puramente estática, además de una infraestructura de simulación funcional. No alcanza todavía un estándar 8/10 porque la ruta final servida no está validada como sistema único, hay doble conteo y falta de cutoffs live, las señales avanzadas son parciales/snapshot, el modelo de goles es heurístico y faltan benchmarks externos y datos prepartido críticos.

Para llegar a 8/10: primero corregir P0 (as-of, live, serving parity y claims); después completar xG/rosters/availability/odds y entrenar un modelo de goles coherente; finalmente institucionalizar versionado, monitoreo y backtests segmentados. La mejora no depende de “más IA”, sino de mejor temporalidad, datos y disciplina experimental.

## Apéndice A — Pruebas ejecutadas

Se ejecutaron, sin escribir artefactos persistentes del proyecto, dos suites focalizadas con `pytest` y basetemp del sistema:

- v4 feature store, v4.1 weighted model, API predictions, calibration validation, Poisson, torneo oficial y bracket: **28 passed**.
- scientific audit, métricas/backtesting, v3.1, live calibration, matchday gate, fast sampler, knockout y FIFA dominance: **36 passed**.

Total: **64 passed, 0 failed**.

Estas pruebas validan contratos y comportamiento implementado. No sustituyen una validación predictiva externa ni corrigen los riesgos metodológicos descritos.
