# Daily Data Update Pipeline

This document describes the operational policy for the Draft Analytica / WC2026 daily data refresh.

## Workflow

GitHub Actions workflow:

```text
.github/workflows/update-v4-data-daily.yml
```

Triggers:

- `workflow_dispatch`
- Daily cron: `30 5 * * *` UTC

The real command run by the workflow is:

```bash
python scripts/update_v4_data_daily.py
```

The workflow does not pass `--dry-run` in cron or manual runs.

## Committed Files

The workflow stages daily outputs through:

```bash
python scripts/prepare_daily_update_commit.py
```

That script stages only the approved daily update paths:

- `data/external/fifa/fifa_mens_ranking_latest.csv`
- `data/processed/live`
- `data/processed/v4`
- `data/raw/v4/martj42_results.csv`

It prints a staged file summary before commit and fails if forbidden paths are staged, including caches, temp files, Python bytecode, update logs, or v4 snapshots.

If staged changes exist, the workflow commits and pushes:

```bash
git commit -m "Update daily v4 and live data"
git push
```

After a successful commit/push, the workflow can trigger a Render deploy hook.
Configure the repository secret:

```text
RENDER_DEPLOY_HOOK_URL
```

If the secret is present, GitHub Actions posts to it only when refreshed data was committed.
If the secret is missing, the workflow logs a skip message and remains successful. If the Render
service already has automatic deploys enabled for pushes to the production branch, this hook is
optional; otherwise it is the supported automated redeploy path.

## GitHub Artifacts

The workflow uploads `v4-daily-update-logs` with:

- `data/processed/v4/diagnostics/daily_update_*.log`
- `data/processed/v4/diagnostics/dynamic_elo_update_summary.json`
- `data/processed/v4/diagnostics/match_features_update_summary.json`
- `data/processed/v4/diagnostics/daily_model_calibration_summary.json`
- `data/processed/v4/diagnostics/daily_pipeline_report.json`
- `data/processed/v4/diagnostics/daily_pipeline_report.md`
- `data/processed/v4/diagnostics/international_results_change_audit.csv`

## Primary Outputs

The main app-facing artifacts are:

- `data/processed/v4/international_matches_clean.csv`
- `data/processed/v4/team_dynamic_elo_asof.csv`
- `data/processed/v4/team_current_elo.csv`
- `data/processed/v4/team_form_asof_features.csv`
- `data/processed/v4/match_feature_store_asof.csv`
- `data/processed/v4/diagnostics/daily_pipeline_report.md`
- `data/processed/v4/diagnostics/v4_1_weighted_softmax_*`

FastAPI exposes the currently visible data version at:

```text
/health/data-version
```

The endpoint reports the latest processed match date, processed match count, latest Elo date,
feature-store hash, daily report timestamp, active model versions, candidate status, and whether
the production model changed.

## Snapshot Policy

Before every non-dry-run local or CI execution, `scripts/update_v4_data_daily.py` copies critical pre-run outputs into:

```text
data/processed/v4/snapshots/<YYYYMMDD_HHMMSS>/
```

Snapshots are backup/rollback aids only. They are ignored by Git through:

```text
data/processed/v4/snapshots/
```

They should not be committed. Local operators may delete old snapshot directories after confirming a run is healthy.

## Backfill Policy

Normal daily Elo runs use:

```bash
python scripts/update_dynamic_elo.py --mode incremental
```

Incremental Elo fails safely if it sees unprocessed matches dated at or before the current Elo frontier. This prevents order-dependent temporal leakage.

The daily orchestrator intentionally runs:

```bash
python scripts/update_dynamic_elo.py --mode incremental --rebuild-on-backfill
```

When a backfill is detected, the daily pipeline performs a full chronological rebuild of Elo, then rebuilds dependent form/features. The report records:

- `dynamic_elo_reason`
- `backfill_match_count`
- `backfill_min_date`
- `review_required`
- row deltas versus the pre-run snapshot

## Change Thresholds

The daily report marks warnings or review flags using configurable environment variables:

- `DA_MAX_MATCH_ROW_DELTA_WARNING`, default `100`
- `DA_MAX_FEATURE_ROW_DELTA_WARNING`, default `1000`
- `DA_MAX_FEATURE_CHANGED_ROWS_WARNING`, default `5000`
- `DA_MAX_NEW_MATCHES_REVIEW`, default `50`
- `DA_MAX_BACKFILL_MATCHES_REVIEW`, default `25`
- `DA_MAX_RESULT_CORRECTIONS_REVIEW`, default `0`
- `DA_FEATURE_NUMERIC_TOLERANCE`, default `0.001`

If new matches, backfills, or historical corrections exceed policy thresholds, the report sets `review_required: true`.
The feature-store comparison is identity-aligned by match date, teams, score, and occurrence. It
separates structural changes, metadata-only changes such as `match_id`, precision-only numeric
differences, context/non-served feature changes, target changes, and material predictive changes.
Only material feature/target/schema changes and row/backfill deltas drive review thresholds.

## Promotion Policy

Daily refresh can regenerate candidate calibration/backtest evidence, but it does not promote a production model.

The daily report explicitly includes:

- `Production model changed: false`
- `Candidate generated: true/false`
- `Promotion recommendation: keep_current / review_candidate / promotable / reject_candidate`
- `Auto promotion enabled: false`
- `Active model change requires explicit flag: true`

Promotion must remain a separate explicit release decision.

## Healthy Run Checklist

A healthy daily run should show:

- Workflow completed successfully.
- `daily_update_*.log` ends with `Daily v4 update finished successfully.`
- Critical output validation passed for live results, matches, Elo, current Elo, form, and feature store.
- `tests/test_international_results_ingest.py`, `tests/test_dynamic_elo.py`, and `tests/test_no_temporal_leakage.py` passed.
- `daily_pipeline_report.md` has expected row counts.
- `review_required` is false, or any warning is reviewed and accepted.
- `Production model changed: false`.
- No forbidden paths appear in the staged file summary.
