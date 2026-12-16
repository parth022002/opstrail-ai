"""Phase 6 zero-cost workspace-scoped KnowledgeDocument table.

Revision ID: 0005_phase6_knowledge_docs
Revises: 0004_zero_cost_ai_langgraph
"""

import sqlalchemy as sa
from alembic import op

revision = "0005_phase6_knowledge_docs"
down_revision = "0004_zero_cost_ai_langgraph"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "knowledge_documents" not in set(inspector.get_table_names()):
        op.create_table(
            "knowledge_documents",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
            sa.Column("title", sa.String(200), nullable=False),
            sa.Column("section_label", sa.String(120), nullable=False, server_default="General Runbook"),
            sa.Column("doc_version", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("status", sa.String(30), nullable=False, server_default="draft"),
            sa.Column("content_text", sa.Text(), nullable=False),
            sa.Column("content_sha256", sa.String(64), nullable=False),
            sa.Column("approved_by", sa.String(120), nullable=True),
            sa.Column("created_by", sa.String(120), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_knowledge_documents_workspace_id", "knowledge_documents", ["workspace_id"])


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "knowledge_documents" in set(inspector.get_table_names()):
        op.drop_index("ix_knowledge_documents_workspace_id", table_name="knowledge_documents")
        op.drop_table("knowledge_documents")
