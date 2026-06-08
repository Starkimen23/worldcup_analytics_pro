# Poisson y matriz de marcador

## Objetivo

Transformar ratings de equipo y features historicas en goles esperados,
probabilidades de marcador y probabilidades 1X2.

## Inputs

- Rating por equipo: `model_score_v31`, `model_score_v3`, `model_score_v2`,
  `ranking_score` o `adjusted_power_rating`.
- `avg_goals_for` y `avg_goals_against`.
- Parametros por version desde `backend/services/model_service.py`.

## Parametros ensemble

```text
baseline_goals = 1.28
attack_weight = 0.35
defense_weight = 0.25
rating_weight = 1.05
min_expected_goals = 0.25
max_expected_goals = 3.25
min_rating_adjustment = 0.62
max_rating_adjustment = 1.38
```

## Lambdas

```text
global_average = mean(avg_goals_for)
attack_factor_a = avg_goals_for_a / global_average
defense_factor_b = avg_goals_against_b / global_average
rating_difference = rating_a - rating_b
rating_adjustment_a = clip(1 + (rating_difference / 100) * rating_weight)

lambda_a =
  baseline_goals
* attack_factor_a ^ attack_weight
* defense_factor_b ^ defense_weight
* rating_adjustment_a
* home_advantage_factor
```

`lambda_b` se calcula de forma simetrica. Ambos lambdas se acotan para evitar
extremos no realistas.

## Matriz de marcador

Para goles 0..`max_goals`:

```text
P(score i-j) = Poisson(lambda_a, i) * Poisson(lambda_b, j)
```

Luego:

```text
P(team_a_win) = sum P(i-j) where i > j
P(draw)       = sum P(i-j) where i = j
P(team_b_win) = sum P(i-j) where i < j
```

La implementacion normaliza la masa truncada de la matriz para que 1X2 sume 1.
El cache rapido tambien normaliza matrices de scoreline.

## Por que el scoreline mas probable puede ser empate

Un marcador individual como 1-1 puede ser el scoreline mas probable, pero la
clase "gana A" suma muchos marcadores posibles. Por eso el top scoreline puede
ser empate aunque el mayor bloque 1X2 sea victoria de un equipo.

## Validaciones

`score_matrix_validation.csv` revisa suma de matrices, colas truncadas y
estabilidad numerica. Los lambdas estan capados a 3.25, asi que la cola por
encima de `max_goals=10` suele ser pequena, pero se documenta y normaliza.

## Limitaciones

- Supone independencia de goles entre equipos.
- No incluye tiempo real, lesiones, XI confirmado, clima ni sede exacta.
- No aplica Dixon-Coles en produccion; los candidatos de draw/low-score no
  pasaron gates robustos.
