from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pandas as pd
from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Header,
    HTTPException,
    Query,
    Response,
    UploadFile,
)
from fastapi.responses import JSONResponse
from sqlalchemy import desc, text
from sqlalchemy.orm import Session

from app.analytics.canonical import deserialize_canonical_frame
from app.analytics.process_mining import build_case_timeline, discover_process
from app.core.auth import (
    DEMO_PERSONAS,
    Actor,
    get_current_actor,
    get_optional_actor,
    sign_session_payload,
)
from app.core.config import settings
from app.core.idempotency import (
    compute_request_hash,
    lookup_idempotent_response,
    save_idempotent_response,
)
from app.core.observability import get_correlation_id
from app.core.permissions import ROLE_PERMISSIONS, require_dataset_access, require_workspace
from app.core.upload_security import inspect_upload_payload
from app.db.models import (
    AiApprovalThread,
    AiInteractionLog,
    AnalysisRun,
    AuditEvent,
    Dataset,
    DatasetVersion,
    Finding,
    ImprovementAction,
    InterventionReview,
    KnowledgeDocument,
    MappingProfile,
    Membership,
    ModelVersion,
    ReportExport,
    ScenarioRun,
    Workspace,
)
from app.db.session import get_db
from app.jobs.tasks import (
    _celery_broker_reachable,
    dispatch_analyze,
    dispatch_export,
    dispatch_validate,
    recover_stale_runs,
)
from app.modules.ai.benchmark import run_30_question_benchmark
from app.modules.ai.graph import commit_approved_action_thread
from app.modules.ai.ollama_client import check_ollama_status
from app.modules.ai.rag_chatbot import ask_project_guide_rag
from app.modules.ai.service import ask_ai_analyst
from app.modules.analysis_runs.domain import ACTIVE_RUN_STATUSES, is_terminal_run_status
from app.modules.datasets.application import build_quarantine_key, enforce_workspace_quota
from app.modules.improvements.service import (
    build_history_entry,
    compute_intervention_comparison,
    validate_status_transition,
)
from app.modules.investigation.engine import (
    generate_candidate_investigations,
    run_segment_comparison,
)
from app.modules.knowledge.service import create_knowledge_document, search_approved_knowledge
from app.modules.metrics.dictionary import METRIC_DEFINITIONS
from app.modules.prediction.service import train_and_evaluate_delay_risk
from app.modules.simulation.service import run_scenario_simulation
from app.schemas import (
    AiApprovalDecisionRequest,
    AiAskRequest,
    AiAskResponse,
    AiDecisionOut,
    AiStatusResponse,
    AiThreadOut,
    AnalysisRunCreate,
    AnalysisRunCreateOut,
    AnalysisRunDetailOut,
    DatasetReadinessOut,
    DatasetUploadOut,
    DelayRiskTrainRequest,
    DemoRoleSwitch,
    FindingCreate,
    HealthResponse,
    ImprovementActionCreate,
    ImprovementActionUpdate,
    InterventionReviewCreate,
    InvestigationRequest,
    KnowledgeDocCreate,
    KnowledgeDocOut,
    KnowledgeSearchHit,
    MappingInput,
    MappingSaveOut,
    MemberCreate,
    MemberOut,
    MemberRoleUpdate,
    MeResponse,
    RagChatRequest,
    RagChatResponse,
    ReadinessCheckDetail,
    ReadinessResponse,
    ReportExportCreate,
    ReportExportOut,
    ScenarioRunRequest,
    ShowcaseSessionOut,
    SystemGatesResponse,
    WorkspaceCreate,
    WorkspaceCreateOut,
    WorkspaceOut,
)
from app.services.audit import record_audit
from app.services.demo_seeder import seed_demo_showcase
from app.services.event_reader import inspect_source_preview
from app.services.storage import (
    create_signed_download_token,
    get_storage,
    verify_signed_download_token,
)

router = APIRouter()


def _workspace_dataset(db: Session, dataset_id: str, actor_id: str, permission: str = "read") -> Dataset:
    dataset = db.get(Dataset, dataset_id)
    require_dataset_access(db, dataset, actor_id, permission)
    return dataset


def _load_run_events(db: Session, run: AnalysisRun) -> pd.DataFrame:
    version = db.get(DatasetVersion, run.dataset_version_id)
    if not version or not version.canonical_object_key:
        raise HTTPException(status_code=409, detail="Canonical dataset artifact is unavailable.")
    return deserialize_canonical_frame(
        get_storage().get_bytes(version.canonical_object_key),
        version.canonical_object_key,
    )


def _is_run_complete(run: AnalysisRun) -> bool:
    return run.status in {"succeeded", "succeeded_with_warnings"}


def _parse_expected_version(body_version: int | None, if_match: str | None) -> int | None:
    if body_version is not None:
        return body_version
    if not if_match:
        return None
    cleaned = if_match.strip().removeprefix("W/").strip().strip('"')
    if cleaned.isdigit():
        return int(cleaned)
    raise HTTPException(status_code=400, detail="Invalid If-Match ETag header.")


@router.get("/health", response_model=HealthResponse)
def health():
    return HealthResponse(status="ok", service="opstrail-api", version=settings.APP_VERSION)


@router.get("/ready", response_model=ReadinessResponse)
def readiness_probe(db: Session = Depends(get_db)):
    db_status = "ok"
    storage_status = "ok"
    broker_status = "celery" if _celery_broker_reachable() else "inline"
    overall_ok = True

    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_status = "unavailable"
        overall_ok = False

    try:
        get_storage().exists("__ready_probe__")
    except Exception:
        storage_status = "unavailable"
        overall_ok = False

    payload = ReadinessResponse(
        status="ready" if overall_ok else "degraded",
        checks=ReadinessCheckDetail(database=db_status, storage=storage_status, broker=broker_status),
        version=settings.APP_VERSION,
    )
    if not overall_ok:
        return JSONResponse(status_code=503, content=payload.model_dump())
    return payload


@router.get("/system/gates", response_model=SystemGatesResponse)
def system_gates():
    return {
        "app_env": settings.APP_ENV,
        "auth_mode": settings.AUTH_MODE,
        "metric_version": settings.METRIC_VERSION,
        "analytics_version": settings.ANALYTICS_VERSION,
        "gates": {
            "delay_risk_prediction": settings.FEATURE_DELAY_RISK,
            "scenario_simulation": settings.FEATURE_SCENARIO_SIMULATION,
            "ai_analyst": settings.ai_is_enabled,
            "conformance_checking": settings.FEATURE_CONFORMANCE,
            "kill_switch_uploads": settings.KILL_SWITCH_UPLOADS,
            "kill_switch_exports": settings.KILL_SWITCH_EXPORTS,
            "kill_switch_ai": settings.KILL_SWITCH_AI,
        },
        "llm_provider_mode": settings.AI_PROVIDER,
        "cost_guard": settings.cost_guard_status(),
    }


@router.get("/metrics/dictionary")
def metric_dictionary():
    return list(METRIC_DEFINITIONS.values())


# --- Auth & Demo Role Switcher ---

@router.get("/auth/me", response_model=MeResponse)
def get_me(actor: Actor = Depends(get_current_actor)):
    return {
        "user_id": actor.user_id,
        "display_name": actor.display_name,
        "auth_mode": actor.auth_mode,
        "active_demo_role": actor.active_demo_role,
        "demo_role_switching_enabled": settings.APP_ENV.lower() == "development",
        "available_demo_roles": list(DEMO_PERSONAS.keys()) if settings.APP_ENV.lower() == "development" else [],
    }


@router.post("/auth/demo-role")
def switch_demo_role(payload: DemoRoleSwitch, response: Response, actor: Actor = Depends(get_current_actor)):
    if settings.APP_ENV.lower() != "development" or settings.AUTH_MODE == "oidc_jwks":
        raise HTTPException(status_code=403, detail="Demo role switching is disabled outside local development.")
    persona = DEMO_PERSONAS[payload.role]
    token = sign_session_payload(
        {
            "user_id": persona["user_id"],
            "display_name": persona["display_name"],
            "demo_role": payload.role,
        }
    )
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=False,
        max_age=86400,
    )
    return {"user_id": persona["user_id"], "display_name": persona["display_name"], "role": payload.role}


@router.post("/auth/showcase-session", response_model=ShowcaseSessionOut)
def create_showcase_session(response: Response):
    """Issue an isolated signed visitor session token in development/staging showcase deployments."""
    if settings.APP_ENV.lower() == "production" or settings.AUTH_MODE == "oidc_jwks":
        raise HTTPException(
            status_code=403,
            detail="Public showcase sessions are disabled in strict production mode.",
        )
    visitor_id = f"visitor-{uuid4().hex[:10]}"
    display_name = "Showcase Visitor"
    token = sign_session_payload(
        {
            "user_id": visitor_id,
            "display_name": display_name,
            "demo_role": "owner",
        }
    )
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="none" if settings.APP_ENV.lower() == "staging" else "lax",
        secure=settings.APP_ENV.lower() == "staging",
        max_age=86400,
    )
    return {
        "token": token,
        "user_id": visitor_id,
        "display_name": display_name,
        "auth_mode": "dev_session",
        "role": "owner",
        "expires_in": 86400,
    }


# --- Workspaces, Members & Demo Seeder ---

@router.get("/workspaces", response_model=list[WorkspaceOut])
def list_workspaces(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    actor: Actor = Depends(get_current_actor),
):
    rows = (
        db.query(Workspace, Membership.role)
        .join(Membership)
        .filter(Membership.user_id == actor.user_id, Workspace.is_deleted == False)  # noqa: E712
        .order_by(desc(Workspace.created_at))
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [
        {
            "id": w.id,
            "name": w.name,
            "process_type": w.process_type,
            "retention_days": w.retention_days,
            "role": role,
            "version": int(w.version or 1),
            "created_at": w.created_at.isoformat(),
        }
        for w, role in rows
    ]


@router.post("/workspaces", status_code=201, response_model=WorkspaceCreateOut)
def create_workspace(payload: WorkspaceCreate, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    w = Workspace(
        name=payload.name.strip(),
        process_type=payload.process_type,
        retention_days=payload.retention_days,
        created_by=actor.user_id,
    )
    db.add(w)
    db.flush()
    db.add(Membership(workspace_id=w.id, user_id=actor.user_id, role="owner"))
    record_audit(db, actor.user_id, "workspace.created", "workspace", w.id, w.id, {"process_type": w.process_type})
    db.commit()
    db.refresh(w)
    return {
        "id": w.id,
        "name": w.name,
        "process_type": w.process_type,
        "retention_days": w.retention_days,
        "version": int(w.version or 1),
        "created_at": w.created_at.isoformat(),
    }


@router.post("/workspaces/demo-showcase", status_code=201)
def create_demo_showcase(db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    if settings.APP_ENV.lower() != "development":
        raise HTTPException(status_code=403, detail="Demo showcase seeder is only available in development/demo mode.")
    return seed_demo_showcase(db, actor.user_id)


@router.get("/workspaces/{workspace_id}/overview")
def workspace_overview(workspace_id: str, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    membership = require_workspace(db, workspace_id, actor.user_id, "read")
    w = db.get(Workspace, workspace_id)
    if not w or w.is_deleted:
        raise HTTPException(status_code=404, detail="Workspace not found")
    datasets = (
        db.query(Dataset)
        .filter(Dataset.workspace_id == workspace_id, Dataset.is_deleted == False)  # noqa: E712
        .order_by(desc(Dataset.created_at))
        .all()
    )
    dataset_items = []
    for d in datasets:
        ver = db.query(DatasetVersion).filter_by(dataset_id=d.id).order_by(desc(DatasetVersion.version_number)).first()
        dataset_items.append(
            {
                "id": d.id,
                "name": d.name,
                "source_label": d.source_label,
                "source_format": d.source_format,
                "status": d.status,
                "latest_version_id": ver.id if ver else None,
                "readiness_status": ver.readiness_status if ver else None,
                "is_synthetic": ver.is_synthetic if ver else False,
                "row_count": ver.row_count if ver else None,
                "created_at": d.created_at.isoformat(),
            }
        )
    runs = (
        db.query(AnalysisRun)
        .filter_by(workspace_id=workspace_id)
        .order_by(desc(AnalysisRun.created_at))
        .limit(25)
        .all()
    )
    findings = (
        db.query(Finding)
        .filter_by(workspace_id=workspace_id)
        .order_by(desc(Finding.created_at))
        .limit(20)
        .all()
    )
    actions = (
        db.query(ImprovementAction)
        .filter_by(workspace_id=workspace_id)
        .order_by(desc(ImprovementAction.created_at))
        .limit(20)
        .all()
    )
    return {
        "workspace": {
            "id": w.id,
            "name": w.name,
            "process_type": w.process_type,
            "retention_days": w.retention_days,
            "role": membership.role,
        },
        "datasets": dataset_items,
        "runs": [
            {
                "id": r.id,
                "dataset_version_id": r.dataset_version_id,
                "status": r.status,
                "stage_label": r.stage_label,
                "progress_pct": r.progress_pct,
                "metric_version": r.metric_version,
                "case_count": (r.result_json or {}).get("summary", {}).get("case_count"),
                "created_at": r.created_at.isoformat(),
            }
            for r in runs
        ],
        "findings": [
            {
                "id": f.id,
                "run_id": f.run_id,
                "title": f.title,
                "metric_id": f.metric_id,
                "target_segment": f.target_segment,
                "created_at": f.created_at.isoformat(),
            }
            for f in findings
        ],
        "actions": [
            {
                "id": a.id,
                "title": a.title,
                "status": a.status,
                "owner_label": a.owner_label,
                "target_kpi": a.target_kpi,
                "review_date": a.review_date,
            }
            for a in actions
        ],
    }


@router.get("/workspaces/{workspace_id}/members", response_model=list[MemberOut])
def list_members(workspace_id: str, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    require_workspace(db, workspace_id, actor.user_id, "read")
    members = db.query(Membership).filter_by(workspace_id=workspace_id).all()
    return [{"id": m.id, "user_id": m.user_id, "role": m.role, "created_at": m.created_at.isoformat()} for m in members]


@router.post("/workspaces/{workspace_id}/members", status_code=201, response_model=MemberOut)
def add_member(workspace_id: str, payload: MemberCreate, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    require_workspace(db, workspace_id, actor.user_id, "manage_members")
    if payload.role not in ROLE_PERMISSIONS:
        raise HTTPException(status_code=422, detail="Invalid role.")
    existing = db.query(Membership).filter_by(workspace_id=workspace_id, user_id=payload.user_id).first()
    if existing:
        raise HTTPException(status_code=409, detail="User is already a workspace member.")
    m = Membership(workspace_id=workspace_id, user_id=payload.user_id.strip(), role=payload.role)
    db.add(m)
    record_audit(db, actor.user_id, "member.added", "membership", workspace_id, m.id, {"target_user": m.user_id, "role": m.role})
    db.commit()
    db.refresh(m)
    return {"id": m.id, "user_id": m.user_id, "role": m.role}


@router.patch("/workspaces/{workspace_id}/members/{member_id}", response_model=MemberOut)
def update_member_role(
    workspace_id: str,
    member_id: str,
    payload: MemberRoleUpdate,
    db: Session = Depends(get_db),
    actor: Actor = Depends(get_current_actor),
):
    require_workspace(db, workspace_id, actor.user_id, "manage_members")
    if payload.role not in ROLE_PERMISSIONS:
        raise HTTPException(status_code=422, detail="Invalid role.")
    m = db.get(Membership, member_id)
    if not m or m.workspace_id != workspace_id:
        raise HTTPException(status_code=404, detail="Member not found.")
    if m.role == "owner" and payload.role != "owner":
        owners = db.query(Membership).filter_by(workspace_id=workspace_id, role="owner").count()
        if owners <= 1:
            raise HTTPException(status_code=409, detail="Cannot demote the last workspace owner.")
    old_role = m.role
    m.role = payload.role
    record_audit(db, actor.user_id, "member.role_updated", "membership", workspace_id, m.id, {"old_role": old_role, "new_role": payload.role})
    db.commit()
    return {"id": m.id, "user_id": m.user_id, "role": m.role}


@router.delete("/workspaces/{workspace_id}/members/{member_id}")
def remove_member(workspace_id: str, member_id: str, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    require_workspace(db, workspace_id, actor.user_id, "manage_members")
    m = db.get(Membership, member_id)
    if not m or m.workspace_id != workspace_id:
        raise HTTPException(status_code=404, detail="Member not found.")
    if m.role == "owner":
        owners = db.query(Membership).filter_by(workspace_id=workspace_id, role="owner").count()
        if owners <= 1:
            raise HTTPException(status_code=409, detail="Cannot remove the last workspace owner.")
    db.delete(m)
    record_audit(db, actor.user_id, "member.removed", "membership", workspace_id, member_id, {"removed_user": m.user_id})
    db.commit()
    return {"status": "removed", "member_id": member_id}


@router.get("/workspaces/{workspace_id}/audit-events")
def list_audit_events(workspace_id: str, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    require_workspace(db, workspace_id, actor.user_id, "read")
    events = (
        db.query(AuditEvent)
        .filter_by(workspace_id=workspace_id)
        .order_by(desc(AuditEvent.created_at))
        .limit(100)
        .all()
    )
    return [
        {
            "id": e.id,
            "actor_id": e.actor_id,
            "event_type": e.event_type,
            "resource_type": e.resource_type,
            "resource_id": e.resource_id,
            "metadata": e.metadata_json,
            "created_at": e.created_at.isoformat(),
        }
        for e in events
    ]


@router.delete("/workspaces/{workspace_id}")
def delete_workspace(workspace_id: str, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    require_workspace(db, workspace_id, actor.user_id, "delete")
    w = db.get(Workspace, workspace_id)
    if not w or w.is_deleted:
        raise HTTPException(status_code=404, detail="Workspace not found.")
    w.is_deleted = True
    for d in db.query(Dataset).filter_by(workspace_id=workspace_id).all():
        d.is_deleted = True
    removed_objects = get_storage().delete_prefix(f"workspaces/{workspace_id}/")
    record_audit(db, actor.user_id, "workspace.deleted", "workspace", workspace_id, workspace_id, {"objects_removed": removed_objects})
    db.commit()
    return {"status": "deleted", "workspace_id": workspace_id, "objects_removed": removed_objects}


# --- Dataset Ingestion, Preview, Mapping, Readiness & Deletion ---

@router.post("/workspaces/{workspace_id}/datasets", status_code=201, response_model=DatasetUploadOut)
async def upload_dataset(
    workspace_id: str,
    file: UploadFile = File(...),
    source_label: str = Form("Uploaded event log"),
    data_period_label: str = Form(""),
    is_synthetic: bool = Form(False),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    actor: Actor = Depends(get_current_actor),
):
    if settings.KILL_SWITCH_UPLOADS:
        raise HTTPException(status_code=503, detail="Uploads are temporarily disabled by policy.")
    require_workspace(db, workspace_id, actor.user_id, "upload")
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in settings.allowed_extensions:
        raise HTTPException(status_code=400, detail="Unsupported file extension. Use CSV or XES.")
    content = await file.read(settings.MAX_UPLOAD_BYTES + 1)
    inspect_upload_payload(content, suffix)
    enforce_workspace_quota(db, workspace_id, len(content))

    checksum = hashlib.sha256(content).hexdigest()
    req_hash = compute_request_hash(
        {
            "workspace_id": workspace_id,
            "checksum": checksum,
            "source_label": source_label,
            "data_period_label": data_period_label,
            "is_synthetic": is_synthetic,
        }
    )
    cached = lookup_idempotent_response(
        db,
        actor_id=actor.user_id,
        method="POST",
        path=f"/workspaces/{workspace_id}/datasets",
        idempotency_key=idempotency_key,
        payload_hash=req_hash,
    )
    if cached:
        return JSONResponse(status_code=cached[0], content=cached[1])

    safe_filename = Path(file.filename or "event-log").name[:255]
    dataset = Dataset(
        workspace_id=workspace_id,
        name=safe_filename,
        source_label=source_label[:160],
        source_format=suffix.lstrip("."),
        created_by=actor.user_id,
        status="quarantined",
    )
    db.add(dataset)
    db.flush()

    version_id = str(uuid4())
    q_key = build_quarantine_key(workspace_id, dataset.id, version_id, suffix)
    get_storage().put_bytes(q_key, content)

    version = DatasetVersion(
        id=version_id,
        dataset_id=dataset.id,
        version_number=1,
        quarantine_object_key=q_key,
        raw_object_key=q_key,
        storage_zone="quarantine",
        checksum_sha256=checksum,
        byte_size=len(content),
        data_period_label=data_period_label[:120] or None,
        is_synthetic=is_synthetic,
        readiness_status="pending_mapping",
    )
    db.add(version)
    record_audit(
        db,
        actor.user_id,
        "dataset.uploaded",
        "dataset",
        workspace_id,
        dataset.id,
        {
            "version_id": version.id,
            "checksum": checksum,
            "byte_size": len(content),
            "source_format": dataset.source_format,
            "storage_zone": "quarantine",
        },
    )
    db.commit()
    resp_body = {
        "dataset_id": dataset.id,
        "dataset_version_id": version.id,
        "version_number": 1,
        "status": "pending_mapping",
        "storage_zone": "quarantine",
        "checksum_sha256": checksum,
        "filename": dataset.name,
    }
    save_idempotent_response(
        db,
        actor_id=actor.user_id,
        method="POST",
        path=f"/workspaces/{workspace_id}/datasets",
        idempotency_key=idempotency_key,
        payload_hash=req_hash,
        status_code=201,
        response_payload=resp_body,
    )
    return resp_body


@router.post("/datasets/{dataset_id}/versions", status_code=201, response_model=DatasetUploadOut)
async def upload_dataset_version(
    dataset_id: str,
    file: UploadFile = File(...),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    actor: Actor = Depends(get_current_actor),
):
    if settings.KILL_SWITCH_UPLOADS:
        raise HTTPException(status_code=503, detail="Uploads are temporarily disabled by policy.")
    d = _workspace_dataset(db, dataset_id, actor.user_id, "upload")
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in settings.allowed_extensions:
        raise HTTPException(status_code=400, detail="Unsupported file extension. Use CSV or XES.")
    if suffix.lstrip(".") != d.source_format:
        raise HTTPException(status_code=409, detail="A new version must use the same source format.")
    content = await file.read(settings.MAX_UPLOAD_BYTES + 1)
    inspect_upload_payload(content, suffix)
    enforce_workspace_quota(db, d.workspace_id, len(content))

    checksum = hashlib.sha256(content).hexdigest()
    req_hash = compute_request_hash({"dataset_id": dataset_id, "checksum": checksum})
    cached = lookup_idempotent_response(
        db,
        actor_id=actor.user_id,
        method="POST",
        path=f"/datasets/{dataset_id}/versions",
        idempotency_key=idempotency_key,
        payload_hash=req_hash,
    )
    if cached:
        return JSONResponse(status_code=cached[0], content=cached[1])

    latest = db.query(DatasetVersion).filter_by(dataset_id=d.id).order_by(desc(DatasetVersion.version_number)).first()
    version_number = (latest.version_number + 1) if latest else 1
    version_id = str(uuid4())
    q_key = build_quarantine_key(d.workspace_id, d.id, version_id, suffix)
    get_storage().put_bytes(q_key, content)

    version = DatasetVersion(
        id=version_id,
        dataset_id=d.id,
        version_number=version_number,
        quarantine_object_key=q_key,
        raw_object_key=q_key,
        storage_zone="quarantine",
        checksum_sha256=checksum,
        byte_size=len(content),
        readiness_status="pending_mapping",
    )
    db.add(version)
    d.status = "quarantined"
    record_audit(
        db,
        actor.user_id,
        "dataset.version_uploaded",
        "dataset",
        d.workspace_id,
        d.id,
        {
            "version_id": version.id,
            "version_number": version_number,
            "checksum": checksum,
            "byte_size": len(content),
            "storage_zone": "quarantine",
        },
    )
    db.commit()
    resp_body = {
        "dataset_id": d.id,
        "dataset_version_id": version.id,
        "version_number": version_number,
        "status": "pending_mapping",
        "storage_zone": "quarantine",
        "checksum_sha256": checksum,
        "filename": d.name,
    }
    save_idempotent_response(
        db,
        actor_id=actor.user_id,
        method="POST",
        path=f"/datasets/{dataset_id}/versions",
        idempotency_key=idempotency_key,
        payload_hash=req_hash,
        status_code=201,
        response_payload=resp_body,
    )
    return resp_body


@router.get("/datasets/{dataset_id}")
def get_dataset(dataset_id: str, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    d = _workspace_dataset(db, dataset_id, actor.user_id)
    latest = db.query(DatasetVersion).filter_by(dataset_id=d.id).order_by(desc(DatasetVersion.version_number)).first()
    return {
        "id": d.id,
        "workspace_id": d.workspace_id,
        "name": d.name,
        "source_label": d.source_label,
        "source_format": d.source_format,
        "status": d.status,
        "latest_version_id": latest.id if latest else None,
    }


@router.get("/datasets/{dataset_id}/preview")
def dataset_preview(dataset_id: str, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    d = _workspace_dataset(db, dataset_id, actor.user_id, "read")
    v = db.query(DatasetVersion).filter_by(dataset_id=d.id).order_by(desc(DatasetVersion.version_number)).first()
    if not v:
        raise HTTPException(status_code=404, detail="Dataset version not found")
    source_key = v.quarantine_object_key or v.raw_object_key
    raw = get_storage().get_bytes(source_key)
    try:
        preview = inspect_source_preview(raw, d.source_format)
    except RuntimeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"dataset_id": d.id, "dataset_version_id": v.id, "storage_zone": v.storage_zone, **preview}


@router.get("/datasets/{dataset_id}/readiness", response_model=DatasetReadinessOut)
def readiness(dataset_id: str, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    d = _workspace_dataset(db, dataset_id, actor.user_id)
    v = db.query(DatasetVersion).filter_by(dataset_id=d.id).order_by(desc(DatasetVersion.version_number)).first()
    if not v:
        raise HTTPException(status_code=404, detail="Dataset version not found")
    m = db.get(MappingProfile, v.mapping_profile_id) if v.mapping_profile_id else None
    return {
        "dataset_id": d.id,
        "workspace_id": d.workspace_id,
        "dataset_version_id": v.id,
        "version_number": v.version_number,
        "dataset_name": d.name,
        "source_label": d.source_label,
        "source_format": d.source_format,
        "storage_zone": v.storage_zone,
        "is_synthetic": v.is_synthetic,
        "status": v.readiness_status,
        "report": v.readiness_json or {},
        "mapping": m.profile_json if m else None,
        "mapping_version": m.version if m else v.mapping_version,
        "checksum_sha256": v.checksum_sha256,
        "byte_size": v.byte_size,
    }


@router.put("/datasets/{dataset_id}/mapping", response_model=MappingSaveOut)
def save_mapping(
    dataset_id: str,
    payload: MappingInput,
    if_match: str | None = Header(default=None, alias="If-Match"),
    db: Session = Depends(get_db),
    actor: Actor = Depends(get_current_actor),
):
    d = _workspace_dataset(db, dataset_id, actor.user_id, "map")
    v = db.query(DatasetVersion).filter_by(dataset_id=d.id).order_by(desc(DatasetVersion.version_number)).first()
    if not v:
        raise HTTPException(status_code=404, detail="Dataset version not found")
    if not payload.confirm_activity_semantics:
        raise HTTPException(status_code=422, detail="Confirm that the mapped activity field represents the process activity.")
    if not payload.confirm_timezone:
        raise HTTPException(status_code=422, detail="Confirm the timezone semantics before validating timestamps.")

    existing_profile = db.get(MappingProfile, v.mapping_profile_id) if v.mapping_profile_id else None
    expected_ver = _parse_expected_version(payload.expected_version, if_match)
    if existing_profile and expected_ver is not None and int(existing_profile.version) != expected_ver:
        raise HTTPException(
            status_code=409,
            detail=f"Mapping profile conflict: expected version {expected_ver}, current version is {existing_profile.version}.",
        )
    next_version = (int(existing_profile.version) + 1) if existing_profile else 1

    mapping_data = payload.model_dump(exclude_none=True)
    profile_keys = [
        "case_id",
        "activity",
        "timestamp",
        "event_id",
        "lifecycle",
        "activity_instance_id",
        "resource",
        "queue",
        "previous_queue",
        "status",
        "outcome",
        "priority",
        "category",
        "channel",
        "created_at",
        "due_at",
        "resolved_at",
        "sla_paused_minutes",
        "sla_policy_id",
        "calendar_id",
        "timezone",
        "confirm_timezone",
    ]
    p = MappingProfile(
        dataset_version_id=v.id,
        profile_json={k: mapping_data[k] for k in profile_keys if k in mapping_data},
        activity_aliases_json=payload.activity_aliases,
        privacy_exclusions_json=payload.privacy_exclusions,
        confirmed_semantics={"activity": True, "timezone": True, "timezone_name": payload.timezone},
        version=next_version,
        created_by=actor.user_id,
    )
    db.add(p)
    db.flush()
    v.mapping_profile_id = p.id
    v.mapping_version = next_version
    v.readiness_status = "validating"
    d.status = "validating"
    record_audit(
        db,
        actor.user_id,
        "dataset.mapping_saved",
        "dataset",
        d.workspace_id,
        d.id,
        {"version_id": v.id, "mapping_id": p.id, "mapping_version": next_version},
    )
    db.commit()

    job_id = dispatch_validate(db, v.id)
    db.refresh(v)
    return {
        "dataset_id": d.id,
        "dataset_version_id": v.id,
        "mapping_profile_id": p.id,
        "mapping_version": next_version,
        "status": v.readiness_status,
        "storage_zone": v.storage_zone,
        "job_id": job_id,
    }


@router.delete("/datasets/{dataset_id}")
def delete_dataset(dataset_id: str, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    d = _workspace_dataset(db, dataset_id, actor.user_id, "delete")
    d.is_deleted = True
    storage = get_storage()
    removed_objects = storage.delete_prefix(f"workspaces/{d.workspace_id}/datasets/{d.id}/")
    removed_objects += storage.delete_prefix(f"workspaces/{d.workspace_id}/quarantine/{d.id}/")
    version_ids = [v.id for v in db.query(DatasetVersion).filter_by(dataset_id=d.id).all()]
    if version_ids:
        run_ids = [r.id for r in db.query(AnalysisRun).filter(AnalysisRun.dataset_version_id.in_(version_ids)).all()]
        if run_ids:
            for exp in db.query(ReportExport).filter(ReportExport.run_id.in_(run_ids)).all():
                if exp.object_key:
                    storage.delete(exp.object_key)
                exp.status = "deleted"
            for r in db.query(AnalysisRun).filter(AnalysisRun.id.in_(run_ids)).all():
                if r.status in ACTIVE_RUN_STATUSES:
                    r.status = "cancelled"
    record_audit(db, actor.user_id, "dataset.deleted", "dataset", d.workspace_id, d.id, {"objects_removed": removed_objects})
    db.commit()
    return {"status": "deleted", "dataset_id": d.id, "objects_removed": removed_objects}


# --- Analysis Runs, Process Map, KPIs, Variants & Case Timelines ---

@router.post("/analysis-runs", status_code=202, response_model=AnalysisRunCreateOut)
def create_analysis_run(
    payload: AnalysisRunCreate,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    actor: Actor = Depends(get_current_actor),
):
    v = db.get(DatasetVersion, payload.dataset_version_id)
    if not v:
        raise HTTPException(status_code=404, detail="Dataset version not found")
    d = db.get(Dataset, v.dataset_id)
    require_dataset_access(db, d, actor.user_id, "run")
    if v.readiness_status not in {"ready", "ready_with_caveats"} or not v.canonical_object_key:
        raise HTTPException(status_code=409, detail="Dataset is not ready for analysis")

    req_hash = compute_request_hash(payload.model_dump())
    cached = lookup_idempotent_response(
        db,
        actor_id=actor.user_id,
        method="POST",
        path="/analysis-runs",
        idempotency_key=idempotency_key,
        payload_hash=req_hash,
    )
    if cached:
        return JSONResponse(status_code=cached[0], content=cached[1])

    mapping = db.get(MappingProfile, v.mapping_profile_id) if v.mapping_profile_id else None
    tz_name = str((mapping.profile_json or {}).get("timezone", "UTC")) if mapping else "UTC"
    corr_id = get_correlation_id() or None

    run = AnalysisRun(
        workspace_id=d.workspace_id,
        dataset_version_id=v.id,
        mapping_profile_id=v.mapping_profile_id,
        status="queued",
        stage_label="queued",
        progress_pct=5,
        correlation_id=corr_id,
        metric_version=payload.metric_version or settings.METRIC_VERSION,
        analytics_version=settings.ANALYTICS_VERSION,
        timezone=tz_name,
        filters_json=payload.filters,
        created_by=actor.user_id,
        manifest_json={
            "source_checksum": v.checksum_sha256,
            "dataset_version_id": v.id,
            "mapping_profile_id": v.mapping_profile_id,
            "mapping_version": v.mapping_version or (mapping.version if mapping else 1),
            "validation_version": v.validation_version or "1.0.0",
            "analytics_package_version": settings.ANALYTICS_VERSION,
            "timezone": tz_name,
        },
    )
    db.add(run)
    db.flush()
    record_audit(db, actor.user_id, "analysis_run.created", "analysis_run", d.workspace_id, run.id, {"dataset_version_id": v.id})
    db.commit()

    job_id = dispatch_analyze(db, run.id)
    db.refresh(run)
    run.job_id = job_id
    db.commit()
    resp_body = {
        "run_id": run.id,
        "status": run.status,
        "job_id": job_id,
        "correlation_id": run.correlation_id,
    }
    save_idempotent_response(
        db,
        actor_id=actor.user_id,
        method="POST",
        path="/analysis-runs",
        idempotency_key=idempotency_key,
        payload_hash=req_hash,
        status_code=202,
        response_payload=resp_body,
    )
    return resp_body


@router.get("/analysis-runs/{run_id}", response_model=AnalysisRunDetailOut)
def get_run(run_id: str, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    run = db.get(AnalysisRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    require_workspace(db, run.workspace_id, actor.user_id, "read")
    version = db.get(DatasetVersion, run.dataset_version_id)
    dataset = db.get(Dataset, version.dataset_id) if version else None
    return {
        "id": run.id,
        "workspace_id": run.workspace_id,
        "dataset_id": dataset.id if dataset else None,
        "dataset_name": dataset.name if dataset else None,
        "is_synthetic": version.is_synthetic if version else False,
        "status": run.status,
        "stage_label": run.stage_label,
        "progress_pct": run.progress_pct,
        "attempt_count": int(run.attempt_count or 0),
        "dataset_version_id": run.dataset_version_id,
        "metric_version": run.metric_version,
        "analytics_version": run.analytics_version,
        "timezone": run.timezone,
        "correlation_id": run.correlation_id,
        "filters": run.filters_json,
        "manifest": run.manifest_json,
        "summary": (run.result_json or {}).get("summary", {}),
        "filter_options": (run.result_json or {}).get("filter_options", {}),
        "safe_error_code": run.safe_error_code,
        "created_at": run.created_at.isoformat(),
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
    }


@router.post("/analysis-runs/{run_id}/cancel")
def cancel_run(run_id: str, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    run = db.get(AnalysisRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    require_workspace(db, run.workspace_id, actor.user_id, "run")
    if is_terminal_run_status(run.status):
        raise HTTPException(status_code=409, detail=f"Run is already '{run.status}'.")
    run.status = "cancelled"
    run.stage_label = "cancelled"
    run.completed_at = datetime.now(timezone.utc)
    record_audit(db, actor.user_id, "analysis_run.cancelled", "analysis_run", run.workspace_id, run.id, {})
    db.commit()
    return {"id": run.id, "status": run.status}


@router.post("/analysis-runs/{run_id}/retry", response_model=AnalysisRunCreateOut)
def retry_run(run_id: str, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    run = db.get(AnalysisRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    require_workspace(db, run.workspace_id, actor.user_id, "run")
    if run.status not in {"failed", "cancelled"}:
        raise HTTPException(status_code=409, detail="Only failed or cancelled runs can be retried.")
    run.status = "queued"
    run.stage_label = "queued"
    run.progress_pct = 5
    run.safe_error_code = None
    run.completed_at = None
    record_audit(db, actor.user_id, "analysis_run.retried", "analysis_run", run.workspace_id, run.id, {})
    db.commit()
    job_id = dispatch_analyze(db, run.id)
    db.refresh(run)
    run.job_id = job_id
    db.commit()
    return {
        "run_id": run.id,
        "status": run.status,
        "job_id": job_id,
        "correlation_id": run.correlation_id,
    }


@router.post("/workspaces/{workspace_id}/runs/recover-stale")
def recover_workspace_stale_runs(workspace_id: str, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    require_workspace(db, workspace_id, actor.user_id, "run")
    recovered = recover_stale_runs(db, workspace_id)
    record_audit(db, actor.user_id, "analysis_run.stale_recovered", "workspace", workspace_id, workspace_id, {"recovered_count": recovered})
    db.commit()
    return {"workspace_id": workspace_id, "recovered_count": recovered}


def _get_filtered_or_cached_result(
    db: Session,
    run: AnalysisRun,
    priority: str | None = None,
    category: str | None = None,
    queue: str | None = None,
    channel: str | None = None,
    case_status: str | None = None,
) -> dict:
    filters = {k: v for k, v in {"priority": priority, "category": category, "queue": queue, "channel": channel, "case_status": case_status}.items() if v}
    if not filters:
        return run.result_json or {}
    events = _load_run_events(db, run)
    return discover_process(events, filters=filters)


@router.get("/analysis-runs/{run_id}/process")
def get_process(
    run_id: str,
    priority: str | None = None,
    category: str | None = None,
    queue: str | None = None,
    channel: str | None = None,
    case_status: str | None = None,
    db: Session = Depends(get_db),
    actor: Actor = Depends(get_current_actor),
):
    run = db.get(AnalysisRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    require_workspace(db, run.workspace_id, actor.user_id, "read")
    if not _is_run_complete(run):
        raise HTTPException(status_code=409, detail="Run results are not ready")
    res = _get_filtered_or_cached_result(db, run, priority, category, queue, channel, case_status)
    return {
        **res.get("process", {}),
        "summary": res.get("summary", {}),
        "filter_options": (run.result_json or {}).get("filter_options", {}),
    }


@router.get("/analysis-runs/{run_id}/metrics")
def get_metrics(
    run_id: str,
    priority: str | None = None,
    category: str | None = None,
    queue: str | None = None,
    channel: str | None = None,
    include_charts: bool = False,
    db: Session = Depends(get_db),
    actor: Actor = Depends(get_current_actor),
):
    run = db.get(AnalysisRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    require_workspace(db, run.workspace_id, actor.user_id, "read")
    if not _is_run_complete(run):
        raise HTTPException(status_code=409, detail="Run results are not ready")
    res = _get_filtered_or_cached_result(db, run, priority, category, queue, channel)
    if include_charts:
        return {
            "metrics": res.get("metrics", []),
            "charts": res.get("charts", {}),
            "summary": res.get("summary", {}),
        }
    return res.get("metrics", [])


@router.get("/analysis-runs/{run_id}/variants")
def get_variants(
    run_id: str,
    priority: str | None = None,
    category: str | None = None,
    queue: str | None = None,
    include_cases: bool = False,
    db: Session = Depends(get_db),
    actor: Actor = Depends(get_current_actor),
):
    run = db.get(AnalysisRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    require_workspace(db, run.workspace_id, actor.user_id, "read")
    if not _is_run_complete(run):
        raise HTTPException(status_code=409, detail="Run results are not ready")
    res = _get_filtered_or_cached_result(db, run, priority, category, queue)
    if include_cases:
        return {"variants": res.get("variants", []), "cases": res.get("case_summaries", [])}
    return res.get("variants", [])


@router.get("/analysis-runs/{run_id}/cases/{case_ref}/timeline")
def case_timeline(run_id: str, case_ref: str, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    run = db.get(AnalysisRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    require_workspace(db, run.workspace_id, actor.user_id, "read")
    frame = _load_run_events(db, run)
    sub = frame[frame.case_ref == case_ref]
    if sub.empty:
        raise HTTPException(status_code=404, detail="Case not found")
    return {
        "case_ref": case_ref,
        "case_id": str(sub.case_id_masked.iloc[0]),
        "events": build_case_timeline(frame, case_ref),
    }


# --- Investigations & Findings ---

@router.post("/investigations")
def run_investigation(payload: InvestigationRequest, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    run = db.get(AnalysisRun, payload.run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    require_workspace(db, run.workspace_id, actor.user_id, "investigate")
    if not _is_run_complete(run):
        raise HTTPException(status_code=409, detail="Analysis run must be ready.")
    events = _load_run_events(db, run)
    try:
        res = run_segment_comparison(
            events,
            outcome_metric=payload.outcome_metric,
            dimension=payload.dimension,
            target_value=payload.target_value,
            reference_value=payload.reference_value,
            filters=payload.filters,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return res


@router.get("/analysis-runs/{run_id}/investigation-candidates")
def list_investigation_candidates(run_id: str, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    run = db.get(AnalysisRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    require_workspace(db, run.workspace_id, actor.user_id, "read")
    if not _is_run_complete(run):
        raise HTTPException(status_code=409, detail="Analysis run must be ready.")
    events = _load_run_events(db, run)
    return {"run_id": run.id, "candidates": generate_candidate_investigations(events)}


@router.get("/analysis-runs/{run_id}/findings")
def list_run_findings(run_id: str, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    run = db.get(AnalysisRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    require_workspace(db, run.workspace_id, actor.user_id, "read")
    rows = db.query(Finding).filter_by(run_id=run.id).order_by(desc(Finding.created_at)).all()
    return [
        {
            "id": f.id,
            "run_id": f.run_id,
            "title": f.title,
            "summary": f.summary,
            "metric_id": f.metric_id,
            "target_segment": f.target_segment,
            "reference_segment": f.reference_segment,
            "comparison": f.comparison_json,
            "evidence": f.evidence_json,
            "limitations": f.limitations_json,
            "created_at": f.created_at.isoformat(),
        }
        for f in rows
    ]


@router.get("/findings/{finding_id}")
def get_finding(finding_id: str, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    f = db.get(Finding, finding_id)
    if not f:
        raise HTTPException(status_code=404, detail="Finding not found")
    require_workspace(db, f.workspace_id, actor.user_id, "read")
    return {
        "id": f.id,
        "workspace_id": f.workspace_id,
        "run_id": f.run_id,
        "finding_type": f.finding_type,
        "metric_id": f.metric_id,
        "metric_version": f.metric_version,
        "target_segment": f.target_segment,
        "reference_segment": f.reference_segment,
        "title": f.title,
        "summary": f.summary,
        "comparison": f.comparison_json,
        "evidence": f.evidence_json,
        "evidence_snapshot": f.evidence_snapshot_json,
        "limitations": f.limitations_json,
        "created_at": f.created_at.isoformat(),
    }


@router.post("/findings", status_code=201)
def create_finding(
    payload: FindingCreate,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    actor: Actor = Depends(get_current_actor),
):
    run = db.get(AnalysisRun, payload.run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    require_workspace(db, run.workspace_id, actor.user_id, "investigate")

    req_hash = compute_request_hash(payload.model_dump())
    cached = lookup_idempotent_response(
        db,
        actor_id=actor.user_id,
        method="POST",
        path="/findings",
        idempotency_key=idempotency_key,
        payload_hash=req_hash,
    )
    if cached:
        return JSONResponse(status_code=cached[0], content=cached[1])

    item = Finding(
        workspace_id=run.workspace_id,
        run_id=run.id,
        finding_type=payload.finding_type,
        metric_id=payload.metric_id,
        metric_version=run.metric_version,
        target_segment=payload.target_segment,
        reference_segment=payload.reference_segment,
        title=payload.title,
        summary=payload.summary,
        comparison_json=payload.comparison,
        evidence_json=payload.evidence,
        evidence_snapshot_json={"run_signature": run.run_signature, "dataset_version_id": run.dataset_version_id},
        limitations_json=payload.limitations,
        created_by=actor.user_id,
    )
    db.add(item)
    db.flush()
    record_audit(db, actor.user_id, "finding.created", "finding", run.workspace_id, item.id, {"run_id": run.id})
    db.commit()
    db.refresh(item)
    resp_body = {"id": item.id, "title": item.title, "run_id": item.run_id}
    save_idempotent_response(
        db,
        actor_id=actor.user_id,
        method="POST",
        path="/findings",
        idempotency_key=idempotency_key,
        payload_hash=req_hash,
        status_code=201,
        response_payload=resp_body,
    )
    return resp_body


# --- Improvement Actions & Intervention Reviews ---

@router.post("/improvement-actions", status_code=201)
def create_action(
    payload: ImprovementActionCreate,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    actor: Actor = Depends(get_current_actor),
):
    finding = db.get(Finding, payload.finding_id) if payload.finding_id else None
    if not finding:
        raise HTTPException(status_code=422, detail="A reviewed finding_id is required to create an action")
    require_workspace(db, finding.workspace_id, actor.user_id, "action_write")

    req_hash = compute_request_hash(payload.model_dump())
    cached = lookup_idempotent_response(
        db,
        actor_id=actor.user_id,
        method="POST",
        path="/improvement-actions",
        idempotency_key=idempotency_key,
        payload_hash=req_hash,
    )
    if cached:
        return JSONResponse(status_code=cached[0], content=cached[1])

    item = ImprovementAction(
        workspace_id=finding.workspace_id,
        finding_id=finding.id,
        title=payload.title,
        hypothesis=payload.hypothesis,
        owner_label=payload.owner_label,
        team_label=payload.team_label,
        target_kpi=payload.target_kpi,
        metric_id=payload.metric_id,
        baseline_value=payload.baseline_value,
        target_value=payload.target_value,
        priority=payload.priority,
        effort_estimate=payload.effort_estimate,
        controllability=payload.controllability,
        status="draft",
        status_history_json=[build_history_entry(actor.user_id, "new", "draft", "Created from reviewed finding")],
        due_date=payload.due_date,
        review_date=payload.review_date,
        intervention_note=payload.intervention_note,
        version=1,
        created_by=actor.user_id,
    )
    db.add(item)
    db.flush()
    record_audit(db, actor.user_id, "improvement_action.created", "improvement_action", finding.workspace_id, item.id, {"finding_id": finding.id})
    db.commit()
    db.refresh(item)
    resp_body = {"id": item.id, "title": item.title, "status": item.status, "version": int(item.version or 1)}
    save_idempotent_response(
        db,
        actor_id=actor.user_id,
        method="POST",
        path="/improvement-actions",
        idempotency_key=idempotency_key,
        payload_hash=req_hash,
        status_code=201,
        response_payload=resp_body,
    )
    return resp_body


@router.get("/workspaces/{workspace_id}/improvement-actions")
def list_actions(
    workspace_id: str,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    actor: Actor = Depends(get_current_actor),
):
    require_workspace(db, workspace_id, actor.user_id, "read")
    rows = (
        db.query(ImprovementAction)
        .filter_by(workspace_id=workspace_id)
        .order_by(desc(ImprovementAction.created_at))
        .offset(offset)
        .limit(limit)
        .all()
    )
    items = []
    for x in rows:
        reviews = db.query(InterventionReview).filter_by(action_id=x.id).order_by(desc(InterventionReview.created_at)).all()
        items.append(
            {
                "id": x.id,
                "finding_id": x.finding_id,
                "title": x.title,
                "status": x.status,
                "version": int(x.version or 1),
                "owner_label": x.owner_label,
                "team_label": x.team_label,
                "target_kpi": x.target_kpi,
                "metric_id": x.metric_id,
                "baseline_value": x.baseline_value,
                "target_value": x.target_value,
                "priority": x.priority,
                "effort_estimate": x.effort_estimate,
                "controllability": x.controllability,
                "due_date": x.due_date,
                "review_date": x.review_date,
                "hypothesis": x.hypothesis,
                "intervention_note": x.intervention_note,
                "status_history": x.status_history_json,
                "reviews": [
                    {
                        "id": r.id,
                        "follow_up_run_id": r.follow_up_run_id,
                        "comparison": r.comparison_json,
                        "limitations": r.limitations_json,
                        "notes": r.notes,
                        "created_at": r.created_at.isoformat(),
                    }
                    for r in reviews
                ],
            }
        )
    return items


@router.patch("/improvement-actions/{action_id}")
def update_action(
    action_id: str,
    payload: ImprovementActionUpdate,
    if_match: str | None = Header(default=None, alias="If-Match"),
    db: Session = Depends(get_db),
    actor: Actor = Depends(get_current_actor),
):
    item = db.get(ImprovementAction, action_id)
    if not item:
        raise HTTPException(status_code=404, detail="Action not found")
    require_workspace(db, item.workspace_id, actor.user_id, "action_write")
    data = payload.model_dump(exclude_unset=True)
    expected_ver = _parse_expected_version(data.pop("expected_version", None), if_match)
    current_ver = int(item.version or 1)
    if expected_ver is not None and expected_ver != current_ver:
        raise HTTPException(
            status_code=409,
            detail=f"Action version conflict: expected {expected_ver}, current version is {current_ver}.",
        )
    reason = data.pop("reason", None)
    if data.get("status"):
        try:
            validate_status_transition(item.status, data["status"], reason=reason)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        history = list(item.status_history_json or [])
        history.append(build_history_entry(actor.user_id, item.status, data["status"], reason))
        item.status_history_json = history
    for k, v in data.items():
        setattr(item, k, v)
    item.version = current_ver + 1
    record_audit(
        db,
        actor.user_id,
        "improvement_action.updated",
        "improvement_action",
        item.workspace_id,
        item.id,
        {"changed_fields": list(data.keys()), "version": item.version},
    )
    db.commit()
    return {"id": item.id, "status": item.status, "version": item.version}


@router.post("/intervention-reviews", status_code=201)
def create_intervention_review(
    payload: InterventionReviewCreate,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    actor: Actor = Depends(get_current_actor),
):
    action = db.get(ImprovementAction, payload.action_id)
    run = db.get(AnalysisRun, payload.follow_up_run_id)
    if not action or not run or action.workspace_id != run.workspace_id:
        raise HTTPException(status_code=404, detail="Action or follow-up run not found")
    require_workspace(db, action.workspace_id, actor.user_id, "action_write")
    if not _is_run_complete(run):
        raise HTTPException(status_code=409, detail="Follow-up analysis run must be succeeded")

    req_hash = compute_request_hash(payload.model_dump())
    cached = lookup_idempotent_response(
        db,
        actor_id=actor.user_id,
        method="POST",
        path="/intervention-reviews",
        idempotency_key=idempotency_key,
        payload_hash=req_hash,
    )
    if cached:
        return JSONResponse(status_code=cached[0], content=cached[1])

    comparison = payload.comparison
    limitations = payload.limitations
    baseline_run_id = payload.baseline_run_id
    if not comparison and action.finding_id:
        finding = db.get(Finding, action.finding_id)
        if finding:
            baseline_run_id = baseline_run_id or finding.run_id
            base_run = db.get(AnalysisRun, baseline_run_id)
            if base_run and _is_run_complete(base_run):
                comp, lim = compute_intervention_comparison(
                    baseline_result=base_run.result_json or {},
                    followup_result=run.result_json or {},
                    metric_id=action.metric_id or "M06",
                )
                comparison = comp
                limitations = {"items": lim}

    item = InterventionReview(
        workspace_id=action.workspace_id,
        action_id=action.id,
        baseline_run_id=baseline_run_id,
        follow_up_run_id=run.id,
        comparison_json=comparison,
        limitations_json=limitations,
        notes=payload.notes,
        reviewed_by=actor.user_id,
    )
    db.add(item)
    db.flush()
    record_audit(
        db,
        actor.user_id,
        "intervention_review.created",
        "intervention_review",
        action.workspace_id,
        item.id,
        {"action_id": action.id, "follow_up_run_id": run.id},
    )
    db.commit()
    resp_body = {
        "id": item.id,
        "action_id": item.action_id,
        "follow_up_run_id": item.follow_up_run_id,
        "comparison": comparison,
    }
    save_idempotent_response(
        db,
        actor_id=actor.user_id,
        method="POST",
        path="/intervention-reviews",
        idempotency_key=idempotency_key,
        payload_hash=req_hash,
        status_code=201,
        response_payload=resp_body,
    )
    return resp_body


# --- Reporting & Signed Downloads ---

@router.post("/reports", status_code=202, response_model=ReportExportOut)
def create_report(
    payload: ReportExportCreate,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    actor: Actor = Depends(get_current_actor),
):
    if settings.KILL_SWITCH_EXPORTS:
        raise HTTPException(status_code=503, detail="Exports are temporarily disabled by policy.")
    run = db.get(AnalysisRun, payload.run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    require_workspace(db, run.workspace_id, actor.user_id, "export")
    if not _is_run_complete(run):
        raise HTTPException(status_code=409, detail="Run must be completed before exporting.")

    req_hash = compute_request_hash(payload.model_dump())
    cached = lookup_idempotent_response(
        db,
        actor_id=actor.user_id,
        method="POST",
        path="/reports",
        idempotency_key=idempotency_key,
        payload_hash=req_hash,
    )
    if cached:
        return JSONResponse(status_code=cached[0], content=cached[1])

    exp = ReportExport(
        workspace_id=run.workspace_id,
        run_id=run.id,
        export_type=payload.export_type,
        status="queued",
        created_by=actor.user_id,
    )
    db.add(exp)
    db.flush()
    record_audit(db, actor.user_id, "export.requested", "report_export", run.workspace_id, exp.id, {"export_type": exp.export_type, "run_id": run.id})
    db.commit()

    dispatch_export(db, exp.id)
    db.refresh(exp)
    token = create_signed_download_token(exp.id, exp.workspace_id)
    resp_body = {
        "export_id": exp.id,
        "status": exp.status,
        "export_type": exp.export_type,
        "download_url": f"{settings.API_V1_PREFIX}/reports/{exp.id}/download?token={token}",
        "metadata": exp.metadata_json,
    }
    save_idempotent_response(
        db,
        actor_id=actor.user_id,
        method="POST",
        path="/reports",
        idempotency_key=idempotency_key,
        payload_hash=req_hash,
        status_code=202,
        response_payload=resp_body,
    )
    return resp_body


@router.get("/workspaces/{workspace_id}/reports")
def list_reports(workspace_id: str, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    require_workspace(db, workspace_id, actor.user_id, "read")
    rows = db.query(ReportExport).filter_by(workspace_id=workspace_id).order_by(desc(ReportExport.created_at)).limit(50).all()
    return [
        {
            "id": r.id,
            "run_id": r.run_id,
            "export_type": r.export_type,
            "status": r.status,
            "metadata": r.metadata_json,
            "expires_at": r.expires_at.isoformat() if r.expires_at else None,
            "created_at": r.created_at.isoformat(),
            "download_url": f"{settings.API_V1_PREFIX}/reports/{r.id}/download?token={create_signed_download_token(r.id, r.workspace_id)}"
            if r.status == "ready"
            else None,
        }
        for r in rows
    ]


@router.get("/reports/{export_id}")
def get_report_status(export_id: str, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    exp = db.get(ReportExport, export_id)
    if not exp:
        raise HTTPException(status_code=404, detail="Export not found")
    require_workspace(db, exp.workspace_id, actor.user_id, "read")
    token = create_signed_download_token(exp.id, exp.workspace_id) if exp.status == "ready" else None
    return {
        "id": exp.id,
        "run_id": exp.run_id,
        "export_type": exp.export_type,
        "status": exp.status,
        "metadata": exp.metadata_json,
        "download_url": f"{settings.API_V1_PREFIX}/reports/{exp.id}/download?token={token}" if token else None,
    }


@router.get("/reports/{export_id}/download")
def download_report(
    export_id: str,
    token: str = Query(...),
    db: Session = Depends(get_db),
    actor: Actor = Depends(get_current_actor),
):
    exp = db.get(ReportExport, export_id)
    if not exp or exp.status != "ready" or not exp.object_key:
        raise HTTPException(status_code=404, detail="Export artifact not available")
    # Re-check membership and export permission at download time (Security §5 & §9.1)
    require_workspace(db, exp.workspace_id, actor.user_id, "export")
    if exp.expires_at:
        exp_dt = exp.expires_at if exp.expires_at.tzinfo else exp.expires_at.replace(tzinfo=timezone.utc)
        if exp_dt < datetime.now(timezone.utc):
            raise HTTPException(status_code=410, detail="Export has expired; regenerate from run.")
    if not verify_signed_download_token(token, exp.id, exp.workspace_id):
        raise HTTPException(status_code=403, detail="Invalid or expired download token.")

    data = get_storage().get_bytes(exp.object_key)
    filename = (exp.metadata_json or {}).get("filename", f"opstrail_export_{exp.id[:8]}.bin")
    media_type = (
        "application/pdf"
        if filename.endswith(".pdf")
        else ("text/csv; charset=utf-8" if filename.endswith(".csv") else "application/json")
    )
    record_audit(db, actor.user_id, "export.downloaded", "report_export", exp.workspace_id, exp.id, {"filename": filename})
    db.commit()
    return Response(
        content=data,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# --- P1 Gated Modules: Delay-Risk Prediction, SimPy Simulation & Evidence-Grounded AI Analyst ---

@router.post("/prediction/train")
def train_delay_risk(payload: DelayRiskTrainRequest, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    if not settings.FEATURE_DELAY_RISK:
        raise HTTPException(status_code=403, detail="Delay-risk prediction is disabled by feature gate.")
    run = db.get(AnalysisRun, payload.run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    require_workspace(db, run.workspace_id, actor.user_id, "use_prediction")
    events = _load_run_events(db, run)
    res = train_and_evaluate_delay_risk(events, checkpoint_hours=payload.checkpoint_hours)
    if res.get("status") == "blocked":
        raise HTTPException(status_code=422, detail=res.get("reason"))

    mv = ModelVersion(
        workspace_id=run.workspace_id,
        run_id=run.id,
        target_name=res["target_name"],
        prediction_point=res["prediction_point"],
        algorithm=res["algorithm"],
        status=res["status"],
        leakage_audit_passed=res["leakage_audit_passed"],
        beats_baseline=res["beats_baseline"],
        pr_auc=res["pr_auc"],
        evaluation_json=res["evaluation"],
        model_card_json=res["model_card"],
        queue_scores_json=res["queue_scores"],
        created_by=actor.user_id,
    )
    db.add(mv)
    db.flush()
    record_audit(db, actor.user_id, "prediction.trained", "model_version", run.workspace_id, mv.id, {"pr_auc": mv.pr_auc, "beats_baseline": mv.beats_baseline})
    db.commit()
    db.refresh(mv)
    return {"model_id": mv.id, **res}


@router.get("/analysis-runs/{run_id}/prediction")
def get_run_prediction(run_id: str, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    if not settings.FEATURE_DELAY_RISK:
        raise HTTPException(status_code=403, detail="Delay-risk prediction is disabled by feature gate.")
    run = db.get(AnalysisRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    require_workspace(db, run.workspace_id, actor.user_id, "read")
    mv = db.query(ModelVersion).filter_by(run_id=run.id).order_by(desc(ModelVersion.created_at)).first()
    if not mv:
        return {"status": "not_trained", "run_id": run.id}
    return {
        "model_id": mv.id,
        "run_id": mv.run_id,
        "status": mv.status,
        "target_name": mv.target_name,
        "prediction_point": mv.prediction_point,
        "algorithm": mv.algorithm,
        "leakage_audit_passed": mv.leakage_audit_passed,
        "beats_baseline": mv.beats_baseline,
        "pr_auc": mv.pr_auc,
        "evaluation": mv.evaluation_json,
        "model_card": mv.model_card_json,
        "queue_scores": mv.queue_scores_json,
    }


@router.post("/prediction/{model_id}/rollback")
def rollback_delay_risk_model(model_id: str, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    if not settings.FEATURE_DELAY_RISK:
        raise HTTPException(status_code=403, detail="Delay-risk prediction is disabled by feature gate.")
    mv = db.get(ModelVersion, model_id)
    if not mv:
        raise HTTPException(status_code=404, detail="Model version not found")
    run = db.get(AnalysisRun, mv.run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Analysis run not found")
    require_workspace(db, run.workspace_id, actor.user_id, "use_prediction")
    if mv.status != "disabled":
        mv.status = "disabled"
        record_audit(
            db,
            actor.user_id,
            "prediction.rolled_back",
            "model_version",
            run.workspace_id,
            mv.id,
            {"run_id": run.id, "target_name": mv.target_name},
        )
        db.commit()
    return {"model_id": mv.id, "run_id": mv.run_id, "status": mv.status}


@router.get("/workspaces/{workspace_id}/knowledge-docs", response_model=list[KnowledgeDocOut])
def list_knowledge_docs(workspace_id: str, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    require_workspace(db, workspace_id, actor.user_id, "read")
    rows = (
        db.query(KnowledgeDocument)
        .filter(KnowledgeDocument.workspace_id == workspace_id)
        .order_by(desc(KnowledgeDocument.created_at))
        .limit(100)
        .all()
    )
    return [
        {
            "id": row.id,
            "workspace_id": row.workspace_id,
            "title": row.title,
            "section_label": row.section_label,
            "doc_version": row.doc_version,
            "status": row.status,
            "content_sha256": row.content_sha256,
            "approved_by": row.approved_by,
            "created_by": row.created_by,
            "created_at": row.created_at.isoformat(),
        }
        for row in rows
    ]


@router.post("/workspaces/{workspace_id}/knowledge-docs", response_model=KnowledgeDocOut)
def create_knowledge_doc_route(
    workspace_id: str,
    payload: KnowledgeDocCreate,
    db: Session = Depends(get_db),
    actor: Actor = Depends(get_current_actor),
):
    require_workspace(db, workspace_id, actor.user_id, "action_write")
    doc = create_knowledge_document(
        db,
        workspace_id=workspace_id,
        title=payload.title,
        section_label=payload.section_label,
        content_text=payload.content_text,
        actor_id=actor.user_id,
    )
    record_audit(
        db,
        actor.user_id,
        "knowledge.created",
        "knowledge_document",
        workspace_id,
        doc.id,
        {"title": doc.title, "doc_version": doc.doc_version, "status": doc.status},
    )
    db.commit()
    return {
        "id": doc.id,
        "workspace_id": doc.workspace_id,
        "title": doc.title,
        "section_label": doc.section_label,
        "doc_version": doc.doc_version,
        "status": doc.status,
        "content_sha256": doc.content_sha256,
        "approved_by": doc.approved_by,
        "created_by": doc.created_by,
        "created_at": doc.created_at.isoformat(),
    }


@router.post("/knowledge-docs/{doc_id}/approve", response_model=KnowledgeDocOut)
def approve_knowledge_doc_route(doc_id: str, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    doc = db.get(KnowledgeDocument, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Knowledge document not found")
    require_workspace(db, doc.workspace_id, actor.user_id, "action_write")
    doc.status = "approved"
    doc.approved_by = actor.user_id
    record_audit(
        db,
        actor.user_id,
        "knowledge.approved",
        "knowledge_document",
        doc.workspace_id,
        doc.id,
        {"title": doc.title, "doc_version": doc.doc_version},
    )
    db.commit()
    return {
        "id": doc.id,
        "workspace_id": doc.workspace_id,
        "title": doc.title,
        "section_label": doc.section_label,
        "doc_version": doc.doc_version,
        "status": doc.status,
        "content_sha256": doc.content_sha256,
        "approved_by": doc.approved_by,
        "created_by": doc.created_by,
        "created_at": doc.created_at.isoformat(),
    }


@router.get("/workspaces/{workspace_id}/knowledge-docs/search", response_model=list[KnowledgeSearchHit])
def search_knowledge_docs_route(
    workspace_id: str,
    q: str = Query(..., min_length=1, max_length=200),
    db: Session = Depends(get_db),
    actor: Actor = Depends(get_current_actor),
):
    require_workspace(db, workspace_id, actor.user_id, "read")
    return search_approved_knowledge(db, workspace_id=workspace_id, query=q, limit=5)


@router.post("/simulation/run")
def run_simulation(payload: ScenarioRunRequest, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    if not settings.FEATURE_SCENARIO_SIMULATION:
        raise HTTPException(status_code=403, detail="Scenario simulation is disabled by feature gate.")
    run = db.get(AnalysisRun, payload.run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    require_workspace(db, run.workspace_id, actor.user_id, "use_simulation")
    events = _load_run_events(db, run)
    res = run_scenario_simulation(
        events,
        title=payload.title,
        resolver_capacity_baseline=payload.resolver_capacity_baseline,
        capacity_delta=payload.capacity_delta,
        ping_pong_reduction_pct=payload.ping_pong_reduction_pct,
        arrival_multiplier=payload.arrival_multiplier,
        service_speedup_pct=payload.service_speedup_pct,
    )
    if res.get("status") == "blocked":
        raise HTTPException(status_code=422, detail=res.get("reason"))

    sr = ScenarioRun(
        workspace_id=run.workspace_id,
        run_id=run.id,
        title=res["title"],
        simulation_level=res["simulation_level"],
        inputs_json=res["inputs"],
        assumptions_json={"items": res["assumptions"]},
        outputs_json=res["outputs"],
        calibration_json=res["calibration"],
        created_by=actor.user_id,
    )
    db.add(sr)
    db.flush()
    record_audit(db, actor.user_id, "simulation.executed", "scenario_run", run.workspace_id, sr.id, {"run_id": run.id})
    db.commit()
    return {"scenario_id": sr.id, **res}


@router.get("/analysis-runs/{run_id}/simulations")
def list_simulations(run_id: str, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    if not settings.FEATURE_SCENARIO_SIMULATION:
        raise HTTPException(status_code=403, detail="Scenario simulation is disabled by feature gate.")
    run = db.get(AnalysisRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    require_workspace(db, run.workspace_id, actor.user_id, "read")
    rows = db.query(ScenarioRun).filter_by(run_id=run.id).order_by(desc(ScenarioRun.created_at)).all()
    return [
        {
            "scenario_id": s.id,
            "title": s.title,
            "simulation_level": s.simulation_level,
            "inputs": s.inputs_json,
            "assumptions": (s.assumptions_json or {}).get("items", []),
            "outputs": s.outputs_json,
            "calibration": s.calibration_json,
            "created_at": s.created_at.isoformat(),
        }
        for s in rows
    ]


@router.get("/ai/status", response_model=AiStatusResponse)
def ai_status(actor: Actor = Depends(get_current_actor)):
    _ = actor
    return check_ollama_status()


@router.post("/ai/ask", response_model=AiAskResponse)
def ai_ask(payload: AiAskRequest, db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    if not settings.ai_is_enabled:
        raise HTTPException(status_code=403, detail="AI Analyst is disabled by feature gate or kill switch.")
    run = db.get(AnalysisRun, payload.run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    require_workspace(db, run.workspace_id, actor.user_id, "use_ai")
    if not _is_run_complete(run):
        raise HTTPException(status_code=409, detail="Run must be completed before querying AI Analyst.")

    version = db.get(DatasetVersion, run.dataset_version_id)
    dq_report = version.readiness_json if version else {}
    events = _load_run_events(db, run)
    run_result = discover_process(events, filters=payload.filters or None) if payload.filters else (run.result_json or {})
    thread_id = str(uuid4())
    resp = ask_ai_analyst(
        question=payload.question,
        run_id=run.id,
        run_result=run_result,
        events=events,
        filters=payload.filters,
        workspace_id=run.workspace_id,
        actor_id=actor.user_id,
        dq_report=dq_report,
        thread_id=thread_id,
        db=db,
    )

    thread_status = (
        "awaiting_approval"
        if resp.get("awaiting_approval")
        else ("blocked" if resp.get("refusal_triggered") else "completed")
    )
    thread_row = AiApprovalThread(
        id=thread_id,
        workspace_id=run.workspace_id,
        run_id=run.id,
        actor_id=actor.user_id,
        intent=resp.get("intent", "kpi_summary"),
        status=thread_status,
        question=payload.question[:1000],
        checkpoint_state_json={
            "answer": resp["answer"],
            "tool_calls": resp["tool_calls"],
            "evidence_refs": resp["evidence_refs"],
            "limitations": resp["limitations"],
            "prompt_version": resp.get("prompt_version", "ai-langgraph-v2.0"),
        },
        proposed_action_json=resp.get("draft_action"),
    )
    db.add(thread_row)

    log = AiInteractionLog(
        workspace_id=run.workspace_id,
        run_id=run.id,
        actor_id=actor.user_id,
        provider=resp["provider"],
        model_name=resp["model_name"],
        prompt_version=resp.get("prompt_version", "ai-langgraph-v2.0"),
        tool_calls_json=resp["tool_calls"],
        numeric_validation_passed=resp["numeric_validation_passed"],
        refusal_triggered=resp["refusal_triggered"],
    )
    db.add(log)
    record_audit(
        db,
        actor.user_id,
        "ai.queried",
        "analysis_run",
        run.workspace_id,
        run.id,
        {
            "thread_id": thread_id,
            "intent": resp.get("intent", "kpi_summary"),
            "provider": resp["provider"],
            "model": resp["model_name"],
            "refusal": resp["refusal_triggered"],
            "numeric_ok": resp["numeric_validation_passed"],
            "awaiting_approval": bool(resp.get("awaiting_approval")),
        },
    )
    db.commit()
    return {k: v for k, v in resp.items() if k != "tool_outputs"} | {"thread_id": thread_id}


@router.get("/ai/threads", response_model=list[AiThreadOut])
def list_ai_threads(
    workspace_id: str = Query(...),
    run_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
    actor: Actor = Depends(get_current_actor),
):
    require_workspace(db, workspace_id, actor.user_id, "read")
    q = db.query(AiApprovalThread).filter(AiApprovalThread.workspace_id == workspace_id)
    if run_id:
        q = q.filter(AiApprovalThread.run_id == run_id)
    rows = q.order_by(desc(AiApprovalThread.created_at)).limit(50).all()
    return [
        {
            "thread_id": row.id,
            "workspace_id": row.workspace_id,
            "run_id": row.run_id,
            "actor_id": row.actor_id,
            "intent": row.intent,
            "status": row.status,
            "question": row.question,
            "proposed_action": row.proposed_action_json,
            "created_action_id": row.created_action_id,
            "decision": row.decision,
            "decision_actor_id": row.decision_actor_id,
            "decision_reason": row.decision_reason,
            "decided_at": row.decided_at.isoformat() if row.decided_at else None,
            "created_at": row.created_at.isoformat(),
        }
        for row in rows
    ]


@router.post("/ai/threads/{thread_id}/decision", response_model=AiDecisionOut)
def decide_ai_thread(
    thread_id: str,
    payload: AiApprovalDecisionRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    actor: Actor = Depends(get_current_actor),
):
    if not settings.ai_is_enabled:
        raise HTTPException(status_code=403, detail="AI Analyst is disabled.")
    req_hash = compute_request_hash({"thread_id": thread_id, **payload.model_dump()})
    if idempotency_key:
        cached = lookup_idempotent_response(
            db, actor.user_id, "POST", f"/ai/threads/{thread_id}/decision", idempotency_key, req_hash
        )
        if cached:
            return JSONResponse(status_code=cached[0], content=cached[1])

    thread = db.get(AiApprovalThread, thread_id)
    if not thread:
        raise HTTPException(status_code=404, detail="AI approval thread not found")
    # Tenant scope isolation before revealing existence or role error
    try:
        require_workspace(db, thread.workspace_id, actor.user_id, "read")
    except HTTPException as exc:
        raise HTTPException(status_code=404, detail="AI approval thread not found") from exc

    result = commit_approved_action_thread(
        db,
        thread=thread,
        actor_id=actor.user_id,
        decision=payload.decision,
        reason=payload.reason,
        owner_label=payload.owner_label,
        due_date=payload.due_date,
    )
    if idempotency_key:
        save_idempotent_response(
            db, actor.user_id, "POST", f"/ai/threads/{thread_id}/decision", idempotency_key, req_hash, 200, result
        )
        db.commit()
    return result


@router.post("/ai/benchmark")
def run_ai_benchmark_endpoint(run_id: str = Query(...), db: Session = Depends(get_db), actor: Actor = Depends(get_current_actor)):
    if not settings.ai_is_enabled:
        raise HTTPException(status_code=403, detail="AI Analyst is disabled.")
    run = db.get(AnalysisRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    require_workspace(db, run.workspace_id, actor.user_id, "use_ai")
    events = _load_run_events(db, run)
    return run_30_question_benchmark(events, run_id=run.id)


@router.post("/assistant/ask", response_model=RagChatResponse)
def ask_project_assistant(
    payload: RagChatRequest,
    db: Session = Depends(get_db),
    actor: Actor | None = Depends(get_optional_actor),
):
    ws_id = (payload.workspace_id or "").strip() or None
    if ws_id:
        if actor is None:
            raise HTTPException(
                status_code=401,
                detail="Authentication required when requesting workspace-scoped SOP retrieval.",
            )
        require_workspace(db, ws_id, actor.user_id, "read")

    history_dicts = [{"role": m.role, "content": m.content} for m in payload.history[-6:]]
    return ask_project_guide_rag(
        question=payload.question,
        current_route=payload.current_route,
        workspace_id=ws_id,
        thread_id=payload.thread_id,
        history=history_dicts,
        db=db if ws_id else None,
    )
