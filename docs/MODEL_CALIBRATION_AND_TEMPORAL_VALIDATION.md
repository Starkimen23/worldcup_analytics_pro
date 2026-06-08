# MODEL CALIBRATION AND TEMPORAL VALIDATION

## 1. Como se validaba temporalmente antes

Antes habia diagnostics por cortes de evaluacion, no validacion temporal estricta. `backtest_model_v31.py` corria una evaluacion global sin split. `audit_model_scientific.py` generaba cortes por year/test era y leave-one-tournament-out, pero no reconstruia features as-of.

## 2. Cuantos splits habia

- Global sin split: 1.
- Year-cutoff static diagnostics: 5.
- Recent-era static diagnostics: 4.
- Leave-one-tournament-out static diagnostics: 30.
- Expanding/rolling real antes: 0.
- Random split: 0.
- Nota de alcance: esos diagnostics previos usan la tabla procesada sin scope estricto, que contiene Men's y Women's World Cup. La nueva validacion estricta se limita a Men's World Cup por el objetivo WC2026.

## 3. Nueva validacion temporal implementada

- Expanding window: 6 splits, test 2002-2022.
- Recent-era windows: 3 splits.
- Strict leave-one-tournament-out desde 1998: 7 splits.

Los calibradores se entrenan solo en train y se evaluan en test. La limitacion pendiente es que las probabilidades base v3.1 siguen viniendo de ratings/xG/market snapshots actuales.

## 4. v3.1 por segmento

- both_teams_have_xg: n=555, log_loss=0.989434, brier=0.588568.
- one_team_has_xg: n=332, log_loss=1.004067, brier=0.601054.
- no_team_has_xg: n=77, log_loss=0.998061, brier=0.600408.
- both_teams_have_market: n=745, log_loss=0.962393, brier=0.571814.
- one_team_has_market: n=202, log_loss=1.1268, brier=0.682363.
- both_teams_have_xg_and_market: n=512, log_loss=0.984512, brier=0.586063.
- pure_fallback_v3: n=12, log_loss=0.738126, brier=0.41591.

## 5. El segmento con xG mejora Log Loss/Brier

Respuesta: si, direccionalmente. `both_teams_have_xg` tiene log_loss=0.989434 y brier=0.588568 contra `no_team_has_xg` con log_loss=0.998061 y brier=0.600408. No se recomienda convertir esto en claim universal porque xG es coverage parcial y las features base aun son snapshots.

## 6. El fallback arrastra metricas generales

Respuesta: no hay evidencia suficiente de que arrastre el promedio. `pure_fallback_v3` tiene n=12, log_loss=0.738126 y brier=0.41591. El n es demasiado bajo para una conclusion fuerte; el riesgo principal es cobertura/comunicacion, no performance probada.

## 7. Optimismo/pesimismo

Ver `model_bias_calibration_report.md`. El modelo debe vigilar favoritos, empates y concentracion de probabilidad.

## 8. Subestima empates

El modelo casi nunca predice empate como clase ganadora, aunque asigna probabilidad de empate. Esto es normal en 1X2 con argmax, pero comercialmente hay que explicar que "favorito" no significa baja probabilidad de empate.

## 9. Sobreestima favoritos

Heavy favorites: n=422, avg_max_prob=0.665127, accuracy=0.592417, upset_rate=0.262537. Hay sobreconfianza como prediccion exacta 1X2 cuando avg_max_prob supera accuracy; esto se explica parcialmente por empates y upsets.

## 10. Conviene recalibrar

No para produccion aun. Ningun calibrador supero las reglas robustas contra v3.1 actual; la config mantiene `production_change_recommended=false`.

## 11. Conviene entrenar desde cero

No ahora. Los candidatos desde cero no son robustamente superiores y algunos usan features snapshot con leakage risk.

## 12. Modelo recomendado para produccion ahora

Mantener v3.1 actual con claims conservadores y cobertura visible.

## 13. Modelo candidato

Modelo candidato shadow: ninguno. Si no hay candidato, mantener solo monitoreo y rolling-feature work.

## 14. Claims comerciales seguros

- Probabilidades probabilisticas, no certezas.
- Usa ranking/historial y senales xG/market cuando hay cobertura.
- La cobertura avanzada es parcial.
- No es consejo de apuestas ni garantia.
- Los reportes deben mostrar limitaciones de datos por equipo.
