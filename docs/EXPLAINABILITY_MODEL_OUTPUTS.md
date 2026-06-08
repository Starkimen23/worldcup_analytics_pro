# Explainability de outputs del modelo

Generado: 2026-06-06 15:52:01 UTC

## Servicio

`backend/services/explainability_service.py` expone
`explain_match_prediction(team_a, team_b, model_version='ensemble_v3_1')`.

## Estructura JSON

- `team_a`, `team_b`, `model_version`.
- `summary`: lectura compacta del favorito o empate.
- `probabilities`: `team_a_win`, `draw`, `team_b_win`.
- `expected_goals`: lambdas/total.
- `most_likely_score` y `top_scorelines`.
- `main_drivers`: rating edge, expected-goals edge, mercado, xG y bullets.
- `risk_factors`: warnings, draw material, cobertura xG/mercado y temporalidad.
- `data_coverage`: xG, market, fuentes y fecha por equipo.
- `methodology`: columna de rating usada y notas.
- `disclaimer`: recordatorio probabilistico.

## Drivers principales

El servicio no inventa explicaciones: lee la prediccion y enrichment disponibles.
Si falta xG o mercado, lo declara como riesgo de cobertura. Si hay diferencia de
rating o lambdas, reporta magnitud y lider.

## Que no debe decir la app

- No afirmar que una seleccion "ganara seguro".
- No ocultar cobertura faltante.
- No llamar "xG reciente" a datos historicos/provider-covered sin matiz.
- No mezclar metricas de auditoria como si fueran precision live.

## Ejemplos reales generados desde el servicio

```json
{
  "France vs Spain": {
    "summary": "France vs Spain: France is the model favorite at 39.3%.",
    "probabilities": {
      "team_a_win": 0.3933,
      "draw": 0.248,
      "team_b_win": 0.3587
    },
    "expected_goals": {
      "team_a": 1.484,
      "team_b": 1.4068,
      "total": 2.8908
    },
    "most_likely_score": "1-1",
    "top_scorelines": [
      {
        "scoreline": "1-1",
        "team_a_goals": 1,
        "team_b_goals": 1,
        "probability": 0.1159
      },
      {
        "scoreline": "2-1",
        "team_a_goals": 2,
        "team_b_goals": 1,
        "probability": 0.086
      },
      {
        "scoreline": "1-0",
        "team_a_goals": 1,
        "team_b_goals": 0,
        "probability": 0.0824
      }
    ],
    "main_drivers": [
      {
        "driver": "rating_edge",
        "leader": "France",
        "value": 0.6,
        "detail": "Difference in the model rating used by Poisson."
      },
      {
        "driver": "expected_goals_edge",
        "leader": "France",
        "value": 0.0772,
        "detail": "Difference in model-estimated expected goals."
      },
      {
        "driver": "squad_market_value",
        "leader": "France",
        "value": 495000000.0,
        "detail": "Squad market value difference where Transfermarkt-derived coverage exists."
      },
      {
        "driver": "historical_xg_diff",
        "leader": "Spain",
        "value": 0.553,
        "detail": "Historical xG differential in provider-covered matches."
      }
    ],
    "risk_factors": [
      {
        "risk": "temporal_validation",
        "detail": "Historical backtests with current ratings are retrospective diagnostics, not leakage-free validation."
      }
    ],
    "data_coverage": {
      "team_a": {
        "has_xg": true,
        "has_market_value": true,
        "xg_matches": 15,
        "players_with_market_value": 26,
        "xg_source": "StatsBomb Open Data",
        "market_source": "dcaribou/transfermarkt-datasets",
        "last_updated": "2026-06-04"
      },
      "team_b": {
        "has_xg": true,
        "has_market_value": true,
        "xg_matches": 8,
        "players_with_market_value": 26,
        "xg_source": "StatsBomb Open Data",
        "market_source": "dcaribou/transfermarkt-datasets",
        "last_updated": "2026-06-04"
      },
      "methodology_disclaimer": "El xG proviene de StatsBomb Open Data con cobertura historica limitada a Mundiales publicados. El valor de mercado proviene de dcaribou/transfermarkt-datasets y no sustituye rendimiento deportivo."
    },
    "disclaimer": "These probabilities are baseline estimates, not certainties. baseline_v1 uses internal historical ratings only; it is not FIFA ranking, FIFA points, or Elo."
  },
  "Brazil vs Argentina": {
    "summary": "Brazil vs Argentina: Brazil is the model favorite at 39.2%.",
    "probabilities": {
      "team_a_win": 0.3923,
      "draw": 0.2469,
      "team_b_win": 0.3608
    },
    "expected_goals": {
      "team_a": 1.4925,
      "team_b": 1.4218,
      "total": 2.9143
    },
    "most_likely_score": "1-1",
    "top_scorelines": [
      {
        "scoreline": "1-1",
        "team_a_goals": 1,
        "team_b_goals": 1,
        "probability": 0.1151
      },
      {
        "scoreline": "2-1",
        "team_a_goals": 2,
        "team_b_goals": 1,
        "probability": 0.0859
      },
      {
        "scoreline": "1-2",
        "team_a_goals": 1,
        "team_b_goals": 2,
        "probability": 0.0818
      }
    ],
    "main_drivers": [
      {
        "driver": "rating_edge",
        "leader": "Argentina",
        "value": 3.06,
        "detail": "Difference in the model rating used by Poisson."
      },
      {
        "driver": "expected_goals_edge",
        "leader": "Brazil",
        "value": 0.0707,
        "detail": "Difference in model-estimated expected goals."
      },
      {
        "driver": "squad_market_value",
        "leader": "Brazil",
        "value": 17299988.0,
        "detail": "Squad market value difference where Transfermarkt-derived coverage exists."
      },
      {
        "driver": "historical_xg_diff",
        "leader": "Brazil",
        "value": 1.086,
        "detail": "Historical xG differential in provider-covered matches."
      }
    ],
    "risk_factors": [
      {
        "risk": "temporal_validation",
        "detail": "Historical backtests with current ratings are retrospective diagnostics, not leakage-free validation."
      }
    ],
    "data_coverage": {
      "team_a": {
        "has_xg": true,
        "has_market_value": true,
        "xg_matches": 21,
        "players_with_market_value": 24,
        "xg_source": "StatsBomb Open Data",
        "market_source": "dcaribou/transfermarkt-datasets",
        "last_updated": "2026-06-04"
      },
      "team_b": {
        "has_xg": true,
        "has_market_value": true,
        "xg_matches": 16,
        "players_with_market_value": 29,
        "xg_source": "StatsBomb Open Data",
        "market_source": "dcaribou/transfermarkt-datasets",
        "last_updated": "2026-06-04"
      },
      "methodology_disclaimer": "El xG proviene de StatsBomb Open Data con cobertura historica limitada a Mundiales publicados. El valor de mercado proviene de dcaribou/transfermarkt-datasets y no sustituye rendimiento deportivo."
    },
    "disclaimer": "These probabilities are baseline estimates, not certainties. baseline_v1 uses internal historical ratings only; it is not FIFA ranking, FIFA points, or Elo."
  },
  "Mexico vs United States": {
    "summary": "Mexico vs United States: United States is the model favorite at 39.5%.",
    "probabilities": {
      "team_a_win": 0.3473,
      "draw": 0.2579,
      "team_b_win": 0.3948
    },
    "expected_goals": {
      "team_a": 1.2974,
      "team_b": 1.4006,
      "total": 2.698
    },
    "most_likely_score": "1-1",
    "top_scorelines": [
      {
        "scoreline": "1-1",
        "team_a_goals": 1,
        "team_b_goals": 1,
        "probability": 0.1224
      },
      {
        "scoreline": "0-1",
        "team_a_goals": 0,
        "team_b_goals": 1,
        "probability": 0.0943
      },
      {
        "scoreline": "1-0",
        "team_a_goals": 1,
        "team_b_goals": 0,
        "probability": 0.0874
      }
    ],
    "main_drivers": [
      {
        "driver": "rating_edge",
        "leader": "United States",
        "value": 3.58,
        "detail": "Difference in the model rating used by Poisson."
      },
      {
        "driver": "expected_goals_edge",
        "leader": "United States",
        "value": 0.1032,
        "detail": "Difference in model-estimated expected goals."
      },
      {
        "driver": "squad_market_value",
        "leader": "United States",
        "value": 276900009.0,
        "detail": "Squad market value difference where Transfermarkt-derived coverage exists."
      },
      {
        "driver": "historical_xg_diff",
        "leader": "United States",
        "value": 0.559,
        "detail": "Historical xG differential in provider-covered matches."
      }
    ],
    "risk_factors": [
      {
        "risk": "draw_probability",
        "detail": "Draw probability is material for this matchup."
      },
      {
        "risk": "temporal_validation",
        "detail": "Historical backtests with current ratings are retrospective diagnostics, not leakage-free validation."
      }
    ],
    "data_coverage": {
      "team_a": {
        "has_xg": true,
        "has_market_value": true,
        "xg_matches": 8,
        "players_with_market_value": 12,
        "xg_source": "StatsBomb Open Data",
        "market_source": "dcaribou/transfermarkt-datasets",
        "last_updated": "2026-06-04"
      },
      "team_b": {
        "has_xg": true,
        "has_market_value": true,
        "xg_matches": 4,
        "players_with_market_value": 27,
        "xg_source": "StatsBomb Open Data",
        "market_source": "dcaribou/transfermarkt-datasets",
        "last_updated": "2026-06-04"
      },
      "methodology_disclaimer": "El xG proviene de StatsBomb Open Data con cobertura historica limitada a Mundiales publicados. El valor de mercado proviene de dcaribou/transfermarkt-datasets y no sustituye rendimiento deportivo."
    },
    "disclaimer": "These probabilities are baseline estimates, not certainties. baseline_v1 uses internal historical ratings only; it is not FIFA ranking, FIFA points, or Elo."
  }
}
```
