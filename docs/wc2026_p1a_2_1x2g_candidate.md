# WC2026 P1A.2 — candidato 1X2G

**Estado final:** `SHADOW_ONLY`. Producción continúa con v4.1 para 1X2 y Poisson v3.1 para scorelines.

## Qué se intentó mejorar

P1A.2 buscó un contrato coherente `1X2G`: mantener v4.1 como señal estable de resultado y sustituir los lambdas heurísticos v3.1 por un modelo de goles entrenado. El candidato combina 1X2 mediante un peso validado y usa una única matriz de scorelines calibrada para expected goals, marcadores y probabilidades derivadas.

No se integró data externa ni se modificaron los artefactos P1A/P0 existentes.

## Modelos entrenados

1. `poisson_independent_v1`: reproducción del baseline P1A.
2. `poisson_regularized_v2`: L2 más fuerte, shrinkage 8% y clipping λ `[0.20, 4.00]`.
3. `poisson_calibrated_v3`: regularized v2 + scale global 0.95 y ajuste low-score 1.10, seleccionados en validation.
4. `dixon_coles_v1`: regularized v2 + scale 0.95 y rho -0.05 para las cuatro celdas clásicas de baja anotación.

El mejor modelo por scoreline Log Loss en validation fue `poisson_calibrated_v3`.

## Qué ganó y qué perdió el modelo de goles

| Modelo | Split | Goal LL | Scoreline LL | RMSE | MAE | 1X2 LL | Brier | ECE | Totals cal. | λ max |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Independent v1 | Test | -2.8915 | 2.9280 | 1.2924 | 0.9753 | 0.8776 | 0.5157 | 0.0159 | 0.0766 | 7.39 |
| Calibrated v3 | Test | -2.8832 | 2.9149 | 1.2840 | 0.9573 | 0.8797 | 0.5173 | 0.0130 | 0.0450 | 4.00 |
| Dixon–Coles v1 | Test | -2.8832 | 2.9168 | 1.2841 | 0.9597 | 0.8779 | 0.5161 | 0.0151 | 0.0476 | 4.00 |

Calibrated v3 mejora scoreline likelihood, RMSE, MAE, totals calibration y control de extremos. Su 1X2 aislado pierde algo de Log Loss/Brier contra independent v1 y sigue sin predecir empates como argmax de forma útil.

Contra Poisson v3.1 en test común (N=7,304), calibrated v3 obtiene Goal LL -2.8331 vs -3.0471 y RMSE 1.2398 vs 1.3670. Esta comparación favorece claramente al candidato, pero v3.1 no dispone de snapshots históricos point-in-time.

## Candidato 1X2G

Validation eligió:

`final_1x2 = 0.4 × v4.1 + 0.6 × poisson_calibrated_v3`

| Modelo | Test Log Loss | Brier | ECE | Accuracy | Balanced | Draw F1 |
|---|---:|---:|---:|---:|---:|---:|
| v4.1 producción | 0.8806 | 0.5169 | 0.0196 | 0.5905 | 0.5202 | 0.2271 |
| 1X2G blend | 0.8715 | 0.5124 | 0.0199 | 0.6011 | 0.5004 | 0.0196 |
| Goal model only | 0.8797 | 0.5173 | 0.0130 | 0.5958 | 0.4882 | 0.0021 |

El blend mejora Log Loss, Brier, ECE dentro del límite relativo y accuracy. Sin embargo, destruye la capacidad de elegir empates: Draw F1 cae 0.2075. Por regla explícita, no puede promocionarse.

## Promotion decision

`SHADOW_ONLY`

- PASS: test Log Loss no empeora.
- PASS: test Brier no empeora.
- PASS: ECE queda dentro de +10% relativo.
- FAIL: Draw F1 cae de forma material.
- PASS: lambdas `[0.20, 4.00]` y matrices normalizadas.
- PASS: goles mejoran fuertemente frente a Poisson v3.1.

Se recomienda promocionar primero la capa de scorelines, pero solo después de acumular shadow predictions reales y construir un benchmark temporal limpio. No se habilita canary ni default.

## Integración segura

La implementación usa la opción C: **shadow only**.

- `ENABLE_GOAL_MODEL_SHADOW=true`: calcula observaciones internas para predicciones pre-match y las envía al logger. No modifica el payload público.
- `ENABLE_EXPERIMENTAL_1X2G=false`: documenta que la selección experimental pública está desactivada.
- Aunque se cambie el segundo flag a true, el endpoint público todavía rechaza `draft_analytica_1x2g_v1_candidate`; esto es intencional por `SHADOW_ONLY`.
- La ruta interna `predict_match_distribution_p1a2_shadow(..., internal_authorized=True)` existe para backtesting/ingeniería.
- Si faltan artefactos, la ruta interna con fallback devuelve v4.1 + Poisson v3.1 y reporta `fallback_used=true` y warning.

No se modificó el frontend. Ningún usuario normal, beta, pro o admin puede seleccionarlo todavía.

## Cómo probarlo internamente

Backtest servido de muestra:

```powershell
.\.venv\Scripts\python.exe scripts\v4\backtest_p1a_2_1x2g_served.py --sample-size 300
```

Backtest completo:

```powershell
.\.venv\Scripts\python.exe scripts\v4\backtest_p1a_2_1x2g_served.py --full
```

El script llama la ruta interna del mismo `prediction_pipeline` y produce un `MatchDistribution`; no replica la inferencia en una ruta paralela.

## Por qué no reemplaza producción

El objetivo no es maximizar accuracy sacrificando comportamiento de clase. La caída de Draw F1 revela que el blend se vuelve casi binario home/away. Además, el benchmark de goles contra v3.1 es leakage-prone y aún no existen shadow outcomes reales. Mantener v4.1/v3.1 protege calibración, contrato y experiencia pública.

## Qué falta para hacerlo default

- Ajuste explícito de empates sin perder Log Loss/Brier/ECE.
- Shadow predictions congeladas antes del kickoff y evaluación posterior.
- Benchmark point-in-time contra scorelines de producción.
- Intervalos/bootstrap por era, confederación y coverage tier.
- Gate de estabilidad de segmentos, especialmente major tournaments y partidos parejos.
- Canary controlado antes de cualquier default.

## Data externa necesaria después

Sin integrarla aún, la siguiente fase se beneficiaría de xG/xGA y shots/SOT 48/48, fixtures con kickoff/venue, rosters efectivos, player minutes/club strength, injuries/suspensions, lineups y odds opening/closing para benchmark.

