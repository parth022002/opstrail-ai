from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings

db_url = settings.sqlalchemy_database_url
if db_url.startswith("sqlite"):
    connect_args: dict = {"check_same_thread": False}
    engine_kwargs: dict = {"pool_pre_ping": True, "connect_args": connect_args}
else:
    # Neon PgBouncer transaction poolers require disabling psycopg3 automatic prepared statements
    connect_args = {"prepare_threshold": None} if "-pooler" in db_url else {}
    engine_kwargs = {"pool_pre_ping": True, "pool_recycle": 300, "connect_args": connect_args}

engine = create_engine(db_url, **engine_kwargs)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
