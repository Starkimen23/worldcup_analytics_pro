# Leakage Audit Report

Overall assessment: HIGH leakage risk for historical backtests that use current v3/v3.1 ratings.

Important distinction:

- For forecasting WC2026 today, using current FIFA rankings, current market values and available xG is valid as pre-tournament information.
- For evaluating historical matches from 1930-2022, using current FIFA rankings, current market values or xG aggregated after a target match is temporal leakage.

Findings:

- FIFA/ranking data is current/latest, not historical snapshots by match date.
- team_enrichment_features aggregates StatsBomb xG coverage after tournaments; it should not be used to predict matches inside the same covered tournament without a date cutoff.
- market value data has as-of dates that may be after historical target matches.
- team_model_ratings_v3/v31 include full-history components such as historical goals and reliability. These are retrospective ratings, not rolling pre-match features.
- Existing global backtests are useful as sanity checks, but not sufficient scientific proof of out-of-sample forecasting.

Leakage by data family:

- Current FIFA ranking: HIGH for historical backtests, LOW for current WC2026 pre-tournament forecast.
- Full-history goals/Elo: MEDIUM/HIGH unless rebuilt as rolling features.
- StatsBomb xG: HIGH for same-tournament historical evaluation without match-date cutoffs.
- Transfermarkt values: HIGH for historical backtests without as-of filtering.
- Official WC2026 groups: LOW for WC2026 simulation; not used for historical backtest features.

Required correction before strong scientific claims:

1. Build rolling team features with match_date cutoffs.
2. Use historical FIFA ranking snapshots by match_date.
3. Filter market values to as_of_date <= match_date.
4. Filter xG events to event match_date < target match_date.
5. Separate calibration/selection by tournament or year.

Current action:

- No product weights were changed by this audit.
- Diagnostic backtests are labeled as static-rating retrospective tests.
- Claims must mention probabilistic, coverage-aware estimates rather than guaranteed prediction.

Coverage snapshot:

- teams in model: 221
- teams with xG: 43
- teams with market value: 115
- fallback v3 teams: 104
