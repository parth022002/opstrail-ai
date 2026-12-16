"""Architecture hardening: optimistic concurrency, storage zones, idempotency, outbox, and run lifecycle.

Revision ID: 0003_architecture_hardening
Revises: 0002_full_poc
"""

import sqlalchemy as sa
from alembic import op

revision = "0003_architecture_hardening"
down_revision = "0002_full_poc"
branch_labels = None
depends_on = None


def _existing_cols(inspector, table: str) -> set[str]:
    return {col["name"] for col in inspector.get_columns(table)}


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    for tbl in ("workspaces", "mapping_profiles", "improvement_actions"):
        if tbl in tables and "version" not in _existing_cols(inspector, tbl):
            with op.batch_alter_table(tbl) as batch:
                batch.add_column(sa.Column("version", sa.Integer(), nullable=False, server_default="1"))

    if "dataset_versions" in tables:
        cols = _existing_cols(inspector, "dataset_versions")
        with op.batch_alter_table("dataset_versions") as batch:
            if "quarantine_object_key" not in cols:
                batch.add_column(sa.Column("quarantine_object_key", sa.String(500), nullable=True))
            if "storage_zone" not in cols:
                batch.add_column(sa.Column("storage_zone", sa.String(30), nullable=False, server_default="quarantine"))
            if "mapping_version" not in cols:
                batch.add_column(sa.Column("mapping_version", sa.Integer(), nullable=True))
            if "validation_version" not in cols:
                batch.add_column(sa.Column("validation_version", sa.String(40), nullable=True))

    if "analysis_runs" in tables:
        cols = _existing_cols(inspector, "analysis_runs")
        with op.batch_alter_table("analysis_runs") as batch:
            for name, col_type in [
                ("correlation_id", sa.String(80)),
                ("started_at", sa.DateTime(timezone=True)),
                ("heartbeat_at", sa.DateTime(timezone=True)),
            ]:
                if name not in cols:
                    batch.add_column(sa.Column(name, col_type, nullable=True))
            if "attempt_count" not in cols:
                batch.add_column(sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"))
            if "analytics_version" not in cols:
                batch.add_column(sa.Column("analytics_version", sa.String(40), nullable=False, server_default="1.0.0"))
            if "timezone" not in cols:
                batch.add_column(sa.Column("timezone", sa.String(64), nullable=False, server_default="UTC"))

    if "idempotency_records" not in tables:
        op.create_table(
            "idempotency_records",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("actor_id", sa.String(120), nullable=False),
            sa.Column("method", sa.String(12), nullable=False),
            sa.Column("path", sa.String(240), nullable=False),
            sa.Column("idempotency_key", sa.String(120), nullable=False),
            sa.Column("request_hash", sa.String(64), nullable=False),
            sa.Column("status_code", sa.Integer(), nullable=False),
            sa.Column("response_json", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("actor_id", "method", "path", "idempotency_key", name="uq_idempotency_actor_route_key"),
        )

    if "job_outbox" not in tables:
        op.create_table(
            "job_outbox",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("job_type", sa.String(40), nullable=False),
            sa.Column("resource_id", sa.String(36), nullable=False),
            sa.Column("correlation_id", sa.String(80), nullable=True),
            sa.Column("status", sa.String(30), nullable=False),
            sa.Column("task_id", sa.String(120), nullable=True),
            sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("dispatched_at", sa.DateTime(timezone=True), nullable=True),
        )


def downgrade():
    op.drop_table("job_outbox")
    op.drop_table("idempotency_records")
