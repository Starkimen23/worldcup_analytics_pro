# V4 Daily Data Update

Draft Analytica refreshes v4 data with:

```bash
python scripts/update_v4_data_daily.py
```

GitHub Actions is configured in `.github/workflows/update-v4-data-daily.yml`.
The schedule is `30 5 * * *` UTC because GitHub cron runs in UTC. This is
11:30 pm in `America/Mexico_City`.

The job sets:

- `TZ=America/Mexico_City`
- `API_FOOTBALL_KEY` from GitHub Secrets, when available
- `API_FOOTBALL_BASE_URL` from GitHub Secrets, optional

Critical outputs validated after each run:

- `data/processed/live/live_worldcup_open_results.csv`
- `data/processed/live/live_open_data_status.csv`
- `data/processed/v4/international_matches_clean.csv`
- `data/processed/v4/fifa_rankings_asof.csv`
- `data/processed/v4/team_dynamic_elo_asof.csv`
- `data/processed/v4/team_form_asof_features.csv`
- `data/processed/v4/match_feature_store_asof.csv`
- `data/processed/live/live_matches.csv`
- `data/processed/live/live_group_standings.csv`
- `data/processed/live/live_provider_status.csv`

If a provider fails partially, the script keeps existing artifacts and validates
minimum viable outputs. If a critical output is missing or too small, the script
exits with a non-zero code.

## What Improves Daily During The Tournament

The daily job updates the data that feeds the v4 prediction stack:

- Open-data World Cup 2026 results from Wikipedia tables, normalized into `live_worldcup_open_results.csv` with attribution/provenance.
- API-Football live fixtures/results for the configured World Cup date.
- API-Football pre-match status, lineups, injuries/suspensions and odds scaffolds when the provider/plan exposes them.
- International results history from open sources.
- Current FIFA ranking snapshot via `scripts/update_fifa_ranking.py --prefer-fetch`, with manual CSV fallback.
- FIFA ranking history/as-of joins.
- Squad market-value features when source data exists.
- Venue, rest/travel, dynamic Elo and recent-form features.
- The v4 feature store used by predictions and simulations.

This means the model inputs can improve every day during the tournament. The
trained v4 model weights are not retrained automatically by this job; retraining
should remain an explicit controlled release step after backtesting/calibration.

## Provider Access Note

API-Football must expose `league=1` / `season=2026` for the current plan. If the
provider returns a plan restriction, `live_provider_status.csv` stores the safe
error message and the public Results page falls back to official pending fixtures
instead of showing invented scores.

The open-data fallback is intentionally separate from API-Football:

```bash
python scripts/update_worldcup_results_from_open_data.py --force
```

It uses Wikipedia's freely reusable World Cup page as a best-effort source for
published match scores. The parser only accepts rows matched to official group
fixtures and stores `live_open_data_status.csv` so the app can disclose source,
coverage and limitations. If no score is published yet, it writes an empty CSV
with headers and the app continues showing pending official fixtures.

Current FIFA rankings can be refreshed independently:

```bash
python scripts/update_fifa_ranking.py --prefer-fetch --force
```

The script tries the official FIFA ranking page first and falls back to
`data/external/fifa/fifa_mens_ranking_manual.csv` if the page is rendered in a
way that cannot be parsed safely.

For Render Cron or another scheduler, run the same command at 11:30 pm Mexico
City time and configure `API_FOOTBALL_KEY` only in the backend/job environment.
