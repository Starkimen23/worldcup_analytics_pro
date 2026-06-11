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

- `data/processed/v4/international_matches_clean.csv`
- `data/processed/v4/fifa_rankings_asof.csv`
- `data/processed/v4/team_dynamic_elo_asof.csv`
- `data/processed/v4/team_form_asof_features.csv`
- `data/processed/v4/match_feature_store_asof.csv`

If a provider fails partially, the script keeps existing artifacts and validates
minimum viable outputs. If a critical output is missing or too small, the script
exits with a non-zero code.

For Render Cron or another scheduler, run the same command at 11:30 pm Mexico
City time and configure `API_FOOTBALL_KEY` only in the backend/job environment.
