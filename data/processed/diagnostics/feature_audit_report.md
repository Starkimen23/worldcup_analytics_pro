# Feature Audit Report

Assessment: current features are football-reasonable, but not all are temporally safe for historical validation.

Current feature families:

- FIFA/ranking: strong signal of current team quality. Sensible for WC2026 pre-tournament forecast. Leakage risk in historical backtests if latest rankings are used.
- Elo/internal power: football-sensible as a strength proxy. Needs rolling construction for strict temporal evaluation.
- Historical goals for/against: useful but can overfit eras and tournament-specific scoring environments.
- xG for/against/diff: high-value football signal when coverage exists. Coverage is limited to StatsBomb Open Data tournaments and must be date-cut for same-tournament evaluation.
- Shots per match/goals per match from StatsBomb: useful secondary attacking indicators, same coverage caveat.
- Market value total/top26/average/median: useful squad-strength proxy. Bias risk toward European club-market visibility and wealthy squads.
- Players with market value: useful coverage/depth proxy but can be confounded by data availability.

Coverage:

- Teams with xG: 43
- Teams with market value: 115

Recommended candidate features from current data:

- xG differential per match: already available and useful.
- market value log ratio: recommended for match-level explainability, not yet product feature.
- squad depth index: top26_market_value_eur divided by squad_market_value_eur or player count coverage.
- star dependency index: max/top5 market value share; requires player-level aggregation.
- opponent-adjusted goals/xG: recommended, but requires rolling opponent strength to avoid leakage.
- recent World Cup performance decay: feasible from historical matches with rolling tournament cutoffs.
- confederation strength adjustment: feasible from historical inter-confederation results.
- host/home advantage: feasible for tournament simulations; should be explicit and small.

Features not recommended for immediate production without more validation:

- xG-only dominance, due limited team coverage.
- market-only dominance, due market bias and date leakage risk.
- lineups/squads for historical prediction unless known before match and date-cut.

Conclusion:

v3.1 uses xG and market value conservatively. This is directionally sensible, but the strongest scientific claim should be coverage-aware enrichment, not a proven universal lift.
