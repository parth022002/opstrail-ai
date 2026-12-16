# OpsTrail AI API

FastAPI modular monolith + Celery worker. Run via root Docker Compose for the intended local setup.

```bash
pip install -e ".[dev,xes]"
alembic upgrade head
uvicorn app.main:app --reload
celery -A app.jobs.celery_app.celery_app worker --loglevel=INFO
```

Only `AUTH_MODE=dev_token` is implemented here, and only when `APP_ENV=development`. Production auth is intentionally not stubbed with a permissive fallback.
