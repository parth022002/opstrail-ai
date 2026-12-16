import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def uid() -> str:
    return str(uuid.uuid4())


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


class Workspace(Base):
    __tablename__ = "workspaces"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    process_type: Mapped[str] = mapped_column(String(80), default="IT Incident Management")
    retention_days: Mapped[int] = mapped_column(Integer, default=180)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_by: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False)
    memberships = relationship("Membership", back_populates="workspace", cascade="all, delete-orphan")
    datasets = relationship("Dataset", back_populates="workspace", cascade="all, delete-orphan")


class Membership(Base):
    __tablename__ = "memberships"
    __table_args__ = (UniqueConstraint("workspace_id", "user_id", name="uq_workspace_user"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(String(120), index=True)
    role: Mapped[str] = mapped_column(String(40), default="owner")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    workspace = relationship("Workspace", back_populates="memberships")


class Dataset(Base):
    __tablename__ = "datasets"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_label: Mapped[str] = mapped_column(String(160), default="Uploaded event log")
    source_format: Mapped[str] = mapped_column(String(10), nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="uploaded")
    created_by: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False)
    workspace = relationship("Workspace", back_populates="datasets")
    versions = relationship("DatasetVersion", back_populates="dataset", cascade="all, delete-orphan")


class DatasetVersion(Base):
    __tablename__ = "dataset_versions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    version_number: Mapped[int] = mapped_column(Integer, default=1)
    quarantine_object_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    raw_object_key: Mapped[str] = mapped_column(String(500), nullable=False)
    storage_zone: Mapped[str] = mapped_column(String(30), default="quarantine")
    checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    byte_size: Mapped[int] = mapped_column(Integer, nullable=False)
    row_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    data_period_label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    date_range_start: Mapped[str | None] = mapped_column(String(40), nullable=True)
    date_range_end: Mapped[str | None] = mapped_column(String(40), nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False)
    source_attribution: Mapped[str | None] = mapped_column(String(240), nullable=True)
    readiness_status: Mapped[str] = mapped_column(String(40), default="pending_mapping")
    readiness_json: Mapped[dict] = mapped_column(JSON, default=dict)
    canonical_object_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    mapping_profile_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    mapping_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    validation_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    dataset = relationship("Dataset", back_populates="versions")


class MappingProfile(Base):
    __tablename__ = "mapping_profiles"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    dataset_version_id: Mapped[str] = mapped_column(ForeignKey("dataset_versions.id", ondelete="CASCADE"), index=True)
    profile_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    activity_aliases_json: Mapped[dict] = mapped_column(JSON, default=dict)
    sla_config_json: Mapped[dict] = mapped_column(JSON, default=dict)
    privacy_exclusions_json: Mapped[list] = mapped_column(JSON, default=list)
    confirmed_semantics: Mapped[dict] = mapped_column(JSON, default=dict)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_by: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    dataset_version_id: Mapped[str] = mapped_column(ForeignKey("dataset_versions.id", ondelete="RESTRICT"), index=True)
    mapping_profile_id: Mapped[str] = mapped_column(ForeignKey("mapping_profiles.id", ondelete="RESTRICT"))
    status: Mapped[str] = mapped_column(String(30), default="queued")
    stage_label: Mapped[str] = mapped_column(String(60), default="queued")
    progress_pct: Mapped[int] = mapped_column(Integer, default=0)
    job_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    correlation_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0)
    metric_version: Mapped[str] = mapped_column(String(40), default="1.0.0")
    analytics_version: Mapped[str] = mapped_column(String(40), default="1.0.0")
    timezone: Mapped[str] = mapped_column(String(64), default="UTC")
    run_signature: Mapped[str | None] = mapped_column(String(64), nullable=True)
    filters_json: Mapped[dict] = mapped_column(JSON, default=dict)
    manifest_json: Mapped[dict] = mapped_column(JSON, default=dict)
    result_json: Mapped[dict] = mapped_column(JSON, default=dict)
    safe_error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_by: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Finding(Base):
    __tablename__ = "findings"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("analysis_runs.id", ondelete="CASCADE"), index=True)
    finding_type: Mapped[str] = mapped_column(String(60), default="segment_comparison")
    metric_id: Mapped[str] = mapped_column(String(40), default="M06")
    metric_version: Mapped[str] = mapped_column(String(20), default="1.0.0")
    target_segment: Mapped[str] = mapped_column(String(160), default="")
    reference_segment: Mapped[str] = mapped_column(String(160), default="")
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="")
    comparison_json: Mapped[dict] = mapped_column(JSON, default=dict)
    evidence_json: Mapped[dict] = mapped_column(JSON, default=dict)
    evidence_snapshot_json: Mapped[dict] = mapped_column(JSON, default=dict)
    limitations_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_by: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class ImprovementAction(Base):
    __tablename__ = "improvement_actions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    finding_id: Mapped[str | None] = mapped_column(ForeignKey("findings.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    hypothesis: Mapped[str] = mapped_column(Text, default="")
    owner_label: Mapped[str] = mapped_column(String(120), default="Unassigned")
    team_label: Mapped[str] = mapped_column(String(120), default="")
    target_kpi: Mapped[str] = mapped_column(String(120), default="")
    metric_id: Mapped[str] = mapped_column(String(40), default="M06")
    baseline_value: Mapped[str] = mapped_column(String(80), default="")
    target_value: Mapped[str] = mapped_column(String(80), default="")
    priority: Mapped[str] = mapped_column(String(20), default="medium")
    effort_estimate: Mapped[str] = mapped_column(String(30), default="medium")
    controllability: Mapped[str] = mapped_column(String(30), default="high")
    status: Mapped[str] = mapped_column(String(40), default="draft")
    status_history_json: Mapped[list] = mapped_column(JSON, default=list)
    due_date: Mapped[str | None] = mapped_column(String(30), nullable=True)
    review_date: Mapped[str | None] = mapped_column(String(30), nullable=True)
    intervention_note: Mapped[str] = mapped_column(Text, default="")
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_by: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, onupdate=now_utc)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    workspace_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    actor_id: Mapped[str] = mapped_column(String(120), nullable=False)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(60), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class InterventionReview(Base):
    __tablename__ = "intervention_reviews"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    action_id: Mapped[str] = mapped_column(ForeignKey("improvement_actions.id", ondelete="CASCADE"), index=True)
    baseline_run_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    follow_up_run_id: Mapped[str] = mapped_column(ForeignKey("analysis_runs.id", ondelete="RESTRICT"))
    comparison_json: Mapped[dict] = mapped_column(JSON, default=dict)
    limitations_json: Mapped[dict] = mapped_column(JSON, default=dict)
    notes: Mapped[str] = mapped_column(Text, default="")
    reviewed_by: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class ReportExport(Base):
    __tablename__ = "report_exports"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("analysis_runs.id", ondelete="CASCADE"), index=True)
    export_type: Mapped[str] = mapped_column(String(30), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="queued")
    object_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)
    safe_error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class ModelVersion(Base):
    __tablename__ = "model_versions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("analysis_runs.id", ondelete="CASCADE"), index=True)
    target_name: Mapped[str] = mapped_column(String(80), default="sla_breach_eventual")
    prediction_point: Mapped[str] = mapped_column(String(80), default="after_initial_triage_2h")
    algorithm: Mapped[str] = mapped_column(String(60), default="hist_gradient_boosting")
    status: Mapped[str] = mapped_column(String(30), default="ready")
    leakage_audit_passed: Mapped[bool] = mapped_column(Boolean, default=False)
    beats_baseline: Mapped[bool] = mapped_column(Boolean, default=False)
    pr_auc: Mapped[float] = mapped_column(Float, default=0.0)
    evaluation_json: Mapped[dict] = mapped_column(JSON, default=dict)
    model_card_json: Mapped[dict] = mapped_column(JSON, default=dict)
    queue_scores_json: Mapped[list] = mapped_column(JSON, default=list)
    artifact_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_by: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class ScenarioRun(Base):
    __tablename__ = "scenario_runs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("analysis_runs.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    simulation_level: Mapped[str] = mapped_column(String(40), default="level2_simpy_queue")
    inputs_json: Mapped[dict] = mapped_column(JSON, default=dict)
    assumptions_json: Mapped[dict] = mapped_column(JSON, default=dict)
    outputs_json: Mapped[dict] = mapped_column(JSON, default=dict)
    calibration_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_by: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class AiInteractionLog(Base):
    __tablename__ = "ai_interaction_logs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("analysis_runs.id", ondelete="CASCADE"), index=True)
    actor_id: Mapped[str] = mapped_column(String(120), nullable=False)
    provider: Mapped[str] = mapped_column(String(60), default="deterministic")
    model_name: Mapped[str] = mapped_column(String(80), default="tool-synthesizer-v1")
    prompt_version: Mapped[str] = mapped_column(String(40), default="ai-analyst-v1.0")
    tool_calls_json: Mapped[list] = mapped_column(JSON, default=list)
    numeric_validation_passed: Mapped[bool] = mapped_column(Boolean, default=True)
    refusal_triggered: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class IdempotencyRecord(Base):
    __tablename__ = "idempotency_records"
    __table_args__ = (
        UniqueConstraint("actor_id", "method", "path", "idempotency_key", name="uq_idempotency_actor_route_key"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    actor_id: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    method: Mapped[str] = mapped_column(String(12), nullable=False)
    path: Mapped[str] = mapped_column(String(240), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(120), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status_code: Mapped[int] = mapped_column(Integer, nullable=False)
    response_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class JobOutbox(Base):
    __tablename__ = "job_outbox"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    job_type: Mapped[str] = mapped_column(String(40), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    correlation_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="pending")
    task_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AiApprovalThread(Base):
    __tablename__ = "ai_approval_threads"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("analysis_runs.id", ondelete="CASCADE"), index=True)
    actor_id: Mapped[str] = mapped_column(String(120), nullable=False)
    intent: Mapped[str] = mapped_column(String(60), default="kpi_summary")
    status: Mapped[str] = mapped_column(String(30), default="completed")
    question: Mapped[str] = mapped_column(Text, default="")
    checkpoint_state_json: Mapped[dict] = mapped_column(JSON, default=dict)
    proposed_action_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_action_id: Mapped[str | None] = mapped_column(
        ForeignKey("improvement_actions.id", ondelete="SET NULL"),
        nullable=True,
    )
    decision: Mapped[str | None] = mapped_column(String(20), nullable=True)
    decision_actor_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    decision_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, onupdate=now_utc)


class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    section_label: Mapped[str] = mapped_column(String(120), default="General Runbook")
    doc_version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(30), default="draft")  # draft | approved | archived
    content_text: Mapped[str] = mapped_column(Text, nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    approved_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_by: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, onupdate=now_utc)
