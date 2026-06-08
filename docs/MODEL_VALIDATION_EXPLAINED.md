# Validacion del modelo

Generado: 2026-06-06 15:52:01 UTC

## Backtest v3/v3.1 existente

```json
{
  "v3": {
    "evaluated_matches": 1248,
    "skipped_matches": 0,
    "accuracy": 0.5152,
    "log_loss": 1.024682,
    "brier_score": 0.606088,
    "calibration_error": 0.0491
  },
  "v31": {
    "evaluated_matches": 1248,
    "skipped_matches": 0,
    "accuracy": 0.5264,
    "log_loss": 1.01934,
    "brier_score": 0.602482,
    "calibration_error": 0.037001
  },
  "accepted": true,
  "acceptance_rule": "Accept v3.1 only when calibration_error <= v3 + 0.02 and log_loss <= v3 + 0.03."
}
```

Regla guardada: aceptar v3.1 si `calibration_error <= v3 + 0.02` y
`log_loss <= v3 + 0.03`.

## Comparacion de baselines

| model | total_matches | evaluated_matches | skipped_matches | accuracy | balanced_accuracy | log_loss | brier_score | rps | calibration_error | confusion_matrix_json | favorite_accuracy | draw_rate_predicted | draw_rate_actual |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| random | 1248 | 1248 | 0 | 0.334135 | 0.334966 | 1.098612 | 0.666667 | 0.16266 | 0.000801 | {"home_win": {"home_win": 223, "draw": 233, "away_win": 221}, "draw": {"home_win": 86, "draw": 81, "away_win": 86}, "away_win": {"home_win": 106, "draw": 99, "away_win": 113}} | 0.680402 | 0.330929 | 0.202724 |
| fifa_only | 1248 | 1248 | 0 | 0.516026 | 0.429923 | 1.015372 | 0.601544 | 0.146936 | 0.030077 | {"home_win": {"home_win": 441, "draw": 0, "away_win": 236}, "draw": {"home_win": 151, "draw": 0, "away_win": 102}, "away_win": {"home_win": 115, "draw": 0, "away_win": 203}} | 0.647236 | 0.0 | 0.202724 |
| elo_power_only | 1248 | 1248 | 0 | 0.575321 | 0.474696 | 0.956681 | 0.562066 | 0.134072 | 0.03757 | {"home_win": {"home_win": 500, "draw": 0, "away_win": 177}, "draw": {"home_win": 148, "draw": 0, "away_win": 105}, "away_win": {"home_win": 100, "draw": 0, "away_win": 218}} | 0.721608 | 0.0 | 0.202724 |
| market_value_only | 1248 | 1248 | 0 | 0.538462 | 0.444821 | 1.016752 | 0.600785 | 0.146941 | 0.062757 | {"home_win": {"home_win": 467, "draw": 0, "away_win": 210}, "draw": {"home_win": 141, "draw": 0, "away_win": 112}, "away_win": {"home_win": 113, "draw": 0, "away_win": 205}} | 0.675377 | 0.0 | 0.202724 |
| xg_only | 1248 | 1248 | 0 | 0.529647 | 0.436625 | 1.018214 | 0.60419 | 0.147986 | 0.048836 | {"home_win": {"home_win": 461, "draw": 0, "away_win": 216}, "draw": {"home_win": 150, "draw": 0, "away_win": 103}, "away_win": {"home_win": 118, "draw": 0, "away_win": 200}} | 0.664322 | 0.0 | 0.202724 |
| poisson_base | 1248 | 1248 | 0 | 0.536859 | 0.446885 | 0.99151 | 0.585488 | 0.141736 | 0.040702 | {"home_win": {"home_win": 460, "draw": 0, "away_win": 217}, "draw": {"home_win": 148, "draw": 1, "away_win": 104}, "away_win": {"home_win": 109, "draw": 0, "away_win": 209}} | 0.672362 | 0.000801 | 0.202724 |
| v3 | 1248 | 1248 | 0 | 0.515224 | 0.430542 | 1.024682 | 0.606088 | 0.148521 | 0.039238 | {"home_win": {"home_win": 438, "draw": 0, "away_win": 239}, "draw": {"home_win": 150, "draw": 0, "away_win": 103}, "away_win": {"home_win": 113, "draw": 0, "away_win": 205}} | 0.646231 | 0.0 | 0.202724 |
| v31 | 1248 | 1248 | 0 | 0.526442 | 0.44077 | 1.01934 | 0.602482 | 0.147443 | 0.053964 | {"home_win": {"home_win": 446, "draw": 0, "away_win": 231}, "draw": {"home_win": 149, "draw": 0, "away_win": 104}, "away_win": {"home_win": 107, "draw": 0, "away_win": 211}} | 0.660302 | 0.0 | 0.202724 |
| poisson_rating_v2 | 1248 | 1080 | 168 | 0.535185 | 0.445862 | 0.983645 | 0.579435 | 0.139976 | 0.035364 | {"home_win": {"home_win": 385, "draw": 0, "away_win": 184}, "draw": {"home_win": 131, "draw": 0, "away_win": 88}, "away_win": {"home_win": 99, "draw": 0, "away_win": 193}} | 0.671312 | 0.0 | 0.202778 |

## Definiciones de metricas

- Accuracy: clase 1X2 con mayor probabilidad coincide con resultado real.
- Log loss: penaliza con fuerza asignar poca probabilidad al resultado real.
- Brier score: suma de errores cuadraticos sobre home/draw/away.
- Calibration error: diferencia ponderada entre confianza y acierto por bucket.

## Alcance y leakage

Los reportes de auditoria indican que los backtests con ratings actuales,
FIFA actual, xG actual o mercado actual son diagnosticos retrospectivos, no
validacion temporal leakage-free. El reporte `temporal_validation_audit.md`
separa alcances y advierte que algunas corridas anteriores mezclaban torneos
masculinos/femeninos o snapshots actuales.

## Sobre numeros aparentemente distintos

El Brier `0.602482` del resumen v3.1 y el Brier `0.556321` de reportes de draw
o folds no deben compararse directamente si no comparten universo, folds,
segmentacion y forma de ponderacion. Cada metrica se interpreta dentro del
reporte que la produjo.

## Claims permitidos

- "Modelo probabilistico para estimar resultados."
- "v3.1 conserva v3 y agrega senales xG/mercado cuando hay cobertura."
- "Los backtests actuales son evidencia diagnostica con riesgo temporal."
- "La app comunica probabilidades, no garantias."

## Claims prohibidos

- "Predice con certeza."
- "Backtest historico libre de leakage" sin validacion rolling/as-of.
- "Convocatorias oficiales 2026" para datos StatsBomb historicos.
- "Pesos optimos de produccion" basados solo en busquedas estaticas.

## Requisitos para v4

- Features rolling por fecha.
- Snapshots FIFA historicos.
- Valores de mercado as-of torneo.
- xG filtrado por fecha disponible.
- Splits temporales por torneo/ano y validacion externa.
- Calibracion promocionada solo con gates robustos y monitoreo.
