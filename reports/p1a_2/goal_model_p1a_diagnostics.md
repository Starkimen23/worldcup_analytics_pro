# P1A.2 — diagnóstico de `goal_model_p1a`

## Resumen

`goal_model_p1a_independent_poisson_v1` fue un baseline entrenado útil y temporalmente defendible, pero no era un candidato de serving completo. Su mejora frente a Poisson v3.1 justificó P1A.2; no justificaba por sí sola reemplazar producción.

## Cómo se entrenó

- Split: train `<2010`, validation `2010–2017`, test `>=2018`.
- Dos regresiones Poisson independientes, una para goles home y otra para away.
- Ajuste IRLS/Newton con L2=0.08, máximo 60 iteraciones.
- Standardization aprendida exclusivamente sobre train.
- Features: `elo_home_pre`, `elo_away_pre`, `elo_diff`, ataque home/away, defensa home/away, `rest_diff`, `neutral`, `competition_weight`, friendly, qualifier y major tournament.
- No usa market, xG snapshot, lineups, lesiones ni datos posteriores al partido.

## Inferencia y distribución

- Los predictores lineales se transforman con link exponencial.
- Antes de `exp`, el predictor se recorta a `[-3, 2]`, equivalente a lambdas aproximadas `[0.05, 7.39]`.
- La matriz independiente usa goles 0–10 y se renormaliza a masa 1.
- El 1X2 se deriva sumando triángulo inferior, diagonal y triángulo superior.
- Expected goals originales son las lambdas Poisson; no había calibración posterior.

## Contexto modelado

- Neutralidad elimina/activa la señal aprendida de sede.
- Competición entra como peso numérico y flags de friendly/qualifier/major.
- Descanso entra como diferencia de `log1p(days)`.
- Elo usa valores prepartido y home advantage ya contenido en `elo_diff` cuando aplica.
- Ataque/defensa son promedios de GF/GA de los 10 partidos previos.

## Métricas P1A

| Split | N | Goal LL/match | RMSE | MAE | Log Loss 1X2 | Brier | ECE | Draw F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Validation | 7,709 | -2.9147 | 1.3303 | 0.9713 | 0.9049 | 0.5336 | 0.0143 | 0.0000 |
| Test | 8,124 | -2.8915 | 1.2954 | 0.9768 | 0.8776 | 0.5157 | 0.0159 | 0.0000 |

En el subconjunto común con Poisson v3.1 mejoró Goal LL, RMSE, MAE, Log Loss y Brier. El benchmark v3.1 usa ratings snapshot actuales, por lo que esa comparación no es un backtest ex ante limpio.

## Fortalezas

- Entrenamiento determinista, simple y auditable.
- Features estrictamente prepartido.
- Expected goals y matriz 1X2/scoreline coherentes dentro del supuesto Poisson independiente.
- Buen Log Loss/Brier derivados y ECE bajo.
- Artefacto JSON legible, sin dependencia pesada.

## Debilidades

- Draw F1 prácticamente cero: buen scoring probabilístico no implica buen argmax de empates.
- Lambdas máximas 7.39 son excesivas para serving general.
- Sin shrinkage explícito hacia media global.
- Sin calibración de totals ni marcadores bajos.
- Independencia de goles; no corrige correlación 0-0/1-0/0-1/1-1.
- Matriz truncada a 10 goles, aunque renormalizada.
- No existía loader/inferencia dentro de MatchDistribution.
- No existía fallback, feature flag ni separación pública/shadow.

## Riesgos de producción

- Equipos con historia corta pueden producir señales más inestables.
- Una lambda extrema distorsiona totals y scoreline top-k.
- Usar su 1X2 como sustituto directo elimina casi todos los empates como clase argmax.
- El benchmark favorable contra v3.1 puede sobreestimar la ventaja por leakage del baseline.
- Antes de P1A.2 no había garantía de paridad entre feature engineering de training y serving.

## Qué faltaba para ser candidato real

P1A.2 añadió regularización/shrinkage, clipping `[0.20, 4.00]`, calibración en validation, Dixon–Coles básico, low-score/totals/top-k diagnostics, loader de inferencia, MatchDistribution shadow, flags, fallback, promotion gates y backtest servido. El resultado sigue en `SHADOW_ONLY` porque el blend degrada fuertemente Draw F1.

