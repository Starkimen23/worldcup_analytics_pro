# Simulador Monte Carlo

## Simulador de partido

`src/simulation/match_simulator.py` usa los lambdas Poisson del modelo y genera
`n_simulations` marcadores. Para cada corrida muestrea goles de ambos equipos,
recorta a `max_goals` y agrega:

- probabilidad de victoria/empate/derrota;
- over/under;
- BTTS;
- top scorelines;
- matriz simulada.

El endpoint `POST /simulate/match` esta protegido por auth/feature flag de Match
Center y respeta limites de simulaciones.

## Cache rapido de probabilidades

`src/simulation/poisson_probability_cache.py` precalcula paquetes por matchup:
lambdas, matriz normalizada, acumulados, 1X2, scoreline mas probable y metadata
de modelo. Esto acelera simulaciones oficiales con muchos partidos.

## Simulador WC2026 simple

`src/simulation/world_cup_2026.py` valida 48 equipos en 12 grupos de 4, simula
round-robin, ordena por puntos/GD/GF/nombre y arma rondas KO simplificadas.
Empates KO se resuelven aleatoriamente por penales. Es util para pruebas, no
para afirmar bracket oficial exacto.

## Simulador oficial aproximado

`src/simulation/world_cup_2026_fast.py` usa:

- `world_cup_2026_groups_official.csv`;
- `world_cup_2026_bracket_slots.csv`;
- cache Poisson por matchup;
- ranking de grupos por puntos, diferencia, goles a favor, model score y nombre;
- top 2 por grupo + mejores 8 terceros;
- slots de bracket locales aproximados.

Agrega probabilidades de campeon, final, semifinal, cuartos, octavos, R32,
ganador de grupo, segundo, tercero, eliminacion, puntos promedio y GD promedio.

## Modos de muestreo

- `monte_carlo`: samplea desde la distribucion acumulada de scorelines.
- `most_likely`: elige el marcador mas probable.
- `favorite`: escoge el mejor scoreline compatible con la clase 1X2 favorita.
- `expected_score`: redondea lambdas esperados.

En knockout, si el marcador queda empate, el avance se decide con probabilidades
de avance derivadas del modelo.

## Limitaciones

- El bracket oficial 2026 puede tener reglas operativas mas detalladas que la
  aproximacion local.
- No modela descanso, viajes, lesiones, sanciones, lista final ni tactica.
- Las probabilidades agregadas dependen de `n_simulations`; se debe comunicar
  incertidumbre.
