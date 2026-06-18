# Plan de storage Cloudflare R2

## Separación de responsabilidades

Supabase conserva datos relacionales pequeños y consultables: usuarios, billing, beneficios, cola/logs de email y metadatos de datasets en `data_catalog`.

R2 conserva objetos pesados o versionados:

- `sportmonks/raw/{league}/{season}/{date}/...` — JSON privado, inmutable.
- `sportmonks/processed/{league}/{season}/...` — Parquet/CSV privado consumido por backend.
- `wc2026/snapshots/...` — snapshots privados.
- `wc2026/models/...` — artefactos de modelos privados.
- `exports/...` — privado salvo publicación explícita.
- `shared/assets/flags/...` y `shared/assets/logos/...` — candidatos a bucket público.

Los datos raw de SportMonks nunca deben ser públicos. Para assets públicos de producción usar un custom domain de Cloudflare; `r2.dev` es solo para desarrollo. El frontend no recibe credenciales R2 ni URLs firmadas permanentes.

## Buckets y variables

Configuración recomendada:

```dotenv
R2_ACCOUNT_ID=<cloudflare-account-id>
R2_ACCESS_KEY_ID=<r2-access-key>
R2_SECRET_ACCESS_KEY=<r2-secret>
R2_BUCKET_DATA=draft-analytica-data
R2_BUCKET_ASSETS=draft-analytica-assets
R2_PUBLIC_BASE_URL=https://assets.draftanalytica.com
LOCAL_STORAGE_ROOT=data/storage
```

`draft-analytica-data` debe permanecer privado. `draft-analytica-assets` puede recibir un custom domain cuando solo contenga recursos publicables. Usar un token R2 con permiso Object Read & Write limitado a esos buckets; las tareas administrativas pueden usar otro token.

El cliente Python usa el endpoint `https://<R2_ACCOUNT_ID>.r2.cloudflarestorage.com` y región `auto`, como exige la API S3 compatible de R2.

## Pruebas y operación

```powershell
# Con R2 configurado prueba upload/read/delete. Sin R2 prueba el fallback local.
python scripts/r2_smoke_test.py

# Subir y catalogar
python scripts/r2_upload_dataset.py data/sample.parquet `
  --bucket data `
  --object-key sportmonks/processed/ligamx/2026/sample.parquet `
  --dataset-key sportmonks_ligamx_2026_sample `
  --format parquet `
  --version 2026-06-17

# Descargar por catálogo
python scripts/r2_download_dataset.py `
  --dataset-key sportmonks_ligamx_2026_sample `
  --output data/downloads/sample.parquet

# Descargar por key
python scripts/r2_download_dataset.py `
  --bucket data `
  --object-key wc2026/snapshots/example.csv `
  --output data/downloads/example.csv
```

Los uploads calculan SHA-256 y registran provider, bucket, key, formato, versión, tamaño y checksum en `data_catalog`. Si R2 no está configurado, `StorageService` usa `LOCAL_STORAGE_ROOT/{data|assets}/...`; esto permite desarrollo y una migración gradual sin cambiar al consumidor.

## Estrategia SportMonks

1. Guardar la respuesta original fechada bajo `sportmonks/raw`.
2. Validar, normalizar y producir Parquet/CSV bajo `sportmonks/processed`.
3. Registrar únicamente metadatos y la versión activa en Supabase.
4. Hacer que FastAPI lea el processed dataset mediante `StorageService`.
5. Mantener secretos y raw data fuera de Next.js.

La primera migración debe ser un dataset pequeño. Validar checksum, lectura desde Render y fallback local antes de mover snapshots o modelos existentes. No borrar archivos locales hasta que la versión en R2 esté catalogada, verificada y respaldada.
