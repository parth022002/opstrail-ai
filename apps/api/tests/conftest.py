import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ["APP_ENV"] = "development"
os.environ["AUTH_MODE"] = "dev_token"
os.environ["DEV_AUTH_TOKEN"] = "local-dev-token"
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["DIRECT_DATABASE_URL"] = "sqlite://"
os.environ["COST_MODE"] = "zero_cost"
os.environ["ALLOW_CLOUD_LLM"] = "false"
os.environ["ALLOW_PAID_PROVIDERS"] = "false"
os.environ["ALLOW_EXTERNAL_TELEMETRY"] = "false"
os.environ["AI_ENABLED"] = "false"
os.environ["FEATURE_AI_ANALYST"] = "false"
os.environ["FEATURE_DELAY_RISK"] = "false"
os.environ["FEATURE_SCENARIO_SIMULATION"] = "false"
os.environ["AI_PROVIDER"] = "ollama"
os.environ["AI_FALLBACK_ORDER"] = ""
os.environ["JOB_EXECUTION_MODE"] = "inline"

from app.db.base import Base
from app.db.session import get_db
from app.main import app

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base.metadata.create_all(bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def auth_headers():
    return {"Authorization": "Bearer local-dev-token"}


@pytest.fixture
def db_session():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
