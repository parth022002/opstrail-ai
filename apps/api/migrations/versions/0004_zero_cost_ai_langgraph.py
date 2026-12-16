"""Zero-cost LangGraph AI approval thread checkpoint table.

Revision ID: 0004_zero_cost_ai_langgraph
Revises: 0003_architecture_hardening
"""

import sqlalchemy as sa
from alembic import op

revision = "0004_zero_cost_ai_langgraph"
down_revision = "0003_architecture_hardening"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())
    if "ai_approval_threads" not in tables:
        op.create_table(
            "ai_approval_threads",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
            sa.Column("run_id", sa.String(36), sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False),
            sa.Column("actor_id", sa.String(120), nullable=False),
            sa.Column("intent", sa.String(60), nullable=False, server_default="kpi_summary"),
            sa.Column("status", sa.String(30), nullable=False, server_default="completed"),
            sa.Column("question", sa.Text(), nullable=False, server_default=""),
            sa.Column("checkpoint_state_json", sa.JSON(), nullable=False),
            sa.Column("proposed_action_json", sa.JSON(), nullable=True),
            sa.Column(
                "created_action_id",
                sa.String(36),
                sa.ForeignKey("improvement_actions.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("decision", sa.String(20), nullable=True),
            sa.Column("decision_actor_id", sa.String(120), nullable=True),
            sa.Column("decision_reason", sa.Text(), nullable=True),
            sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_ai_approval_threads_workspace_id", "ai_approval_threads", ["workspace_id"])
        op.create_index("ix_ai_approval_threads_run_id", "ai_approval_threads", ["run_id"])


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "ai_approval_threads" in set(inspector.get_table_names()):
        op.drop_index("ix_ai_approval_threads_run_id", table_name="ai_approval_threads")
        op.drop_index("ix_ai_approval_threads_workspace_id", table_name="ai_approval_threads")
        op.drop_table("ai_approval_threads")
