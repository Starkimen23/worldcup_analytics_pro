# P1A — comparación del modelo 1X2 v4.2

Todos los candidatos usan exactamente los mismos partidos y split temporal: train `<2010`, validation `2010–2017`, test `>=2018`. El baseline es una reestimación compatible con las nueve features de v4.1 sobre el nuevo store común; no se usan market values actuales.

## Ablation acumulativa

| Modelo | Split | N | Accuracy | Balanced acc. | Log loss | Brier | RPS | ECE | Draw F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline_v4_1_features | validation | 7709 | 0.5722 | 0.5139 | 0.9164 | 0.5396 | 0.5048 | 0.0337 | 0.2701 |
| baseline_v4_1_features | test | 8124 | 0.5902 | 0.5208 | 0.8827 | 0.5189 | 0.4888 | 0.0311 | 0.2269 |
| plus_decay_form | validation | 7709 | 0.5723 | 0.5140 | 0.9144 | 0.5383 | 0.5036 | 0.0330 | 0.2749 |
| plus_decay_form | test | 8124 | 0.5891 | 0.5199 | 0.8816 | 0.5182 | 0.4881 | 0.0339 | 0.2266 |
| plus_attack_defense | validation | 7709 | 0.5610 | 0.5168 | 0.9160 | 0.5403 | 0.5017 | 0.0478 | 0.3303 |
| plus_attack_defense | test | 8124 | 0.5774 | 0.5227 | 0.8850 | 0.5210 | 0.4870 | 0.0367 | 0.2915 |
| plus_opponent_adjusted | validation | 7709 | 0.5604 | 0.5160 | 0.9160 | 0.5401 | 0.5013 | 0.0454 | 0.3268 |
| plus_opponent_adjusted | test | 8124 | 0.5768 | 0.5214 | 0.8842 | 0.5205 | 0.4863 | 0.0393 | 0.2861 |
| plus_fifa_asof | validation | 7709 | 0.5553 | 0.5171 | 0.9206 | 0.5431 | 0.5025 | 0.0509 | 0.3383 |
| plus_fifa_asof | test | 8124 | 0.5753 | 0.5266 | 0.8855 | 0.5216 | 0.4859 | 0.0441 | 0.3128 |
| plus_xg_asof | validation | 7709 | 0.5560 | 0.5179 | 0.9200 | 0.5429 | 0.5022 | 0.0516 | 0.3392 |
| plus_xg_asof | test | 8124 | 0.5705 | 0.5232 | 0.8877 | 0.5232 | 0.4855 | 0.0451 | 0.3105 |

## Decisión

Candidato con mejor validation probabilística: `plus_decay_form`.

Resultado del gate: **do_not_promote_keep_v4_1_default**. `promotable=false`.

Validation and test must each improve log loss, Brier, and ECE versus the common-row v4.1-equivalent baseline.

La mejora de accuracy por sí sola no habilita promoción. El default v4.1 no fue modificado.

## Exclusiones temporales

- Market value: disponible como snapshot actual/forecast-only, excluido de todos los folds históricos.
- xG: solo entra como agregado de partidos StatsBomb con `match_date` estrictamente anterior y con indicador de cobertura.
- FIFA: se hace join al último snapshot estrictamente anterior; cuando el CSV carece de rango explícito, se deriva el orden dentro del snapshot a partir de puntos.

## Comparación contra el artefacto v4.1 materializado

| Split | N común | v4.1 Log Loss | P1A Log Loss | v4.1 Brier | P1A Brier | v4.1 ECE | P1A ECE |
|---|---:|---:|---:|---:|---:|---:|---:|
| test | 8124 | 0.8806 | 0.8816 | 0.5169 | 0.5182 | 0.0196 | 0.0339 |
| validation | 7709 | 0.9183 | 0.9144 | 0.5395 | 0.5383 | 0.0283 | 0.0330 |
