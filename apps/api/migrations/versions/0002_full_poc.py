"""Full POC schema extensions and P1 governance tables.

Revision ID: 0002_full_poc
Revises: 0001_initial
"""

import sqlalchemy as sa
from alembic import op

revision = "0002_full_poc"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def _existing_cols(inspector, table: str) -> set[str]:
    return {col["name"] for col in inspector.get_columns(table)}


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "workspaces" in tables:
        cols = _existing_cols(inspector, "workspaces")
        with op.batch_alter_table("workspaces") as batch:
            if "retention_days" not in cols:
                batch.add_column(sa.Column("retention_days", sa.Integer(), nullable=False, server_default="180"))

    if "dataset_versions" in tables:
        cols = _existing_cols(inspector, "dataset_versions")
        with op.batch_alter_table("dataset_versions") as batch:
            for col_name, col_type in [
                ("row_count", sa.Integer()),
                ("data_period_label", sa.String(120)),
                ("date_range_start", sa.String(40)),
                ("date_range_end", sa.String(40)),
                ("source_attribution", sa.String(240)),
            ]:
                if col_name not in cols:
                    batch.add_column(sa.Column(col_name, col_type, nullable=True))
            if "is_synthetic" not in cols:
                batch.add_column(sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.false()))

    if "mapping_profiles" in tables:
        cols = _existing_cols(inspector, "mapping_profiles")
        with op.batch_alter_table("mapping_profiles") as batch:
            if "activity_aliases_json" not in cols:
                batch.add_column(sa.Column("activity_aliases_json", sa.JSON(), nullable=False, server_default="{}"))
            if "sla_config_json" not in cols:
                batch.add_column(sa.Column("sla_config_json", sa.JSON(), nullable=False, server_default="{}"))
            if "privacy_exclusions_json" not in cols:
                batch.add_column(sa.Column("privacy_exclusions_json", sa.JSON(), nullable=False, server_default="[]"))

    if "analysis_runs" in tables:
        cols = _existing_cols(inspector, "analysis_runs")
        with op.batch_alter_table("analysis_runs") as batch:
            if "stage_label" not in cols:
                batch.add_column(sa.Column("stage_label", sa.String(60), nullable=False, server_default="queued"))
            if "progress_pct" not in cols:
                batch.add_column(sa.Column("progress_pct", sa.Integer(), nullable=False, server_default="0"))
            if "job_id" not in cols:
                batch.add_column(sa.Column("job_id", sa.String(120), nullable=True))
            if "run_signature" not in cols:
                batch.add_column(sa.Column("run_signature", sa.String(64), nullable=True))

    if "findings" in tables:
        cols = _existing_cols(inspector, "findings")
        with op.batch_alter_table("findings") as batch:
            for col_name, col_def in [
                ("finding_type", sa.Column("finding_type", sa.String(60), nullable=False, server_default="segment_comparison")),
                ("metric_id", sa.Column("metric_id", sa.String(40), nullable=False, server_default="M06")),
                ("metric_version", sa.Column("metric_version", sa.String(20), nullable=False, server_default="1.0.0")),
                ("target_segment", sa.Column("target_segment", sa.String(160), nullable=False, server_default="")),
                ("reference_segment", sa.Column("reference_segment", sa.String(160), nullable=False, server_default="")),
                ("comparison_json", sa.Column("comparison_json", sa.JSON(), nullable=False, server_default="{}")),
                ("evidence_snapshot_json", sa.Column("evidence_snapshot_json", sa.JSON(), nullable=False, server_default="{}")),
            ]:
                if col_name not in cols:
                    batch.add_column(col_def)

    if "improvement_actions" in tables:
        cols = _existing_cols(inspector, "improvement_actions")
        with op.batch_alter_table("improvement_actions") as batch:
            for col_name, col_def in [
                ("team_label", sa.Column("team_label", sa.String(120), nullable=False, server_default="")),
                ("metric_id", sa.Column("metric_id", sa.String(40), nullable=False, server_default="M06")),
                ("target_value", sa.Column("target_value", sa.String(80), nullable=False, server_default="")),
                ("priority", sa.Column("priority", sa.String(20), nullable=False, server_default="medium")),
                ("effort_estimate", sa.Column("effort_estimate", sa.String(30), nullable=False, server_default="medium")),
                ("controllability", sa.Column("controllability", sa.String(30), nullable=False, server_default="high")),
                ("status_history_json", sa.Column("status_history_json", sa.JSON(), nullable=False, server_default="[]")),
            ]:
                if col_name not in cols:
                    batch.add_column(col_def)

    if "intervention_reviews" in tables:
        cols = _existing_cols(inspector, "intervention_reviews")
        with op.batch_alter_table("intervention_reviews") as batch:
            if "baseline_run_id" not in cols:
                batch.add_column(sa.Column("baseline_run_id", sa.String(36), nullable=True))
            if "notes" not in cols:
                batch.add_column(sa.Column("notes", sa.Text(), nullable=False, server_default=""))

    if "report_exports" in tables:
        cols = _existing_cols(inspector, "report_exports")
        with op.batch_alter_table("report_exports") as batch:
            if "metadata_json" not in cols:
                batch.add_column(sa.Column("metadata_json", sa.JSON(), nullable=False, server_default="{}"))
            if "safe_error_code" not in cols:
                batch.add_column(sa.Column("safe_error_code", sa.String(80), nullable=True))

    if "model_versions" not in tables:
        op.create_table(
            "model_versions",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), index=True),
            sa.Column("run_id", sa.String(36), sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"), index=True),
            sa.Column("target_name", sa.String(80), nullable=False),
            sa.Column("prediction_point", sa.String(80), nullable=False),
            sa.Column("algorithm", sa.String(60), nullable=False),
            sa.Column("status", sa.String(30), nullable=False),
            sa.Column("leakage_audit_passed", sa.Boolean(), nullable=False),
            sa.Column("beats_baseline", sa.Boolean(), nullable=False),
            sa.Column("pr_auc", sa.Float(), nullable=False),
            sa.Column("evaluation_json", sa.JSON(), nullable=False),
            sa.Column("model_card_json", sa.JSON(), nullable=False),
            sa.Column("queue_scores_json", sa.JSON(), nullable=False),
            sa.Column("artifact_key", sa.String(500), nullable=True),
            sa.Column("created_by", sa.String(120), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "scenario_runs" not in tables:
        op.create_table(
            "scenario_runs",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), index=True),
            sa.Column("run_id", sa.String(36), sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"), index=True),
            sa.Column("title", sa.String(180), nullable=False),
            sa.Column("simulation_level", sa.String(40), nullable=False),
            sa.Column("inputs_json", sa.JSON(), nullable=False),
            sa.Column("assumptions_json", sa.JSON(), nullable=False),
            sa.Column("outputs_json", sa.JSON(), nullable=False),
            sa.Column("calibration_json", sa.JSON(), nullable=False),
            sa.Column("created_by", sa.String(120), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "ai_interaction_logs" not in tables:
        op.create_table(
            "ai_interaction_logs",
            sa.Column("id", sa.String(36), primary_key=True, ),
            sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), index=True),
            sa.Column("run_id", sa.String(36), sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"), index=True),
            sa.Column("actor_id", sa.String(120), nullable=False),
            sa.Column("provider", sa.String(60), nullable=False),
            sa.Column("model_name", sa.String(80), nullable=False),
            sa.Column("prompt_version", sa.String(40), nullable=False),
            sa.Column("tool_calls_json", sa.JSON(), nullable=False),
            sa.Column("numeric_validation_passed", sa.Boolean(), nullable=False),
            sa.Column("refusal_triggered", sa.Boolean(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )


def downgrade():
    for table in ("ai_interaction_logs", "scenario_runs", "model_versions"):
        op.drop_table(table)
