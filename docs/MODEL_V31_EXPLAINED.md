# Modelo v3.1 explicado

Generado: 2026-06-06 15:52:01 UTC

## Que es v3.1

v3.1 es una capa conservadora sobre v3. No reemplaza la base FIFA/historica; la
mezcla con senales avanzadas cuando hay cobertura confiable de xG y mercado.

## Pesos seleccionados existentes

```json
{
  "base_v3_weight": 0.78,
  "xg_weight": 0.14,
  "market_weight": 0.08
}
```

Lectura: el score v3 conserva el peso principal. xG y mercado solo ajustan de
forma limitada. La auditoria documental no cambia esta configuracion.

## Formula

```text
advanced_signal =
  weighted_average(recent_xg_score, market_value_score)

model_score_v31 =
  base_v3_weight * model_score_v3
+ xg_weight * recent_xg_score
+ market_weight * market_value_score
```

Si falta xG o mercado, el promedio avanzado usa las senales disponibles. Si el
equipo no tiene cobertura avanzada, el resultado cae a:

```text
model_score_v31 = model_score_v3
status = fallback_v3_no_advanced_coverage
```

## Estados de cobertura

- `v31_xg_market_enriched`: tiene xG y mercado.
- `v31_xg_enriched_missing_market`: tiene xG pero no mercado.
- `v31_market_enriched_missing_xg`: tiene mercado pero no xG.
- `fallback_v3_no_advanced_coverage`: conserva v3.

## Evidencia diagnostica existente

Metricas actuales guardadas en configuracion:

```json
{
  "accuracy": 0.526442,
  "log_loss": 1.01934,
  "brier_score": 0.602482,
  "calibration_error": 0.053964
}
```

Backtest v3 vs v3.1:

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

El archivo de seleccion indica que una busqueda diagnostica encontro candidatos
alternativos, pero la decision fue no cambiar produccion por riesgo de leakage
temporal en ratings estaticos.

## Que significa "modelo recomendado"

En la app, el frontend usa `ensemble_v3_1` como default de experiencia premium.
El backend conserva v3 como default interno cuando el cliente no especifica
modelo. Por eso la recomendacion operativa es: usar v3.1 para prediccion WC2026
actual con disclaimer probabilistico, no afirmar que sea una verdad garantizada.

## Limitaciones

- La cobertura xG/mercado no es uniforme.
- Las metricas historicas con snapshots actuales no son leakage-free.
- No ajusta por lesion, suspension, convocatoria final, clima ni XI confirmado.
- No debe recalibrarse ni reponderarse sin validacion temporal segura.
