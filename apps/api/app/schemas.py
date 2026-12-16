from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    process_type: str = Field(default="IT Incident Management", max_length=80)
    retention_days: int = Field(default=180, ge=7, le=3650)


class WorkspaceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    process_type: str
    retention_days: int = 180
    role: str = "owner"
    version: int = 1
    created_at: Any


class WorkspaceCreateOut(BaseModel):
    id: str
    name: str
    process_type: str
    retention_days: int
    version: int = 1
    created_at: str


class MemberCreate(BaseModel):
    user_id: str = Field(min_length=2, max_length=120)
    role: str = Field(default="analyst")


class MemberRoleUpdate(BaseModel):
    role: str


class MemberOut(BaseModel):
    id: str
    user_id: str
    role: str
    created_at: str | None = None


class DemoRoleSwitch(BaseModel):
    role: str = Field(pattern="^(owner|analyst|operations_manager|viewer)$")


class MappingInput(BaseModel):
    case_id: str = Field(min_length=1, max_length=120)
    activity: str = Field(min_length=1, max_length=120)
    timestamp: str = Field(min_length=1, max_length=120)
    event_id: str | None = None
    lifecycle: str | None = None
    activity_instance_id: str | None = None
    resource: str | None = None
    queue: str | None = None
    previous_queue: str | None = None
    status: str | None = None
    outcome: str | None = None
    priority: str | None = None
    category: str | None = None
    channel: str | None = None
    created_at: str | None = None
    due_at: str | None = None
    resolved_at: str | None = None
    sla_paused_minutes: str | None = None
    sla_policy_id: str | None = None
    calendar_id: str | None = None
    timezone: str = "UTC"
    confirm_activity_semantics: bool = False
    confirm_timezone: bool = False
    activity_aliases: dict[str, str] = Field(default_factory=dict)
    privacy_exclusions: list[str] = Field(default_factory=list)
    expected_version: int | None = Field(default=None, ge=1)


class AnalysisRunCreate(BaseModel):
    dataset_version_id: str
    filters: dict[str, Any] = Field(default_factory=dict)
    metric_version: str = "1.0.0"


class InvestigationRequest(BaseModel):
    run_id: str
    outcome_metric: str = "cycle_time_p90"
    dimension: str = "ping_pong"
    target_value: str | None = None
    reference_value: str | None = None
    filters: dict[str, Any] = Field(default_factory=dict)


class FindingCreate(BaseModel):
    run_id: str
    title: str = Field(min_length=3, max_length=240)
    summary: str = ""
    finding_type: str = "segment_comparison"
    metric_id: str = "M06"
    target_segment: str = ""
    reference_segment: str = ""
    comparison: dict[str, Any] = Field(default_factory=dict)
    evidence: dict[str, Any] = Field(default_factory=dict)
    limitations: dict[str, Any] = Field(default_factory=dict)


class ImprovementActionCreate(BaseModel):
    title: str = Field(min_length=3, max_length=240)
    finding_id: str | None = None
    hypothesis: str = ""
    owner_label: str = "Unassigned"
    team_label: str = ""
    target_kpi: str = ""
    metric_id: str = "M06"
    baseline_value: str = ""
    target_value: str = ""
    priority: str = "medium"
    effort_estimate: str = "medium"
    controllability: str = "high"
    due_date: str | None = None
    review_date: str | None = None
    intervention_note: str = ""


class ImprovementActionUpdate(BaseModel):
    status: str | None = None
    owner_label: str | None = None
    team_label: str | None = None
    intervention_note: str | None = None
    target_value: str | None = None
    due_date: str | None = None
    review_date: str | None = None
    reason: str | None = None
    expected_version: int | None = Field(default=None, ge=1)


class InterventionReviewCreate(BaseModel):
    action_id: str
    follow_up_run_id: str
    baseline_run_id: str | None = None
    comparison: dict[str, Any] = Field(default_factory=dict)
    limitations: dict[str, Any] = Field(default_factory=dict)
    notes: str = ""


class ReportExportCreate(BaseModel):
    run_id: str
    export_type: str = Field(default="analysis_pdf", pattern="^(analysis_pdf|kpi_csv|evidence_csv|manifest_json)$")


class DelayRiskTrainRequest(BaseModel):
    run_id: str
    checkpoint_hours: float = Field(default=2.0, ge=0.25, le=48.0)


class ScenarioRunRequest(BaseModel):
    run_id: str
    title: str = Field(default="Queue capacity & ping-pong reduction scenario", min_length=3, max_length=180)
    resolver_capacity_baseline: int = Field(default=4, ge=1, le=100)
    capacity_delta: int = Field(default=1, ge=-10, le=50)
    ping_pong_reduction_pct: float = Field(default=50.0, ge=0.0, le=100.0)
    arrival_multiplier: float = Field(default=1.0, ge=0.2, le=5.0)
    service_speedup_pct: float = Field(default=0.0, ge=0.0, le=70.0)


class AiAskRequest(BaseModel):
    run_id: str
    question: str = Field(max_length=1000)
    filters: dict[str, Any] = Field(default_factory=dict)
    preferred_provider: str | None = Field(default=None, max_length=32)


# --- Typed OpenAPI Response Models ---

class HealthResponse(BaseModel):
    status: str
    service: str
    version: str


class ReadinessCheckDetail(BaseModel):
    database: str
    storage: str
    broker: str


class ReadinessResponse(BaseModel):
    status: str
    checks: ReadinessCheckDetail
    version: str


class GateFlags(BaseModel):
    delay_risk_prediction: bool
    scenario_simulation: bool
    ai_analyst: bool
    conformance_checking: bool
    kill_switch_uploads: bool
    kill_switch_exports: bool
    kill_switch_ai: bool


class SystemGatesResponse(BaseModel):
    app_env: str
    auth_mode: str
    metric_version: str
    analytics_version: str
    gates: GateFlags
    llm_provider_mode: str
    cost_guard: dict[str, Any] = Field(default_factory=dict)


class AiApprovalDecisionRequest(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    reason: str = Field(default="", max_length=1000)
    owner_label: str | None = Field(default=None, max_length=120)
    due_date: str | None = Field(default=None, max_length=30)


class AiStatusResponse(BaseModel):
    available: bool
    ai_enabled: bool
    provider: str
    configured_url: str
    model: str
    model_present: bool
    detail: str
    install_hint: str
    installed_models: list[str] = Field(default_factory=list)
    available_providers: list[str] = Field(default_factory=list)
    model_catalog: list[dict[str, Any]] = Field(default_factory=list)
    cost_guard: dict[str, Any] = Field(default_factory=dict)


class AiAskResponse(BaseModel):
    thread_id: str | None = None
    status: str
    output_label: str
    intent: str = "kpi_summary"
    answer: str
    applied_filters: dict[str, Any] = Field(default_factory=dict)
    tool_calls: list[dict[str, Any]] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    draft_action: dict[str, Any] | None = None
    awaiting_approval: bool = False
    limitations: list[str] = Field(default_factory=list)
    numeric_validation_passed: bool = True
    refusal_triggered: bool = False
    provider: str = "deterministic"
    model_name: str = "tool-synthesizer-v1"
    ollama_status: str = "deterministic"
    prompt_version: str = "ai-langgraph-v2.0"


class AiThreadOut(BaseModel):
    thread_id: str
    workspace_id: str
    run_id: str
    actor_id: str
    intent: str
    status: str
    question: str
    proposed_action: dict[str, Any] | None = None
    created_action_id: str | None = None
    decision: str | None = None
    decision_actor_id: str | None = None
    decision_reason: str | None = None
    decided_at: str | None = None
    created_at: str


class AiDecisionOut(BaseModel):
    thread_id: str
    status: str
    decision: str
    created_action_id: str | None = None
    reason: str = ""


class ShowcaseSessionOut(BaseModel):
    token: str
    user_id: str
    display_name: str
    auth_mode: str
    role: str = "owner"
    expires_in: int = 86400


class MeResponse(BaseModel):
    user_id: str
    display_name: str
    auth_mode: str
    active_demo_role: str | None = None
    demo_role_switching_enabled: bool
    available_demo_roles: list[str] = Field(default_factory=list)


class DatasetUploadOut(BaseModel):
    dataset_id: str
    dataset_version_id: str
    version_number: int = 1
    status: str
    storage_zone: str = "quarantine"
    checksum_sha256: str
    filename: str | None = None


class MappingSaveOut(BaseModel):
    dataset_id: str
    dataset_version_id: str
    mapping_profile_id: str
    mapping_version: int
    status: str
    storage_zone: str
    job_id: str


class DatasetReadinessOut(BaseModel):
    dataset_id: str
    workspace_id: str
    dataset_version_id: str
    version_number: int
    dataset_name: str
    source_label: str
    source_format: str
    storage_zone: str = "quarantine"
    is_synthetic: bool = False
    status: str
    report: dict[str, Any] = Field(default_factory=dict)
    mapping: dict[str, Any] | None = None
    mapping_version: int | None = None
    checksum_sha256: str
    byte_size: int


class AnalysisRunCreateOut(BaseModel):
    run_id: str
    status: str
    job_id: str | None = None
    correlation_id: str | None = None


class AnalysisRunDetailOut(BaseModel):
    id: str
    workspace_id: str
    dataset_id: str | None = None
    dataset_name: str | None = None
    is_synthetic: bool = False
    status: str
    stage_label: str
    progress_pct: int
    attempt_count: int = 0
    dataset_version_id: str
    metric_version: str
    analytics_version: str = "1.0.0"
    timezone: str = "UTC"
    correlation_id: str | None = None
    filters: dict[str, Any] = Field(default_factory=dict)
    manifest: dict[str, Any] = Field(default_factory=dict)
    summary: dict[str, Any] = Field(default_factory=dict)
    filter_options: dict[str, Any] = Field(default_factory=dict)
    safe_error_code: str | None = None
    created_at: str
    started_at: str | None = None
    completed_at: str | None = None


class ReportExportOut(BaseModel):
    export_id: str
    status: str
    export_type: str
    download_url: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class KnowledgeDocCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    section_label: str = Field(default="General Runbook", min_length=2, max_length=120)
    content_text: str = Field(..., min_length=10, max_length=40000)


class KnowledgeDocOut(BaseModel):
    id: str
    workspace_id: str
    title: str
    section_label: str
    doc_version: int
    status: str
    content_sha256: str
    approved_by: str | None = None
    created_by: str
    created_at: str


class KnowledgeSearchHit(BaseModel):
    doc_id: str
    citation: str
    title: str
    section_label: str
    doc_version: int
    score: float
    excerpt: str


class RagChatMessage(BaseModel):
    role: str = Field(..., pattern="^(user|assistant)$")
    content: str = Field(..., max_length=1500)


class RagChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000)
    current_route: str = Field(default="/", max_length=200)
    workspace_id: str | None = Field(default=None, max_length=64)
    thread_id: str | None = Field(default=None, max_length=80)
    preferred_provider: str | None = Field(default=None, max_length=32)
    history: list[RagChatMessage] = Field(default_factory=list)


class RagCitationOut(BaseModel):
    doc_id: str
    title: str
    section: str
    source: str
    score: float
    excerpt: str


class RagRouteAction(BaseModel):
    label: str
    route: str


class RagChatResponse(BaseModel):
    answer: str
    intent: str
    provider: str
    model_name: str
    used_llm: bool
    refusal_triggered: bool = False
    retrieval_passes: int
    rewritten_query: str | None = None
    citations: list[RagCitationOut] = Field(default_factory=list)
    suggested_routes: list[RagRouteAction] = Field(default_factory=list)
    retrieval_trace: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
