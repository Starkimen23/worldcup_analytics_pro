# P1A.3 — diagnóstico del colapso de empates

El blend P1A.2 redujo P(draw) y, sobre todo, dejó de colocar draw como argmax. La pérdida proviene del goal model: su distribución puede estar bien calibrada en promedio, pero casi nunca supera simultáneamente las probabilidades home/away.

| Split | Variante | N | Empates reales | Draw rate real | P(draw) media | Precision | Recall | F1 | Predicted draw rate | Masa 0-0/1-1/2-2 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| validation | v41 | 7709 | 1800 | 0.2335 | 0.3040 | 0.3057 | 0.2294 | 0.2621 | 0.1752 | 0.2249 |
| validation | goal | 7709 | 1800 | 0.2335 | 0.2326 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.2249 |
| validation | blend | 7709 | 1800 | 0.2335 | 0.2611 | 0.3600 | 0.0200 | 0.0379 | 0.0130 | 0.2249 |
| test | v41 | 8124 | 1877 | 0.2310 | 0.2889 | 0.3044 | 0.1811 | 0.2271 | 0.1375 | 0.2120 |
| test | goal | 8124 | 1877 | 0.2310 | 0.2211 | 0.6667 | 0.0011 | 0.0021 | 0.0004 | 0.2120 |
| test | blend | 8124 | 1877 | 0.2310 | 0.2482 | 0.3065 | 0.0101 | 0.0196 | 0.0076 | 0.2120 |

## Matrices de confusión

### validation — v4.1

| Real \ Predicho | home_win | draw | away_win |
|---|---:|---:|---:|
| home_win | 2737 | 510 | 446 |
| draw | 873 | 413 | 514 |
| away_win | 566 | 428 | 1222 |

### validation — goal

| Real \ Predicho | home_win | draw | away_win |
|---|---:|---:|---:|
| home_win | 3337 | 0 | 356 |
| draw | 1338 | 0 | 462 |
| away_win | 1103 | 0 | 1113 |

### validation — blend

| Real \ Predicho | home_win | draw | away_win |
|---|---:|---:|---:|
| home_win | 3191 | 30 | 472 |
| draw | 1219 | 36 | 545 |
| away_win | 906 | 34 | 1276 |

### test — v4.1

| Real \ Predicho | home_win | draw | away_win |
|---|---:|---:|---:|
| home_win | 3057 | 411 | 412 |
| draw | 971 | 340 | 566 |
| away_win | 601 | 366 | 1400 |

### test — goal

| Real \ Predicho | home_win | draw | away_win |
|---|---:|---:|---:|
| home_win | 3523 | 1 | 356 |
| draw | 1357 | 2 | 518 |
| away_win | 1052 | 0 | 1315 |

### test — blend

| Real \ Predicho | home_win | draw | away_win |
|---|---:|---:|---:|
| home_win | 3423 | 18 | 439 |
| draw | 1252 | 19 | 606 |
| away_win | 901 | 25 | 1441 |

## Histograma y calibración de P(draw)

| Split | Variante | Bin | N | P(draw) media | Draw observado | Gap |
|---|---|---|---:|---:|---:|---:|
| validation | v4.1 | 0.0-0.1 | 244 | 0.0663 | 0.0246 | 0.0417 |
| validation | v4.1 | 0.1-0.2 | 830 | 0.1567 | 0.1157 | 0.0410 |
| validation | v4.1 | 0.2-0.3 | 1836 | 0.2567 | 0.2021 | 0.0546 |
| validation | v4.1 | 0.3-0.4 | 4164 | 0.3520 | 0.2711 | 0.0809 |
| validation | v4.1 | 0.4-0.5 | 635 | 0.4097 | 0.3118 | 0.0979 |
| validation | goal | 0.0-0.1 | 453 | 0.0650 | 0.0397 | 0.0253 |
| validation | goal | 0.1-0.2 | 1404 | 0.1615 | 0.1574 | 0.0040 |
| validation | goal | 0.2-0.3 | 5357 | 0.2584 | 0.2612 | 0.0027 |
| validation | goal | 0.3-0.4 | 495 | 0.3080 | 0.3273 | 0.0193 |
| validation | blend | 0.0-0.1 | 340 | 0.0676 | 0.0265 | 0.0412 |
| validation | blend | 0.1-0.2 | 1064 | 0.1590 | 0.1400 | 0.0190 |
| validation | blend | 0.2-0.3 | 3423 | 0.2610 | 0.2270 | 0.0340 |
| validation | blend | 0.3-0.4 | 2882 | 0.3219 | 0.3001 | 0.0218 |
| test | v4.1 | 0.0-0.1 | 357 | 0.0658 | 0.0420 | 0.0237 |
| test | v4.1 | 0.1-0.2 | 1111 | 0.1547 | 0.1089 | 0.0458 |
| test | v4.1 | 0.2-0.3 | 2095 | 0.2551 | 0.2062 | 0.0489 |
| test | v4.1 | 0.3-0.4 | 4187 | 0.3496 | 0.2828 | 0.0668 |
| test | v4.1 | 0.4-0.5 | 374 | 0.4106 | 0.3342 | 0.0764 |
| test | goal | 0.0-0.1 | 628 | 0.0669 | 0.0653 | 0.0016 |
| test | goal | 0.1-0.2 | 1849 | 0.1594 | 0.1466 | 0.0128 |
| test | goal | 0.2-0.3 | 5275 | 0.2548 | 0.2745 | 0.0197 |
| test | goal | 0.3-0.4 | 372 | 0.3104 | 0.3145 | 0.0041 |
| test | blend | 0.0-0.1 | 464 | 0.0672 | 0.0431 | 0.0241 |
| test | blend | 0.1-0.2 | 1419 | 0.1560 | 0.1276 | 0.0285 |
| test | blend | 0.2-0.3 | 3898 | 0.2606 | 0.2501 | 0.0104 |
| test | blend | 0.3-0.4 | 2343 | 0.3194 | 0.2992 | 0.0202 |

## Segmentos

| Split | Variante | Dimensión | Segmento | N | P(draw) | Recall draw | F1 draw |
|---|---|---|---|---:|---:|---:|---:|
| validation | v4.1 | friendly_competitive | competitive | 4908 | 0.2863 | 0.1475 | 0.1939 |
| validation | v4.1 | friendly_competitive | friendly | 2801 | 0.3350 | 0.3498 | 0.3353 |
| validation | v4.1 | match_importance | friendly | 2801 | 0.3350 | 0.3498 | 0.3353 |
| validation | v4.1 | match_importance | major_tournament | 433 | 0.3149 | 0.1591 | 0.1879 |
| validation | v4.1 | match_importance | other | 1428 | 0.2820 | 0.0484 | 0.0815 |
| validation | v4.1 | match_importance | qualifier | 3047 | 0.2842 | 0.2009 | 0.2387 |
| validation | v4.1 | neutral | False | 5497 | 0.3078 | 0.2890 | 0.2979 |
| validation | v4.1 | neutral | True | 2212 | 0.2945 | 0.0919 | 0.1401 |
| validation | v4.1 | favorite_strength | even | 2917 | 0.3679 | 0.4658 | 0.3685 |
| validation | v4.1 | favorite_strength | moderate | 2239 | 0.3255 | 0.0442 | 0.0776 |
| validation | v4.1 | favorite_strength | strong | 2553 | 0.2122 | 0.0000 | 0.0000 |
| validation | v4.1 | elo_gap | low | 2229 | 0.3713 | 0.5241 | 0.3858 |
| validation | v4.1 | elo_gap | medium | 1870 | 0.3458 | 0.1553 | 0.2069 |
| validation | v4.1 | elo_gap | high | 3610 | 0.2408 | 0.0015 | 0.0029 |
| validation | blend | friendly_competitive | competitive | 4908 | 0.2511 | 0.0196 | 0.0376 |
| validation | blend | friendly_competitive | friendly | 2801 | 0.2788 | 0.0206 | 0.0383 |
| validation | blend | match_importance | friendly | 2801 | 0.2788 | 0.0206 | 0.0383 |
| validation | blend | match_importance | major_tournament | 433 | 0.2739 | 0.0000 | 0.0000 |
| validation | blend | match_importance | other | 1428 | 0.2492 | 0.0028 | 0.0057 |
| validation | blend | match_importance | qualifier | 3047 | 0.2488 | 0.0316 | 0.0593 |
| validation | blend | neutral | False | 5497 | 0.2618 | 0.0287 | 0.0531 |
| validation | blend | neutral | True | 2212 | 0.2596 | 0.0000 | 0.0000 |
| validation | blend | favorite_strength | even | 2917 | 0.3100 | 0.0348 | 0.0630 |
| validation | blend | favorite_strength | moderate | 2239 | 0.2798 | 0.0124 | 0.0242 |
| validation | blend | favorite_strength | strong | 2553 | 0.1889 | 0.0000 | 0.0000 |
| validation | blend | elo_gap | low | 2229 | 0.3125 | 0.0295 | 0.0537 |
| validation | blend | elo_gap | medium | 1870 | 0.2943 | 0.0352 | 0.0656 |
| validation | blend | elo_gap | high | 3610 | 0.2123 | 0.0000 | 0.0000 |
| test | v4.1 | friendly_competitive | competitive | 5853 | 0.2765 | 0.1187 | 0.1639 |
| test | v4.1 | friendly_competitive | friendly | 2271 | 0.3208 | 0.3180 | 0.3319 |
| test | v4.1 | match_importance | competitive | 1080 | 0.2982 | 0.1398 | 0.1784 |
| test | v4.1 | match_importance | friendly | 2271 | 0.3208 | 0.3180 | 0.3319 |
| test | v4.1 | match_importance | major_tournament | 493 | 0.3031 | 0.1034 | 0.1420 |
| test | v4.1 | match_importance | other | 1199 | 0.2736 | 0.0420 | 0.0723 |
| test | v4.1 | match_importance | qualifier | 3081 | 0.2658 | 0.1475 | 0.1928 |
| test | v4.1 | neutral | False | 5502 | 0.2898 | 0.2241 | 0.2555 |
| test | v4.1 | neutral | True | 2622 | 0.2869 | 0.1000 | 0.1546 |
| test | v4.1 | favorite_strength | even | 2777 | 0.3631 | 0.4055 | 0.3498 |
| test | v4.1 | favorite_strength | moderate | 2252 | 0.3202 | 0.0296 | 0.0530 |
| test | v4.1 | favorite_strength | strong | 3095 | 0.1996 | 0.0000 | 0.0000 |
| test | v4.1 | elo_gap | low | 2125 | 0.3664 | 0.4514 | 0.3640 |
| test | v4.1 | elo_gap | medium | 1865 | 0.3411 | 0.1140 | 0.1659 |
| test | v4.1 | elo_gap | high | 4134 | 0.2255 | 0.0000 | 0.0000 |
| test | blend | friendly_competitive | competitive | 5853 | 0.2405 | 0.0070 | 0.0136 |
| test | blend | friendly_competitive | friendly | 2271 | 0.2680 | 0.0170 | 0.0325 |
| test | blend | match_importance | competitive | 1080 | 0.2367 | 0.0000 | 0.0000 |
| test | blend | match_importance | friendly | 2271 | 0.2680 | 0.0170 | 0.0325 |
| test | blend | match_importance | major_tournament | 493 | 0.2675 | 0.0000 | 0.0000 |
| test | blend | match_importance | other | 1199 | 0.2437 | 0.0000 | 0.0000 |
| test | blend | match_importance | qualifier | 3081 | 0.2364 | 0.0138 | 0.0264 |
| test | blend | neutral | False | 5502 | 0.2453 | 0.0147 | 0.0280 |
| test | blend | neutral | True | 2622 | 0.2543 | 0.0015 | 0.0031 |
| test | blend | favorite_strength | even | 2777 | 0.3045 | 0.0214 | 0.0402 |
| test | blend | favorite_strength | moderate | 2252 | 0.2742 | 0.0033 | 0.0065 |
| test | blend | favorite_strength | strong | 3095 | 0.1788 | 0.0000 | 0.0000 |
| test | blend | elo_gap | low | 2125 | 0.3070 | 0.0191 | 0.0364 |
| test | blend | elo_gap | medium | 1865 | 0.2887 | 0.0140 | 0.0265 |
| test | blend | elo_gap | high | 4134 | 0.1997 | 0.0000 | 0.0000 |

## Desacuerdos relevantes

Se identificaron 500 partidos (máximo reportado: 500) donde v4.1 predijo empate y P1A.2 dejó de hacerlo; 157 terminaron realmente en empate. El detalle está en `reports/p1a_3/draw_disagreement_matches.csv`.

El problema no es una masa draw media catastrófica: es un problema de ranking de clase. Mezclar 60% de un Poisson con Draw F1≈0 empuja draw por debajo del máximo incluso cuando v4.1 lo detectaba.
