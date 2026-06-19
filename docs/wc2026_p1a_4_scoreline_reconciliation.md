# WC2026 P1A.4 — reconciliación de scorelines con v4.1

## Decisión

`goal_model_p1a_2_reconciled_v1` alcanza `CANARY_USER_OPTION`, pero permanece desactivado por defecto.

Producción pública continúa sin cambios:

- 1X2: `v4_1_weighted_softmax_elo_form`;
- scorelines: `ensemble_v3_1` (Poisson v3.1);
- `ENABLE_RECONCILED_GOAL_MODEL=false`;
- sin selector ni exposición en frontend público.

El candidato sólo puede invocarse mediante la entrada interna, con el flag habilitado y autorización explícita. Un fallo de artefactos o inferencia vuelve al pipeline canónico.

## Por qué no se reemplaza v4.1

P1A.2 mostró que el modelo de goles mejora lambdas y marcadores, pero no es una autoridad 1X2 adecuada: el blend 60% goal model redujo Draw F1 de 0.2271 a 0.0196 en test. P1A.3 sólo recuperó empates dando 95% del peso a v4.1.

P1A.4 elimina ese conflicto. v4.1 conserva toda la autoridad sobre `home/draw/away`; el modelo `poisson_calibrated_v3` sólo decide qué marcadores son relativamente más probables condicionado al resultado.

## Reconciliación por buckets

La matriz del goal model se divide en tres regiones:

- `home`: celdas donde goles local > goles visitante;
- `draw`: diagonal de la matriz;
- `away`: celdas donde goles local < goles visitante.

Para cada región se calcula su masa original y se multiplica cada celda por:

```text
target_v4_1_bucket / source_goal_model_bucket
```

Esto conserva exactamente las razones relativas dentro de cada bucket. Después se valida que la matriz sume 1 y que sus tres masas coincidan con el target normalizado de v4.1 dentro de `1e-10`.

Si un bucket tiene masa menor o igual a `1e-15`, el target se distribuye uniformemente entre las celdas de ese bucket. El fallback evita división por cero y está cubierto por pruebas.

El serving v4.1 histórico redondea ocasionalmente sus probabilidades a cuatro decimales, por lo que pueden sumar 0.9999 o 1.0001. `MatchDistribution` conserva exactamente esos valores servidos; únicamente la matriz usa su normalización interna para poder sumar 1.

## Evaluación offline

La comparación usa los partidos comunes entre v4.1, P1A.2 y la referencia Poisson v3.1: 6,848 en validation y 7,304 en test.

| Variante | Split | 1X2 LL | Brier | ECE | Draw F1 | Goal LL | Goal RMSE | Goal MAE | Top-1 | Top-3 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| v4.1 + Poisson v3.1 | validation | 0.916570 | 0.539494 | 0.026773 | 0.263836 | -3.057586 | 1.341388 | 0.997548 | 0.115654 | 0.323598 |
| v4.1 + reconciled P1A.2 | validation | 0.916570 | 0.539494 | 0.026773 | 0.263836 | -2.852581 | 1.210008 | 0.908976 | 0.135368 | 0.363756 |
| v4.1 + Poisson v3.1 | test | 0.877476 | 0.516819 | 0.019575 | 0.229378 | -3.069929 | 1.366990 | 1.002808 | 0.122262 | 0.341457 |
| v4.1 + reconciled P1A.2 | test | 0.877476 | 0.516819 | 0.019575 | 0.229378 | -2.867815 | 1.229128 | 0.922424 | 0.137048 | 0.371577 |

El error máximo de igualdad 1X2 fue `4.44e-16`; el error máximo de suma de matriz también fue `4.44e-16`. Las lambdas permanecieron dentro del rango entrenado `[0.2, 4.0]`.

La distribución de 0-0, 1-1, 2-1, 1-0 y 0-1, los bins de goles totales y los checks de extremos están en [scoreline_reconciliation_comparison.md](../reports/p1a_4/scoreline_reconciliation_comparison.md) y sus CSV asociados.

## Qué mejora y qué riesgo permanece

En test, el candidato mejora simultáneamente Goal LL, RMSE, MAE, top-1 y top-3 respecto a Poisson v3.1, sin alterar 1X2 ni Draw F1.

La calibración agregada de goles totales mejora en validation (MAE de bins 0.1224 a 0.0724), pero empeora en test (0.0886 a 0.1201). Además, la referencia Poisson v3.1 disponible es un snapshot actual y no un artefacto point-in-time completo. Estos dos riesgos impiden recomendar default.

El backtest servido de 64 partidos confirmó diferencia 1X2 igual a cero, matrices normalizadas y cero fallbacks. Es una prueba de integración, no el backtest robusto ni la revisión manual requeridos para `DEFAULT_SCORELINE_READY`.

## Promotion gates

El candidato pasa:

- igualdad 1X2 y draw contra v4.1 en validation y test;
- normalización de matrices;
- límites de lambdas;
- mejora de Goal LL/RMSE;
- mejora top-k en validation y test.

No pasa la mejora de calibración de goles totales en ambos splits. La mejora top-k permite `CANARY_USER_OPTION`; `default_scoreline_ready=false` permanece forzado. La decisión completa está en [promotion_decision_scoreline_reconciliation.md](../reports/p1a_4/promotion_decision_scoreline_reconciliation.md).

## Uso interno

```powershell
$env:ENABLE_RECONCILED_GOAL_MODEL='true'
```

La llamada debe usar `predict_match_distribution_p1a4_reconciled(..., internal_authorized=True)`. El flag por sí solo no autoriza el candidato y la función no está conectada a endpoints públicos.

## Reproducción

```powershell
.\.venv\Scripts\python.exe scripts\v4\evaluate_p1a_4_scoreline_reconciliation.py --dry-run
.\.venv\Scripts\python.exe scripts\v4\evaluate_p1a_4_scoreline_reconciliation.py
.\.venv\Scripts\python.exe -m pytest tests\test_p1a_4_scoreline_reconciliation.py -q
```
