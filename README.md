# WC2026 Analytics Pro

WC2026 Analytics Pro is the technical foundation for a future premium sports analytics platform focused on the 2026 FIFA World Cup.

This repository is progressing through phased analytics foundations: portable data ingestion, canonical tables, historical team features, internal model-ready ratings, FIFA ranking integration, internally computed Elo, ensemble ratings, a calibrated Poisson baseline, backtesting diagnostics, individual-match simulation tools, the 48-team World Cup 2026 format engine, official WC2026 group simulation, a minimal FastAPI backend, a Streamlit UI premium foundation, report exports, and mock product access tiers.

It does not include payment flows, real login, notebooks, XGBoost, scraping, official FIFA fixture scheduling, official FIFA bracket mapping, or real billing. FIFA/Coca-Cola Men's World Ranking fields are supported as a separate external data source when manually provided or successfully fetched.

## Product Overview

The current product MVP includes a FastAPI analytics backend and a Streamlit SaaS-style frontend. The recommended premium model is `ensemble_v3`, combining FIFA fields, internal Elo, `model_score_v2` and data-quality signals. `fifa_weighted_v2` remains the stable current-form forecast, and `baseline_v1` remains available as a historical benchmark.

Streamlit pages:

- Dashboard Pro
- Rankings
- Team Intelligence
- Match Center
- Match Simulator
- World Cup 2026 Simulator
- Scenario Builder
- Reports Center
- Methodology
- Product / Access

Run backend:

```bash
uvicorn backend.api.main:app --reload
```

Run frontend:

```bash
streamlit run frontend/streamlit_app/app.py
```

## Phase 17 - Premium React Frontend

Se agrego un nuevo frontend premium en Next.js/TypeScript para que el producto pueda mostrarse como una plataforma SaaS profesional, manteniendo Streamlit como app legacy/admin.

Ubicacion:

- `frontend/react_app`

Stack:

- Next.js
- TypeScript
- Tailwind CSS
- lucide-react
- Recharts

Run React frontend:

```bash
cd frontend/react_app
npm install
npm run dev
```

Abrir:

```text
http://localhost:3000
```

Variables:

```text
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000
```

Rutas React:

- `/`
- `/dashboard`
- `/rankings`
- `/teams`
- `/match-center`
- `/simulator`
- `/groups`
- `/reports`
- `/methodology`

El frontend React consume FastAPI cuando los endpoints existen y muestra estados fallback claros cuando algun endpoint todavia no esta disponible. No incluye login real, pagos reales ni base de datos de usuarios.

## Phase 28 - FASE 4 Producto Premium + Data Real + UX Profesional

La beta React ahora incluye una capa comercial mock para convertir la experiencia en producto premium vendible sin integrar pagos reales todavia.

Incluido:

- Navegacion responsive centralizada en `NAV_ITEMS`; desktop y mobile drawer ya no mantienen listas duplicadas.
- Guards Free/Premium/Pro en frontend y backend con plan mock.
- Data Explorer premium con vista de partidos, marcador, goles local/visitante, resultado y filtros por torneo, anio, seleccion, fase, resultado y local/visitante.
- Busqueda de tablas optimizada para columnas relevantes; se evita `df.astype(str)` global por request.
- Players Explorer con tabla de producto: posicion unica, edad, seleccion, partidos, goles, tarjetas y valor de mercado solo si existe dato real.
- Adapter xG/market value con fallback `manual_csv`, outputs vacios honestos cuando el proveedor no tiene cobertura, y `enrichment_provenance.csv`.
- Dataset normalizado `player_market_value.csv` con `player_id`, `player_name`, `team`, `national_team`, `market_value_eur`, `source`, `as_of_date`.
- `ensemble_v3_1` como capa conservadora con fallback exacto a `ensemble_v3` cuando no hay xG/market real.
- Backtest comparativo v3 vs v3.1 con Accuracy, Log Loss, Brier Score y calibration error.

Planes mock:

- Free: home, metodologia, rankings limitados, predictor demo.
- Premium: simulador completo, data explorer, players, teams, PDFs y escenarios.
- Pro: API, batch simulations, exportaciones y reportes custom.

Comandos FASE 4:

```bash
python scripts/ingest_recent_xg_and_market_values.py --provider manual_csv
python scripts/build_team_model_ratings_v31.py
python scripts/backtest_model_v31.py
```

Resultado actual esperado sin proveedor externo: `team_model_ratings_v31.csv` se genera con fallback a v3 y el backtest reporta metricas identicas.

Phase 18 conecto el frontend premium a contratos reales del backend y agrego adapters de presentacion para no exponer nombres tecnicos de columnas al usuario final. Nuevo endpoint de soporte:

```text
GET /world-cup-2026/official-groups
GET /data/official-groups
```

Tambien se habilito CORS de desarrollo para `http://localhost:3000`.

## Phase 16 - Grupos Oficiales, Elo y Ensemble V3

La plataforma ya incluye una capa profesional para el Mundial 2026 con grupos oficiales cargados como dato externo local, ratings Elo internos calculados desde `matches.csv`, y el modelo `ensemble_v3`.

Archivos principales:

- `data/external/fifa/world_cup_2026_groups_official.csv`
- `data/external/fifa/team_name_aliases.csv`
- `data/processed/ratings/team_elo_ratings.csv`
- `data/processed/ratings/team_model_ratings_v3.csv`

Modelos disponibles:

- `ensemble_v3`: modelo premium recomendado. Combina FIFA, Elo interno, `model_score_v2`, historico y calidad de datos.
- `fifa_weighted_v2`: forecast estable de forma actual basado principalmente en FIFA points.
- `baseline_v1`: benchmark historico.

Comandos de reconstruccion:

```bash
python scripts/validate_official_wc2026_groups.py
python scripts/build_elo_ratings.py
python scripts/build_team_model_ratings_v3.py
python scripts/run_official_wc2026_simulation.py --n-tournaments 100 --model-version ensemble_v3
```

Endpoint oficial:

```text
POST /simulate/world-cup-2026/official
```

El simulador oficial usa los grupos A-L, clasifica top 2 de cada grupo, suma los 8 mejores terceros, construye una ronda de 32 y simula hasta la final. Si el bracket oficial completo no esta cargado como dato, se utiliza una aproximacion deterministica documentada. No se inventa calendario ni fixture oficial.

### Ultra Fast Official WC2026 Simulator

El endpoint oficial ahora usa por defecto un motor rapido basado en cache analitico de probabilidades Poisson. El objetivo es evitar el cuello de botella del flujo legacy, donde cada partido dentro de cada torneo podia volver a ejecutar simulaciones internas y recalculos repetidos.

Motor default:

- `engine="fast"`

Motor alternativo:

- `engine="legacy"`

Modos de muestreo:

- `monte_carlo`: muestrea marcadores desde la matriz Poisson completa. Puede producir sorpresas reales porque sigue siendo probabilistico.
- `favorite`: fuerza que avance el resultado 1X2 favorito. Es util para explorar el camino mas probable sin upsets.
- `most_likely`: usa el marcador exacto mas probable.
- `expected_score`: usa goles esperados redondeados.

El motor fast:

- precalcula un cache dirigido de probabilidades por matchup;
- usa matrices Poisson normalizadas hasta `max_goals`;
- no usa `n_match_simulations` para cada partido, aunque mantiene el campo en la API por compatibilidad;
- evita pandas dentro del loop interno del torneo;
- agrega contadores incrementalmente sin guardar todos los torneos completos en memoria;
- devuelve `runtime_stats` con tiempo total, torneos por segundo, tamano del cache, modo de muestreo y motor usado.

Ejemplo de request:

```json
{
  "n_tournaments": 10000,
  "n_match_simulations": 1000,
  "random_seed": 42,
  "model_version": "ensemble_v3",
  "engine": "fast",
  "sampling_mode": "monte_carlo",
  "batch_size": 500,
  "max_goals": 10
}
```

Benchmark local:

```bash
python scripts/benchmark_fast_wc2026.py --n-tournaments 100
python scripts/benchmark_fast_wc2026.py --n-tournaments 1000
python scripts/benchmark_fast_wc2026.py --n-tournaments 10000
```

Benchmark local medido en esta fase con `ensemble_v3`, `sampling_mode="monte_carlo"` y cache analitico:

| Torneos | Tiempo | Torneos/segundo |
| ---: | ---: | ---: |
| 100 | 0.84s | 119.22 |
| 1,000 | 2.30s | 434.38 |
| 10,000 | 16.66s | 600.40 |

La corrida legacy reportada antes para 10,000 torneos tomo aproximadamente 3,070s. La ruta fast reduce esa corrida a ~16.66s en el benchmark local, una mejora aproximada de 184x. En `sampling_mode="favorite"`, 10,000 torneos tomaron 18.52s y devuelven un camino deterministico donde el favorito 1X2 avanza.

### FIFA-Strict Simulator Calibration

El simulador oficial fast soporta `calibration_mode`:

- `fifa_strict`: default recomendado. Aplica jerarquia competitiva con FIFA rank, FIFA points, Elo y `model_score_v3`.
- `balanced`: comportamiento mas flexible para pruebas.
- `favorite_path`: camino esperado; fuerza el avance del equipo con mayor probabilidad de avanzar.

La calibracion ajusta lambdas Poisson y la distribucion de marcadores en mismatches, sin eliminar totalmente sorpresas en Monte Carlo. En eliminatorias separa:

- probabilidad de ganar en 90 minutos;
- probabilidad de empate en 90 minutos;
- probabilidad de avanzar, repartiendo el empate segun fuerza relativa.

Diagnosticar un matchup:

```bash
python scripts/diagnose_matchup.py --team-a France --team-b "DR Congo" --model-version ensemble_v3 --calibration-mode fifa_strict
python scripts/diagnose_matchup.py --team-a Portugal --team-b Algeria --model-version ensemble_v3 --calibration-mode fifa_strict
python scripts/diagnose_matchup.py --team-a Spain --team-b "New Zealand" --model-version ensemble_v3 --calibration-mode fifa_strict
```

### Private Beta Access

La app React incluye acceso beta privado con usuario/contrasena y JWT simple. No hay pagos reales, registro publico, OAuth ni base de datos de usuarios.

Crear usuario beta:

```bash
python scripts/create_beta_user.py --username beta1 --display-name "Usuario Beta 1" --role beta
python scripts/create_beta_user.py --username harold --display-name "Harold" --role admin
```

Activar beta auth:

```text
BETA_AUTH_ENABLED=true
JWT_SECRET_KEY=change-me-to-a-long-random-secret
JWT_EXPIRE_MINUTES=1440
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
```

Desactivar para desarrollo local:

```text
BETA_AUTH_ENABLED=false
```

Endpoints beta:

- `POST /auth/login`
- `GET /auth/me`
- `POST /auth/logout`
- `GET /auth/beta-status`
- `POST /feedback`
- `GET /feedback` solo admin

Feedback se guarda en:

```text
data/feedback/beta_feedback.jsonl
```

Guia de deploy beta:

- `docs/beta_deploy.md`

### Cómo compartir la beta con amigos

No compartas `http://localhost:3000/login`. `localhost` solo funciona en tu PC; para tus amigos apunta a sus propias computadoras.

Para compartir una beta temporal necesitas una URL pública para React y, normalmente, otra URL pública para FastAPI.

Guía detallada:

- `docs/beta_tunnel.md`

Flujo recomendado:

1. Crear usuario beta.
2. Levantar FastAPI local.
3. Levantar React local.
4. Crear túnel público para React.
5. Crear túnel público para FastAPI.
6. Configurar `NEXT_PUBLIC_API_BASE_URL` con la URL pública del backend.
7. Configurar `CORS_ALLOWED_ORIGINS` con la URL pública del frontend.
8. Reiniciar backend y React.
9. Compartir la URL pública del frontend terminada en `/login`.

Crear usuario beta:

```bash
python scripts/create_beta_user.py --username beta1 --display-name "Usuario Beta 1" --role beta
```

Verificar readiness local:

```bash
python scripts/check_beta_ready.py
```

Cloudflare Tunnel:

```bash
cloudflared tunnel --url http://localhost:3000
cloudflared tunnel --url http://localhost:8000
```

ngrok:

```bash
ngrok http 3000
ngrok http 8000
```

Variables clave:

```text
NEXT_PUBLIC_API_BASE_URL=https://URL-PUBLICA-DEL-BACKEND
BETA_AUTH_ENABLED=true
JWT_SECRET_KEY=un-secreto-largo-y-privado
CORS_ALLOWED_ORIGINS=https://URL-PUBLICA-DEL-FRONTEND
```

Esto no es deploy definitivo. Tu PC debe estar encendida y los túneles deben seguir activos.

## Competition Scope

WC2026 Analytics Pro is focused by default on the FIFA Men's World Cup 2026. The historical source dataset includes both FIFA Men's World Cup and FIFA Women's World Cup tournaments, so the pipeline uses an explicit competition scope.

Default scope:

- `mens_world_cup`

Supported scopes:

- `mens_world_cup`: FIFA Men's World Cup only.
- `womens_world_cup`: FIFA Women's World Cup only.
- `all`: all available tournaments.

Rebuild the current men's World Cup pipeline:

```bash
python scripts/build_canonical_tables.py --scope mens_world_cup
python scripts/build_team_features.py --scope mens_world_cup
python scripts/build_team_ratings.py --scope mens_world_cup
python -m pytest -p no:cacheprovider
```

To process all tournaments, use `--scope all`. To process the women's World Cup subset, use `--scope womens_world_cup`.

The feature and rating scripts assume the canonical tables were rebuilt with the same scope first.

Current scope filtering is strict for tournaments, matches, goals, penalty kicks, standings, appearances, and other tournament-linked tables. Player, manager, and referee dimensions can remain global when there is no reliable direct tournament relationship in the initial canonical layer.

## Setup

Create and activate a virtual environment, then install dependencies:

```bash
pip install -r requirements.txt
```

## Ingest Raw World Cup CSVs

CSV files should be copied from an external folder into the internal project folder `data/raw/`.

Example:

```bash
python scripts/ingest_worldcup_data.py --source-dir "R:\Descargas\worldcup-master\data-csv"
```

To replace existing files in `data/raw/`:

```bash
python scripts/ingest_worldcup_data.py --source-dir "R:\Descargas\worldcup-master\data-csv" --overwrite
```

The ingestion script copies only `.csv` files and does not modify the external source folder.

## Validate Raw Data

You can inspect expected raw-data coverage from Python:

```bash
python -c "from src.validation import print_raw_data_status; print_raw_data_status()"
```

The validation reports which expected CSV files are available and which are still missing. It does not fail when files are missing.

## Build Processed Tables

Build cleaned copies of all available raw CSVs:

```bash
python scripts/build_processed_tables.py
```

Processed files are written to `data/processed/` with the same file names. Raw files are not modified.

## Data Profiling And Data Dictionary

Generate a lightweight quality profile for all available raw CSV files:

```bash
python scripts/profile_raw_data.py
```

This writes `data/reports/raw_data_profile.json` with row counts, column counts, dtypes, missing values, duplicated rows, memory usage, and likely column categories.

Generate an automatic global data dictionary from `data/raw/`:

```bash
python scripts/generate_data_dictionary.py
```

This writes `data/reports/data_dictionary.csv` with inferred roles, null counts, unique counts, and sample values for every available raw-data column.

## Canonical Tables

Canonical tables are stable dimension and fact tables built from the cleaned CSVs in `data/processed/`. They provide a first analytics-friendly layer for teams, tournaments, players, managers, referees, matches, goals, and penalty kicks.

Generate all canonical tables:

```bash
python scripts/build_canonical_tables.py --scope mens_world_cup
```

The generated files are written to `data/processed/canonical/`:

- `dim_teams.csv`
- `dim_tournaments.csv`
- `dim_players.csv`
- `dim_managers.csv`
- `dim_referees.csv`
- `fact_matches.csv`
- `fact_goals.csv`
- `fact_penalty_kicks.csv`

These tables only standardize and organize existing data. They do not add rankings, predictive features, ratings, simulations, or external data.

## Team Historical Features

Team historical features are aggregate statistics by national team built from the canonical tables in `data/processed/canonical/`. They summarize historical matches, outcomes, goals, tournament participation, podium finishes, and penalty-kick information.

Generate the team feature table:

```bash
python scripts/build_team_features.py --scope mens_world_cup
```

The generated file is written to:

- `data/processed/features/team_historical_features.csv`

These features are historical aggregates only. They do not include ratings, predictive model features, FIFA ranking data, Elo, power ratings, simulations, or external data.

## Internal Team Ratings

Internal team ratings are WC2026 Analytics Pro metrics derived from `data/processed/features/team_historical_features.csv`. They combine historical strength, attack, defense, experience, penalties, and tournament success into explainable 0-100 ratings.

These ratings are internal product metrics. They are not FIFA rank, not FIFA points, and not Elo ratings.

Generate the internal ratings:

```bash
python scripts/build_team_ratings.py --scope mens_world_cup
```

The generated file is written to:

- `data/processed/ratings/team_internal_ratings.csv`

The output includes `power_rating`, which is an internal WC2026 Analytics Pro metric based only on historical World Cup data already present in the project.

## Team Lineage And Model Ratings

Team lineage separates the original historical team name from the model-oriented team name used for future 2026 analysis.

- `historical_team_name`: the name as it appears in the historical dataset.
- `model_team_name`: the consolidated name used for model-ready ratings.

For model-oriented ratings, `West Germany` is consolidated into `Germany`. This keeps Germany's historical men's World Cup performance together for future modeling.

Legacy teams are not automatically mapped to modern successor teams because those mappings are analytically debatable:

- `Soviet Union` is marked as legacy and is not mapped to Russia.
- `Yugoslavia` is marked as legacy and is not mapped to Serbia.
- `Czechoslovakia` is marked as legacy and is not mapped to Czech Republic.
- `East Germany` is marked as legacy and is not mapped to Germany.

Model-ready ratings add:

- `reliability_score`: a 0-1 sample-size confidence score based mainly on matches played, with a small tournament participation component.
- `adjusted_power_rating`: an internal calibrated rating that shrinks low-reliability teams toward a neutral baseline of 50.
- `sample_size_label`: sample-size bucket based on matches played.
- `is_model_eligible`: primary model/ranking eligibility flag.
- `ranking_score`: the primary model ranking score, populated only for eligible teams.

Sample-size labels:

- `high_sample`: 50+ matches.
- `medium_sample`: 20-49 matches.
- `low_sample`: 10-19 matches.
- `very_low_sample`: 1-9 matches.
- `no_sample`: 0 matches or missing sample.

Teams with fewer than 10 matches are retained in the model ratings file for review, but they are not eligible for the primary ranking or future model input by default. This prevents very small samples from appearing too high just because their adjusted rating was pulled toward the neutral baseline.

Generate model-ready ratings:

```bash
python scripts/build_model_team_ratings.py
```

The generated file is written to:

- `data/processed/ratings/team_model_ratings.csv`

## Poisson Goal Model Baseline

The Poisson goal model is the first single-match predictive baseline in WC2026 Analytics Pro. It estimates expected goals and 1X2 probabilities for two teams using historical goal rates and internal model-ready ratings.

This is a baseline model. It does not use Elo, XGBoost, ensemble models, simulations, or official fixture data. The probabilities are estimates, not certainties.

The model uses:

- `avg_goals_for`
- `avg_goals_against`
- `adjusted_power_rating`
- `ranking_score`
- `model_score_v2` when the FIFA-weighted model version is selected
- `is_model_eligible`
- `sample_size_label`

Expected goals are estimated from each team's attack rate, the opponent's goals-against profile, and a soft adjustment from the difference in internal adjusted power rating. The model is calibrated to avoid inflated scorelines by using dampened attack/defense exponents, clipped rating adjustments, and bounded expected goals.

Default calibration:

- `baseline_goals`: 1.20
- `attack_weight`: 0.60
- `defense_weight`: 0.40
- `rating_weight`: 0.20
- expected goals per team bounded between 0.25 and 3.25
- rating adjustment bounded between 0.75 and 1.25

Run a prediction:

```bash
python scripts/predict_match_poisson.py --team-a "Brazil" --team-b "Germany"
```

Other examples:

```bash
python scripts/predict_match_poisson.py --team-a "Argentina" --team-b "France"
python scripts/predict_match_poisson.py --team-a "Mexico" --team-b "United States"
```

## Predictive Model Versions

The prediction and simulation services support three Poisson model versions:

- `ensemble_v3`: professional ensemble recommended for premium product views. It uses `model_score_v3`, which combines FIFA fields, internally computed Elo, `model_score_v2`, historical strength and data-quality signals.
- `fifa_weighted_v2`: forecast-oriented stable version for 2026. It uses `model_score_v2` with fallback to `ranking_score` and `adjusted_power_rating`.
- `baseline_v1`: historical baseline used for continuity and backtesting. It uses `ranking_score` with fallback to `adjusted_power_rating`, and keeps the original Poisson calibration.

`model_score_v2` is an internal FIFA-heavy metric built primarily from official FIFA/Coca-Cola points plus smaller historical and reliability components. It is not an official FIFA ranking and it is not Elo.

Poisson calibration profiles:

- `ensemble_v3`: `baseline_goals=1.28`, `attack_weight=0.35`, `defense_weight=0.25`, `rating_weight=1.05`, rating adjustment clipped to `0.62-1.38`.
- `baseline_v1`: `baseline_goals=1.20`, `attack_weight=0.60`, `defense_weight=0.40`, `rating_weight=0.20`, rating adjustment clipped to `0.75-1.25`.
- `fifa_weighted_v2`: `baseline_goals=1.25`, `attack_weight=0.35`, `defense_weight=0.25`, `rating_weight=0.95`, rating adjustment clipped to `0.65-1.35`.

The v2 calibration intentionally reduces dependence on historical goal averages and makes `model_score_v2` the dominant match-strength signal. This keeps `baseline_v1` available while making `fifa_weighted_v2` better aligned with a current-form World Cup 2026 forecast.

Recommended API and Streamlit model version:

- `ensemble_v3` when `team_model_ratings_v3.csv` exists.
- `fifa_weighted_v2` remains the stable fallback.

Compare model versions:

```bash
python scripts/compare_model_versions.py
```

FastAPI request bodies can specify the version:

```json
{
  "team_a": "Brazil",
  "team_b": "Germany",
  "model_version": "ensemble_v3"
}
```

Use `"fifa_weighted_v2"` for the stable current-form model or `"baseline_v1"` to keep the historical baseline available for comparison.

## Poisson Backtesting

Poisson backtesting evaluates the baseline model against historical men's World Cup matches from `data/processed/canonical/fact_matches.csv` using model-ready ratings from `data/processed/ratings/team_model_ratings.csv`.

It reports:

- evaluated and skipped matches
- 1X2 accuracy
- multiclass Brier score
- 1X2 log loss
- accuracy by year
- accuracy by tournament
- accuracy by confidence bucket
- average predicted probabilities
- average total expected goals

Run the full backtest:

```bash
python scripts/backtest_poisson.py
```

Run a recent-era backtest:

```bash
python scripts/backtest_poisson.py --min-year 1998
python scripts/backtest_poisson.py --min-year 1998 --max-year 2022
```

Outputs are written to:

- `data/reports/backtesting/poisson_backtest_results.csv`
- `data/reports/backtesting/poisson_backtest_summary.json`

## Backtesting Diagnostics And Baseline Comparison

Backtesting diagnostics compare the Poisson baseline against a naive ranking-score baseline. The naive baseline predicts `home_win`, `draw`, or `away_win` from the difference between each team's internal `ranking_score`; if the difference is small, it predicts a draw.

Diagnostics help answer:

- which matches were skipped and why
- whether the model underpredicts draws
- accuracy by year and tournament
- accuracy by confidence bucket
- actual result distribution vs predicted result distribution
- whether Poisson improves over the naive ranking baseline

Key terms:

- `accuracy_lift`: Poisson accuracy minus naive baseline accuracy.
- `skipped matches`: matches not evaluated because one or both teams were unavailable in model-ready ratings.
- `confidence buckets`: groups based on the model's highest 1X2 probability.

Run diagnostics:

```bash
python scripts/backtest_poisson_diagnostics.py
python scripts/backtest_poisson_diagnostics.py --min-year 1998
python scripts/backtest_poisson_diagnostics.py --min-year 1998 --max-year 2022 --draw-threshold 3.0
```

Outputs are written to `data/reports/backtesting/`:

- `poisson_diagnostics_summary.json`
- `poisson_accuracy_by_year.csv`
- `poisson_accuracy_by_tournament.csv`
- `poisson_accuracy_by_confidence.csv`
- `poisson_result_distribution.json`
- `poisson_prediction_distribution.json`
- `poisson_skipped_matches.csv`
- `naive_baseline_results.csv`
- `model_vs_baseline_comparison.json`

## Monte Carlo Match Simulator

The Monte Carlo match simulator uses `PoissonGoalModel` baseline v1 expected goals as Poisson rate parameters, then simulates an individual match thousands of times.

It reports:

- simulated 1X2 probabilities
- simulated average goals
- scoreline distribution
- top scorelines
- over/under goal probabilities
- probability that both teams score

This simulator is for individual matches only. It does not simulate the full tournament, groups, brackets, or World Cup 2026 structure yet. Results are probabilistic estimates, not certainties.

Run simulations:

```bash
python scripts/simulate_match.py --team-a "Brazil" --team-b "Germany" --n-simulations 10000
python scripts/simulate_match.py --team-a "Argentina" --team-b "France" --n-simulations 10000
python scripts/simulate_match.py --team-a "Mexico" --team-b "United States" --n-simulations 10000 --save-results
```

When `--save-results` is used, outputs are written to:

- `data/reports/simulations/`

## Batch Match Simulator

The batch match simulator runs multiple individual match simulations from a scenario CSV. It combines `MonteCarloMatchSimulator` with the calibrated `PoissonGoalModel` baseline v1, so each fixture is still simulated as an individual match.

The included file `data/scenarios/sample_fixtures.csv` is a synthetic sample scenario for testing the pipeline. It is not an official FIFA World Cup 2026 fixture list.

Fixture CSVs must include:

- `match_id`
- `team_a`
- `team_b`

Optional metadata columns:

- `tournament_name`
- `stage_name`
- `group_name`
- `neutral_site`

Run the sample batch:

```bash
python scripts/simulate_batch_matches.py
```

Run with an explicit fixtures file and simulation count:

```bash
python scripts/simulate_batch_matches.py --fixtures-path data/scenarios/sample_fixtures.csv --n-simulations 10000
```

Outputs are written to:

- `data/reports/simulations/sample_batch_simulation_results.csv`
- `data/reports/simulations/sample_batch_simulation_summary.json`

If one fixture fails, the batch continues and records that row with `status = failed` and an `error_message`.

## Generic Tournament Simulator

The generic tournament simulator runs a small reusable tournament format on top of `MonteCarloMatchSimulator` and `PoissonGoalModel`. It supports a group stage, simplified standings, top-two qualification per group, semifinals, a final, champion probabilities, and advancement probabilities across many tournament runs.

The included file `data/scenarios/sample_tournament_8_teams.csv` is a synthetic 8-team sample tournament:

- Group A: Brazil, Germany, Mexico, United States.
- Group B: Argentina, France, Spain, Portugal.

It is not an official FIFA World Cup 2026 tournament file, fixture list, or bracket.

Tournament CSVs must include:

- `tournament_id`
- `tournament_name`
- `group_name`
- `team_name`

Optional column:

- `seed`

For the sample format, each group plays round-robin matches, the top two teams per group qualify, and the simplified knockout bracket is:

- Semi Final 1: Group A rank 1 vs Group B rank 2.
- Semi Final 2: Group B rank 1 vs Group A rank 2.
- Final: semifinal winners.

Group standings use a simplified tie-breaker:

1. points
2. goal difference
3. goals for
4. team name

This is intentionally not the full FIFA tie-breaker rule set.

Run the sample tournament:

```bash
python scripts/simulate_sample_tournament.py
```

Run and save outputs:

```bash
python scripts/simulate_sample_tournament.py --n-tournaments 1000 --save-results
```

Saved outputs are written to:

- `data/reports/simulations/sample_tournament_runs.csv`
- `data/reports/simulations/sample_tournament_summary.json`

## World Cup 2026 Format Engine

The World Cup 2026 format engine simulates the expanded men's tournament structure with 48 teams:

- 12 groups of 4 teams.
- Group round-robin.
- Top 2 teams from each group qualify.
- The 8 best third-place teams also qualify.
- 32-team knockout stage.
- Round of 32, Round of 16, Quarter-finals, Semi-finals, and Final.

The included file `data/scenarios/sample_world_cup_2026_48_teams.csv` is a synthetic sample scenario built from teams available in the internal model ratings. It is not an official FIFA World Cup 2026 fixture list, official bracket, official draw, or final qualified-team list.

Tournament CSVs must include:

- `tournament_id`
- `tournament_name`
- `group_name`
- `team_name`

Optional column:

- `seed`

Validation requires exactly 48 teams, 12 groups, and 4 teams per group.

Group standings use a simplified tie-breaker:

1. points
2. goal difference
3. goals for
4. team name

Third-place teams are ranked with the same simplified performance order. The Round of 32 uses a simplified seeded pairing algorithm that tries to avoid same-group pairings when possible. This is intentionally not the official FIFA 2026 bracket mapping.

Run the sample 48-team format simulation:

```bash
python scripts/simulate_world_cup_2026_sample.py
```

Run and save outputs:

```bash
python scripts/simulate_world_cup_2026_sample.py --n-tournaments 100 --save-results
```

Saved outputs are written to:

- `data/reports/simulations/world_cup_2026_sample_runs.csv`
- `data/reports/simulations/world_cup_2026_sample_summary.json`

## World Cup 2026 Engine Validation

The validation layer checks the sample World Cup 2026 format engine before any UI, API, or more advanced modeling work is added.

It validates:

- group-stage integrity
- standings integrity
- Round of 32 qualifier composition
- knockout bracket integrity
- one full tournament run
- multi-run tournament outputs
- phase probability consistency
- sample scenario quality against model-ready ratings

The validator checks that the sample has 48 teams, 12 groups, and 4 teams per group. It also detects duplicate teams, teams missing from `team_model_ratings.csv`, non-model-eligible teams, and very-low-sample teams.

The sample scenario is still synthetic. It is not an official FIFA World Cup 2026 fixture list, official draw, official bracket, or final qualified-team list.

Run validation:

```bash
python scripts/validate_world_cup_2026_engine.py
```

Run validation and save the report:

```bash
python scripts/validate_world_cup_2026_engine.py --save-report
```

Saved report:

- `data/reports/simulations/world_cup_2026_validation_report.json`

## Scenario Quality Inspection

Scenario quality inspection checks a scenario CSV against `data/processed/ratings/team_model_ratings.csv`.

It reports:

- total teams
- teams missing from model ratings
- non-model-eligible teams
- very-low-sample teams
- duplicate teams
- model-eligible replacement suggestions
- `is_clean`

`is_clean` is `true` only when:

- there are no duplicate teams
- every scenario team exists in model ratings
- every scenario team is model eligible
- no scenario team has `very_low_sample`

The included `sample_world_cup_2026_48_teams.csv` remains a synthetic sample scenario. It is not an official FIFA World Cup 2026 fixture list, official draw, official bracket, or final qualified-team list.

Run scenario inspection:

```bash
python scripts/inspect_scenario_quality.py
```

## Custom World Cup 2026 Scenario Builder

The Streamlit World Cup 2026 page supports custom 48-team scenario uploads for Pro/Admin in the mock access layer. This lets a user test what-if tournament fields without depending on the official FIFA draw, fixture list, bracket, or final qualified-team list.

Required CSV columns:

```text
tournament_id,tournament_name,group_name,team_name,seed
```

Format rules:

- exactly 48 unique teams
- exactly 12 groups named `Group A` through `Group L`
- exactly 4 teams per group
- seeds `1-4` inside each group
- no blank `team_name` values

The default model version for scenario simulation is:

- `fifa_weighted_v2`

`baseline_v1` remains available as an advanced historical benchmark. `fifa_weighted_v2` is the current-form forecast version and uses `model_score_v2` as the primary rating signal.

Streamlit workflow:

1. Run the backend.
2. Run Streamlit.
3. Open **World Cup 2026**.
4. Use **Upload Custom Scenario**.
5. Upload a CSV, review format validation and scenario quality, then simulate if valid.

The page also includes **Scenario Format Help** with a downloadable 48-row blank template. Custom scenario uploads are product-prototype functionality only; they do not create users, payments, persistent account storage, or official FIFA forecasts.

Custom scenario API endpoint:

```text
POST /simulate/world-cup-2026/custom
```

Body shape:

```json
{
  "teams": [
    {
      "tournament_id": "CUSTOM_2026",
      "tournament_name": "Custom World Cup 2026 Scenario",
      "group_name": "Group A",
      "team_name": "France",
      "seed": 1
    }
  ],
  "n_tournaments": 100,
  "n_match_simulations": 500,
  "random_seed": 42,
  "model_version": "fifa_weighted_v2"
}
```

Validate a scenario from the terminal:

```bash
python scripts/validate_custom_scenario.py --scenario-path data/scenarios/sample_world_cup_2026_48_teams.csv
```

## FastAPI Minimal Backend

The minimal FastAPI backend exposes the current analytics engine without adding frontend, authentication, payments, external rankings, or a production database.

Install dependencies:

```bash
pip install -r requirements.txt
```

Run the API:

```bash
uvicorn backend.api.main:app --reload
```

Available endpoints:

- `GET /health`
- `GET /rankings/model`
- `POST /predict/match`
- `POST /simulate/match`
- `POST /simulate/world-cup-2026/sample`

PowerShell examples:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/health"

Invoke-RestMethod -Uri "http://127.0.0.1:8000/rankings/model?limit=10"

Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/predict/match" -ContentType "application/json" -Body '{"team_a":"Brazil","team_b":"Germany"}'

Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/simulate/match" -ContentType "application/json" -Body '{"team_a":"Brazil","team_b":"Germany","n_simulations":1000,"random_seed":42}'

Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/simulate/world-cup-2026/sample" -ContentType "application/json" -Body '{"n_tournaments":10,"n_match_simulations":100,"random_seed":42}'
```

The backend reads existing model-ready ratings and scenario files from the project data folders. It returns probabilistic analytics outputs, not betting guarantees or certainties.

## Streamlit UI Premium Foundation

The Streamlit app is now a UI premium foundation for manually testing the FastAPI analytics backend with a cleaner SaaS-style sports analytics presentation. It is still not the final commercial dashboard and does not include login, payments, roles, PostgreSQL, Next.js, external FIFA rankings, Elo, XGBoost, or ensemble models.

The app consumes FastAPI only. It does not run predictive calculations directly in Streamlit.

Run the backend first:

```bash
uvicorn backend.api.main:app --reload
```

Then run Streamlit in a second terminal:

```bash
streamlit run frontend/streamlit_app/app.py
```

By default the app calls:

- `http://127.0.0.1:8000`

You can override this with the environment variable:

- `API_BASE_URL`

Pages included:

- **Home**: premium foundation hero, API status, model engine overview, modules, roadmap, and responsible analytics disclaimer.
- **Dashboard**: backend health, top ranking snapshot, metric cards, and ranking chart.
- **Rankings**: internal model-ready ratings from `/rankings/model`, with controls, table, and ranking-score chart.
- **Match Predictor**: calibrated Poisson prediction from `/predict/match`, with expected goals, probability cards, scorelines, and model notes.
- **Match Simulator**: Monte Carlo single-match simulation from `/simulate/match`, with 1X2 probabilities, over/under metrics, both-teams-score, and scorelines.
- **World Cup 2026**: sample 48-team format simulation from `/simulate/world-cup-2026/sample`, with champion, final, semifinal, and phase probability views.

If FastAPI is not running, the dashboard shows a clear connection error instead of running analytics locally in Streamlit.

The UI uses internal ratings, Poisson baseline v1, and Monte Carlo simulation. It is probabilistic analytics software, not betting advice.

### Mock Product Access

The Streamlit sidebar includes a mock plan selector for product prototyping:

- `Free`: dashboard and rankings only.
- `Basic`: dashboard, rankings, team intelligence, and match center.
- `Pro`: match prediction, match simulation, World Cup 2026 sample/custom simulation, scenario builder, advanced reports, and report downloads.
- `Admin`: full mock access, including admin-only feature flags for future work.

This is not authentication, billing, subscription management, or payment processing. No users, passwords, sessions, Mercado Pago, Stripe, or PostgreSQL tables are created.

Download buttons are shown only for `Pro` and `Admin` in the mock access layer.

## Advanced Analytics Layer

The Advanced Analytics Layer adds premium product intelligence on top of the existing ratings, Poisson and Monte Carlo engines without introducing new heavy models.

Included analytics:

- **Team tiers**: groups teams into title favorites, contenders, knockout threats, group-stage fighters and long shots using `model_score_v2`.
- **Dark horse score**: highlights teams with strong current-form ratings, good reliability and a gap versus historical ranking perception.
- **Favorite risk score**: flags highly rated teams with lower reliability, low sample size or historical fallback signals.
- **Group difficulty**: evaluates custom or sample World Cup groups using average strength, top-team strength and parity.
- **Team group context**: estimates each team's relative strength inside its group and projected group status.
- **Manual scenario adjustments**: lets analysts apply conservative what-if adjustments to match probabilities, then normalizes the 1X2 probabilities.
- **Manual analytical value analyzer**: compares model probabilities with user-entered decimal odds as a mathematical signal only.

Streamlit surfaces these outputs in:

- Dashboard Pro: tiers, dark horses, favorite risk and data quality.
- Team Intelligence: team-level advanced signals and optional manual form context.
- Match Center: manual scenario adjustments and analytical value comparison.
- World Cup 2026: group difficulty and team group context for sample and custom scenarios.
- Reports Center: downloads for dark horses, favorite risk, team tiers and group analytics.

The product generates probabilistic analytics. It does not guarantee sporting outcomes and does not constitute financial advice or betting recommendations.

## Phase 15 — Integración Completa de Datos Históricos y UI en Español

La app Streamlit ahora está orientada a producto en español y usa de forma directa los CSV históricos disponibles en `data/raw/data-csv` con fallback seguro para `data/raw/worldcup/data-csv` si esa estructura existe en otro entorno.

Capas nuevas:

- `src/worldcup_data_loader.py`: inventario, carga, catálogo y validación de integridad de CSVs históricos.
- `src/worldcup_historical_analytics.py`: resúmenes por torneo, perfiles históricos de selecciones, goles, disciplina, jugadores, managers, estadios y sedes.

Dashboards y páginas reforzadas:

- **Dashboard Ejecutivo**: KPIs reales de CSVs, partidos, torneos, selecciones, goles, jugadores, calidad de datos y rankings actuales.
- **Explorador de Datos Históricos**: selección de dataset, preview, nulos, tipos, búsqueda y descarga.
- **Rankings de Selecciones**: `model_score_v2`, `ranking_score`, FIFA rank/points, filtros y gráficas.
- **Inteligencia de Selección**: ratings actuales más perfil mundialista histórico por selección.
- **Centro de Partido**: forecast, simulación, ajustes manuales, value analyzer y contexto histórico entre selecciones.
- **Simulador Mundial 2026**: formato 48 selecciones, escenario base, constructor custom, explorador de resultados, análisis de grupos y template.
- **Goles y Jugadores**: goleadores históricos, goles por torneo/selección, minutos, tipos y apariciones.
- **Contexto del Torneo**: disciplina, estadios, sedes, árbitros y managers.
- **Centro de Reportes**: descargas de catálogo, resumen de torneos, perfiles históricos, rankings, goles, disciplina y reportes de sesión.

El modelo default del producto sigue siendo `fifa_weighted_v2`. `baseline_v1` sigue disponible como benchmark avanzado. No se inventan fixtures oficiales FIFA 2026 ni clasificados oficiales si no existen en datos.

Comandos principales:

```bash
uvicorn backend.api.main:app --reload
streamlit run frontend/streamlit_app/app.py
python -m pytest -p no:cacheprovider
```

Limitaciones actuales:

- No hay fixture oficial FIFA 2026 hardcodeado.
- No hay login real ni pagos reales.
- No hay XGBoost, Elo ni scraping.
- La migración futura a React/Next.js debería consumir la misma API FastAPI y reutilizar las capas `worldcup_data_loader` y `worldcup_historical_analytics` como fuente de endpoints analíticos.

## Report Export Foundation

The reporting foundation exports simple CSV, Excel, and JSON artifacts from existing analytics outputs.

Initial report types:

- Rankings report.
- Match prediction report.
- Match simulation report.
- World Cup 2026 sample simulation report.

Run sample exports:

```bash
python scripts/export_sample_reports.py
```

Outputs are written to:

- `data/reports/exports/`

The exporter creates metadata JSON files, CSV tables, and multi-sheet Excel workbooks where useful. PDF exports, email delivery, real subscriptions, and paid report generation are intentionally out of scope for now.

## FIFA Ranking Integration

WC2026 Analytics Pro can ingest official FIFA/Coca-Cola Men's World Ranking fields as external data while keeping them separate from internal ratings.

Official source:

- `https://inside.fifa.com/fifa-world-ranking/men`

FIFA fields:

- `fifa_rank`: official FIFA position.
- `fifa_points`: official FIFA/Coca-Cola points.
- `fifa_team_name`: team name from FIFA.
- `fifa_last_updated`: ranking date or timestamp when available.
- `fifa_source_url`: source URL.

Internal fields remain separate:

- `power_rating`
- `ranking_score`
- `adjusted_power_rating`
- `reliability_score`

FIFA points are not Elo. Internal ratings are not FIFA rankings.

Manual workflow:

```bash
python scripts/build_fifa_ranking_template.py
```

Fill:

- `data/external/fifa/fifa_mens_ranking_manual.csv`

with official FIFA/Coca-Cola Men's World Ranking data, then run:

```bash
python scripts/update_fifa_ranking.py
python scripts/merge_fifa_rankings.py
```

Outputs:

- `data/external/fifa/fifa_mens_ranking_latest.csv`
- `data/processed/ratings/team_model_ratings_with_fifa.csv`

The updater tries the manual CSV first. If it is missing or empty, it attempts a best-effort read from the official FIFA page. If the FIFA website changes or cannot be reached, the command exits clearly without inventing data. The manual CSV is the controlled production path.

When `team_model_ratings_with_fifa.csv` exists, `/rankings/model` and the Streamlit Rankings page include FIFA fields such as `fifa_rank`, `fifa_points`, `fifa_team_name`, and `fifa_match_status`.

## Model Ratings v2 With FIFA Weight

Model ratings v2 create a new internal score that combines current official FIFA/Coca-Cola points with the existing internal historical rating stack. This version is intentionally FIFA-heavy because the 2026 product should reflect current national-team strength more than historical World Cup prestige alone.

Formula:

- `fifa_current_strength_score`: min-max scaled `fifa_points`, 0-100.
- `historical_strength_score`: min-max scaled `ranking_score` when available, otherwise `adjusted_power_rating`.
- `reliability_score_normalized`: `reliability_score * 100`.

For teams matched to FIFA ranking data:

```text
model_score_v2 =
  0.90 * fifa_current_strength_score
  + 0.07 * historical_strength_score
  + 0.03 * reliability_score_normalized
```

For teams without a FIFA match:

```text
model_score_v2 = historical_strength_score * 0.70
```

The fallback is lower because a model aimed at 2026 should penalize missing current FIFA ranking coverage. This is an internal WC2026 Analytics Pro metric. It is not an official FIFA ranking, and `fifa_points` are not Elo.

Build v2 ratings:

```bash
python scripts/build_team_model_ratings_v2.py
```

Output:

- `data/processed/ratings/team_model_ratings_v2.csv`

When this file exists, `/rankings/model` and the Streamlit Rankings page prefer `model_score_v2` while still allowing `ranking_score` comparison.

## Deploy MVP Preparation

The project includes deployment preparation files for running backend and frontend as separate services:

- `Dockerfile.backend`
- `Dockerfile.frontend`
- `docker-compose.yml`
- `scripts/check_deploy_ready.py`
- `scripts/run_backend.py`
- `scripts/run_frontend.py`
- `docs/deployment.md`

Check deployment readiness:

```bash
python scripts/check_deploy_ready.py
```

Run locally:

```bash
uvicorn backend.api.main:app --reload
streamlit run frontend/streamlit_app/app.py
```

Run with Docker Compose:

```bash
docker compose up --build
```

The frontend reads `API_BASE_URL` from the environment and falls back to `http://127.0.0.1:8000` for local development. See `docs/deployment.md` for platform-neutral deployment notes.

## Tests

Run the test suite:

```bash
python -m pytest
```

## Simulaciones grandes y GPU local

El simulador oficial del Mundial 2026 puede ejecutar Monte Carlo por batches para no guardar miles de torneos completos en memoria. El limite local actual para `POST /simulate/world-cup-2026/official` es:

- `n_tournaments`: hasta 50,000
- `n_match_simulations`: hasta 100,000
- `batch_size`: default 500

FastAPI corre en tu PC. Python usa CPU por defecto. La RTX/CUDA solo se usa si hay CuPy o PyTorch CUDA instalado; si no existe GPU compatible, el sistema cae a CPU NumPy sin romper.

Endpoint de runtime:

```bash
curl http://127.0.0.1:8000/system/runtime
```

Revisar GPU local:

```bash
nvidia-smi
```

Benchmark de marcadores Poisson:

```bash
python scripts/benchmark_gpu_poisson.py --n-matches 72 --n-simulations 100000 --backend auto
python scripts/benchmark_gpu_poisson.py --n-matches 72 --n-simulations 10000 --backend cpu
python scripts/benchmark_gpu_poisson.py --n-matches 72 --n-simulations 10000 --backend gpu
```

Benchmark del Mundial oficial:

```bash
python scripts/benchmark_official_wc2026.py --n-tournaments 10000 --backend auto
python scripts/profile_official_simulation.py --n-tournaments 10000
```

Para activar GPU con CuPy en Windows/CUDA compatible, instalar manualmente:

```bash
pip install cupy-cuda12x
```

No es obligatorio: el codigo sigue funcionando sin CuPy/Torch CUDA.

## Beta DraftAnalytica con dominio fijo

Dominio beta:

```text
https://wc2026.draftanalytica.com
```

API publica:

```text
https://api-wc2026.draftanalytica.com
```

Config frontend:

```text
frontend/react_app/.env.local
NEXT_PUBLIC_API_BASE_URL=https://api-wc2026.draftanalytica.com
```

Config backend:

```text
CORS_ALLOWED_ORIGINS=https://wc2026.draftanalytica.com,http://localhost:3000,http://127.0.0.1:3000
CORS_ORIGINS=https://wc2026.draftanalytica.com,http://localhost:3000,http://127.0.0.1:3000
BETA_AUTH_ENABLED=true
JWT_EXPIRE_MINUTES=1440
```

No sobrescribir `JWT_SECRET_KEY`. Despues de cambiar `.env.local`, reiniciar `npm run dev`.

Guia completa:

```text
docs/DRAFTANALYTICA_BETA_DEPLOYMENT.md
```

Check rapido:

```powershell
.\scripts\dev\check_beta_domain_health.ps1
```

## Current Scope

Included in this phase:

- Portable repository structure.
- Central paths and configuration.
- Historical CSV loader.
- Raw dataset presence validation.
- Basic reusable text/name cleaning.
- CSV ingestion from an external folder.
- Initial processed-table builder.
- Lightweight raw-data profiling.
- Automatic data dictionary generation.
- Initial canonical dimension and fact tables.
- Historical team feature generation from canonical tables.
- Internal team ratings based on historical team features.
- Explicit competition scope filtering for men's, women's, or all tournaments.
- Team lineage and model-ready rating calibration.
- Baseline Poisson goal model for individual match probabilities.
- Backtesting for the baseline Poisson model.
- Backtesting diagnostics and naive ranking-score baseline comparison.
- Monte Carlo simulation for individual matches.
- Batch simulation for individual-match scenario fixture files.
- Generic 8-team sample tournament simulation core.
- Sample 48-team World Cup 2026 format engine.
- World Cup 2026 format engine validation and scenario quality checks.
- Scenario quality inspection against model-ready ratings.
- Minimal FastAPI backend for health checks, rankings, single-match prediction, match simulation, and sample World Cup 2026 simulation.
- Streamlit UI premium foundation that consumes the FastAPI backend.
- Report export foundation for CSV, Excel, and JSON outputs.
- Mock product access tiers for Free, Basic, Pro, and Admin.
- Deployment MVP preparation for separate FastAPI and Streamlit services.
- FIFA Ranking Integration as a separate external official data source.
- FIFA-heavy `model_score_v2` and `fifa_weighted_v2` as the default forecast model version.
- Official WC2026 groups A-L as local external data.
- Internal historical Elo ratings from `matches.csv`.
- Professional `ensemble_v3` ratings and Poisson simulation profile.
- Official WC2026 simulator endpoint with group-stage, best third-place, Round of 32 and knockout summary.
- Official WC2026 full-flow simulator with 72 generated group matches, group standings, best third-place ranking, configurable bracket slots, one-tournament breakdown and Monte Carlo probabilities.
- React/Next.js premium frontend in `frontend/react_app`, with official simulator tabs for group matches, standings, best thirds, bracket, final and downloads.
- High-performance official Monte Carlo batching for 10,000+ tournaments, CPU vectorized Poisson helpers, optional GPU Poisson helpers and `/system/runtime`.
- Custom World Cup 2026 Scenario Builder for upload, validation, simulation and exports.
- Expanded Streamlit product pages for dashboard, team intelligence, match center, reports, methodology and access.
- Advanced analytics layer for team tiers, dark horses, favorite risk, group difficulty, manual scenario adjustments and analytical value comparison.
- Minimal pytest coverage.

Explicitly out of scope for this phase:

- Advanced predictive models beyond the current Poisson baseline.
- Official FIFA match dates, venue schedule, kickoff times, or fixture calendar.
- Hardcoded official FIFA bracket logic beyond the configurable local bracket approximation.
- React production hardening, auth and hosted deployment.
- Real authentication or user management.
- Production BI dashboards and premium commercial workflows.
- Payment integrations.
- Mercado Pago, Stripe, or real billing.
- PDF exports and email delivery.
- External official power ratings beyond the separate FIFA ranking fields already integrated.
- Notebooks.
## Phase 27 — Data Robustness Layer

Esta fase agrega visibilidad real de datos, enriquecimientos opcionales y reportes PDF sin cambiar el motor publico FIFA-dominante.

### Enriquecimiento opcional

`ensemble_v3` conserva la formula publica:

- `0.95 * fifa_component`
- `0.05 * supporting_data_component`

xG reciente y valor de mercado son diagnosticos y soporte opcional dentro del 5%. No reemplazan Ranking FIFA ni Elo, y no se inventan datos cuando no hay proveedor disponible.

Comandos:

```powershell
python scripts/ingest_recent_xg_and_market_values.py --dry-run
python scripts/rebuild_enrichment_and_validate.py
python scripts/build_team_model_ratings_v3.py
```

### Actualizaciones live API-Football

La integracion live queda preparada con dry-run, presupuesto de requests y sin claves hardcodeadas.

```powershell
python scripts/update_worldcup_live_data.py --dry-run --max-requests 5
```

Variables:

```env
API_FOOTBALL_KEY=
API_FOOTBALL_BASE_URL=https://v3.football.api-sports.io
```

### Explorador de datos

FastAPI expone tablas mediante lista blanca:

- `GET /data/catalog`
- `GET /data/table/{table_name}`
- `GET /data/table/{table_name}/schema`
- `GET /data/team/{team}/profile`
- `GET /data/team/{team}/matches`
- `GET /data/team/{team}/goals`
- `GET /data/team/{team}/players`
- `GET /data/team/{team}/model-features`

React incluye:

- `/data-explorer`
- `/players`
- `/matches`
- `/goals`
- `/model-features`

### Reportes PDF beta

Endpoints:

- `GET /reports/team/{team}/pdf`
- `GET /reports/matchup/pdf?home=France&away=Brazil`
- `GET /reports/tournament-summary/pdf`
- `GET /reports/group/{group}/pdf`

Los PDFs son compactos y fundacionales. El PDF editorial avanzado queda pendiente.
