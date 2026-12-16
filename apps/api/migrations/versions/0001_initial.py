"""Initial OpsTrail metadata schema.

Revision ID: 0001_initial
"""
from alembic import op

from app.db import models  # noqa: F401
from app.db.base import Base

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    # Starter baseline. Replace with explicit reviewed migrations before production.
    Base.metadata.create_all(bind=op.get_bind())

def downgrade():
    Base.metadata.drop_all(bind=op.get_bind())
