.PHONY: up down logs test lint format migrate export-openapi generate-api angular-build angular-test

up:
	docker compose up --build

down:
	docker compose down

logs:
	docker compose logs -f --tail=150

test:
	pytest analytics/tests
	cd apps/api && pytest tests
	cd frontend-angular && npm run test

lint:
	ruff check apps/api analytics
	cd frontend-angular && npm run typecheck

format:
	ruff format apps/api analytics

migrate:
	cd apps/api && alembic upgrade head

export-openapi:
	python scripts/export_openapi.py

generate-api:
	cd frontend-angular && npm run generate:api

angular-build:
	cd frontend-angular && npm run build

angular-test:
	cd frontend-angular && npm run test
