# OpsTrail AI API

FastAPI modular monolith + Celery worker. Run via root Docker Compose for the intended local setup.

```bash
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload
celery -A app.jobs.celery_app.celery_app worker --loglevel=INFO
```

Development authentication supports `AUTH_MODE=dev_session` (cookie session for staging/showcase) and `AUTH_MODE=dev_token` (`APP_ENV=development` only). Production mode fails closed without configured `oidc_jwks`.
