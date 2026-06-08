# Temporal Validation Audit

## Current validation before this deeper audit

- `scripts/backtest_model_v31.py`: 1 global static-snapshot evaluation; no train/test split.
- `scripts/audit_model_scientific.py`: 5 year-cutoff diagnostics, 4 recent-era diagnostics and 30 leave-one-tournament-out diagnostics.
- Expanding window: not present before this script.
- Rolling window: not present.
- Random split: not present.
- Leave-one-tournament-out: present, but static ratings/xG/market snapshots are reused.

## Competition scope

- Previous static artifacts are based on the unscoped processed match table: 1248 matches across men's and women's World Cup tournaments.
- The new strict validation in this script is scoped to FIFA Men's World Cup only: 964 matches.
- This scope is intentional because the production target is WC2026 men's forecasting.

## Train/test reality

The previous diagnostics cut evaluation rows by year/tournament, but they do not rebuild FIFA, Elo, xG or market features as-of each target date. Therefore the previous temporal outputs are retrospective diagnostics, not leakage-free temporal validation.

## Leakage assessment

- Current FIFA/rating artifacts are snapshots, not historical match-date features.
- xG and market value are not consistently filtered by `as_of_date <= match_date`.
- v3.1 grid candidates use current advanced-data snapshots, so they can contain future information when evaluated on historical tournaments.
- The new split files in this audit use train/test partitions for calibration candidates, but the base v3.1 probabilities still inherit static-snapshot leakage risk until rolling feature snapshots exist.
