# Configuration

All runtime configuration is read through `apps/api/app/core/config.py`.

| Variable | Local value | Notes |
|---|---|---|
| `APP_ENV` | `development` | Must be set to production only after production auth/storage are implemented. |
| `AUTH_MODE` | `dev_token` | Local-only mode; rejected when `APP_ENV=production`. |
| `DEV_AUTH_TOKEN` | `local-dev-token` | Public example only. Replace for shared local development; never use in production. |
| `CASE_ID_HMAC_KEY` | local placeholder | Unique high-entropy secret required outside a throwaway local environment. |
| `DATABASE_URL` | PostgreSQL Compose URL | May be changed to managed PostgreSQL when ready. |
| `CELERY_BROKER_URL` | Redis DB 1 | Queue for validation and analysis jobs. |
| `STORAGE_BACKEND` | `local` | Local private filesystem only. `s3` requires bucket and scoped credentials. |
| `MAX_UPLOAD_BYTES` | 50 MiB | Tune only with worker/memory limits and abuse tests. |
| `FEATURE_*` | false | Keep AI, prediction and simulation disabled until release gates. |

For S3-compatible storage configure `STORAGE_BACKEND=s3`, `S3_BUCKET`, `S3_ENDPOINT_URL`, `S3_REGION`, `S3_ACCESS_KEY_ID` and `S3_SECRET_ACCESS_KEY`. Use least-privilege credentials, private bucket policy, server-side encryption, lifecycle rules and a reviewed signed-URL implementation. This adapter does not yet expose signed URL endpoints.
