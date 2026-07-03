# Cloudflare R2 Artifact Pipeline

GitHub Actions runs the heavy daily data/model refresh, builds compact runtime
artifacts, and uploads both compact and full audit artifacts to Cloudflare R2.
FastAPI should use the compact runtime artifact instead of loading the large CSV
feature stores in the web process.

## Required Secrets

Configure these in GitHub Actions and Render:

```bash
R2_ACCOUNT_ID=
R2_ACCESS_KEY_ID=
R2_SECRET_ACCESS_KEY=
R2_BUCKET_NAME=
R2_ENDPOINT_URL=https://<account_id>.r2.cloudflarestorage.com
R2_PUBLIC_BASE_URL=
R2_ARTIFACT_PREFIX=wc2026/artifacts
```

FastAPI first uses the committed compact inference artifact:

```text
data/processed/v4/inference_state_v4.json.gz
data/processed/v4/inference_state_v4.manifest.json
```

If those files are missing and the R2 variables are present, FastAPI
auto-downloads runtime artifacts on first use. To force local-only development,
set:

```bash
ARTIFACT_STORAGE_MODE=local
```

The R2 fallback downloads:

```text
wc2026/artifacts/latest/runtime/inference_state_v4.json.gz
wc2026/artifacts/latest/runtime/inference_state_v4.manifest.json
```

into the configured runtime paths.

## Manual Commands

```bash
python scripts/build_runtime_artifacts.py
python scripts/upload_pipeline_artifacts_to_r2.py --required
```

The upload script writes `latest/` keys and content-addressed
`versions/<content_version>/` keys. Re-running with the same source data uses
the same `content_version`, so it does not create duplicate version folders.
