from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.analytics.canonical import deserialize_canonical_frame, serialize_canonical_frame
from app.analytics.process_mining import discover_process
from app.analytics.validation import VALIDATION_VERSION, validate_frame
from app.core.config import settings
from app.core.observability import correlation_id_ctx, get_correlation_id
from app.db.models import (
    AnalysisRun,
    Dataset,
    DatasetVersion,
    Finding,
    ImprovementAction,
    JobOutbox,
    MappingProfile,
    ReportExport,
    Workspace,
)
from app.db.session import SessionLocal
from app.jobs.celery_app import celery_app
from app.modules.analysis_runs.domain import (
    is_stale_run,
    is_terminal_run_status,
    validate_run_transition,
)
from app.modules.datasets.application import promote_quarantine_to_approved
from app.modules.reporting.exporter import (
    generate_analysis_pdf,
    generate_evidence_csv,
    generate_kpi_csv,
    generate_manifest_json,
)
from app.services.event_reader import read_source
from app.services.storage import get_storage

logger = logging.getLogger("opstrail.worker")


def _celery_broker_reachable() -> bool:
    if settings.JOB_EXECUTION_MODE == "inline":
        return False
    if settings.JOB_EXECUTION_MODE == "celery":
        return True
    try:
        import socket
        from urllib.parse import urlparse

        parsed = urlparse(settings.CELERY_BROKER_URL)
        host = parsed.hostname or "localhost"
        port = parsed.port or 6379
        with socket.create_connection((host, port), timeout=0.15):
            return True
    except OSError:
        return False


def execute_validate_dataset(db: Session, dataset_version_id: str) -> dict:
    version = db.get(DatasetVersion, dataset_version_id)
    if not version:
        return {"status": "missing"}
    dataset = db.get(Dataset, version.dataset_id)
    mapping = db.get(MappingProfile, version.mapping_profile_id) if version.mapping_profile_id else None
    if not mapping:
        version.readiness_status = "needs_correction"
        version.readiness_json = {"status": "needs_correction", "blocking_errors": ["Mapping profile missing"]}
        db.commit()
        return version.readiness_json

    storage = get_storage()
    source_key = version.quarantine_object_key or version.raw_object_key
    raw = storage.get_bytes(source_key)
    profile = dict(mapping.profile_json or {})
    if mapping.activity_aliases_json:
        profile["activity_aliases"] = mapping.activity_aliases_json
    if mapping.privacy_exclusions_json:
        profile["privacy_exclusions"] = mapping.privacy_exclusions_json
    frame = read_source(raw, dataset.source_format, profile)
    canonical, report = validate_frame(frame, profile)

    if not canonical.empty and report.get("status") in {"ready", "ready_with_caveats"}:
        promote_quarantine_to_approved(
            storage,
            workspace_id=dataset.workspace_id,
            dataset=dataset,
            version=version,
        )
        payload_bytes, filename = serialize_canonical_frame(canonical)
        key = f"workspaces/{dataset.workspace_id}/datasets/{dataset.id}/versions/{version.id}/{filename}"
        storage.put_bytes(key, payload_bytes)
        version.canonical_object_key = key

    version.mapping_version = mapping.version
    version.validation_version = report.get("validation_version", VALIDATION_VERSION)
    version.row_count = report.get("source_rows")
    version.date_range_start = report.get("date_range_start")
    version.date_range_end = report.get("date_range_end")
    version.readiness_json = report
    version.readiness_status = report["status"]
    dataset.status = report["status"]
    db.commit()
    return report


def execute_analyze_run(db: Session, run_id: str) -> dict:
    run = db.get(AnalysisRun, run_id)
    if not run:
        return {"status": "missing"}
    # Idempotency guard against duplicate at-least-once delivery
    if is_terminal_run_status(run.status):
        return {"status": run.status, "run_id": run_id, "idempotent_replay": True}

    now = datetime.now(timezone.utc)
    if run.status == "queued":
        validate_run_transition(run.status, "validating")
        run.status = "validating"
        run.stage_label = "validating"
        run.progress_pct = 10
        run.started_at = run.started_at or now
        run.heartbeat_at = now
        run.attempt_count = int(run.attempt_count or 0) + 1
        db.commit()

    version = db.get(DatasetVersion, run.dataset_version_id)
    if not version or not version.canonical_object_key:
        run.status = "failed"
        run.stage_label = "failed"
        run.safe_error_code = "CANONICAL_ARTIFACT_MISSING"
        run.completed_at = datetime.now(timezone.utc)
        db.commit()
        return {"status": "failed", "run_id": run_id, "safe_error_code": run.safe_error_code}

    mapping = db.get(MappingProfile, run.mapping_profile_id)
    validate_run_transition(run.status, "processing")
    run.status = "processing"
    run.stage_label = "loading_canonical"
    run.progress_pct = 25
    run.heartbeat_at = datetime.now(timezone.utc)
    db.commit()

    raw = get_storage().get_bytes(version.canonical_object_key)
    events = deserialize_canonical_frame(raw, version.canonical_object_key)

    run.stage_label = "process_discovery_and_kpis"
    run.progress_pct = 65
    run.heartbeat_at = datetime.now(timezone.utc)
    db.commit()

    results = discover_process(events, filters=run.filters_json or None)
    tz_name = str((mapping.profile_json or {}).get("timezone", "UTC")) if mapping else run.timezone
    run.timezone = tz_name
    run.analytics_version = settings.ANALYTICS_VERSION

    sig_source = (
        f"{version.id}:{run.mapping_profile_id}:{version.mapping_version or 1}:"
        f"{run.metric_version}:{run.analytics_version}:{tz_name}:{run.filters_json}"
    )
    run_sig = hashlib.sha256(sig_source.encode("utf-8")).hexdigest()[:16]

    has_caveats = version.readiness_status == "ready_with_caveats" or bool((version.readiness_json or {}).get("warnings"))
    final_status = "succeeded_with_warnings" if has_caveats else "succeeded"

    manifest = {
        "dataset_version_id": version.id,
        "dataset_version_number": version.version_number,
        "source_checksum": version.checksum_sha256,
        "mapping_profile_id": run.mapping_profile_id,
        "mapping_version": version.mapping_version or (mapping.version if mapping else 1),
        "validation_version": version.validation_version or VALIDATION_VERSION,
        "metric_version": run.metric_version,
        "analytics_package_version": settings.ANALYTICS_VERSION,
        "app_version": settings.APP_VERSION,
        "timezone": tz_name,
        "filters": run.filters_json,
        "correlation_id": run.correlation_id,
        "event_count": int(results["summary"]["event_count"]),
        "case_count": int(results["summary"]["case_count"]),
        "run_signature": run_sig,
        "output_sha256": hashlib.sha256(str(results.get("metrics", [])).encode("utf-8")).hexdigest(),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "implementation": f"opstrail-analytics-{settings.ANALYTICS_VERSION}",
    }
    validate_run_transition(run.status, final_status)
    run.run_signature = run_sig
    run.result_json = results
    run.manifest_json = manifest
    run.status = final_status
    run.stage_label = final_status
    run.progress_pct = 100
    run.heartbeat_at = datetime.now(timezone.utc)
    run.completed_at = datetime.now(timezone.utc)
    db.commit()
    return {"status": final_status, "run_id": run_id}


def recover_stale_runs(db: Session, workspace_id: str | None = None) -> int:
    """Mark timed-out non-terminal runs as failed so operators can safely inspect or retry."""
    q = db.query(AnalysisRun).filter(AnalysisRun.status.in_(["queued", "validating", "processing"]))
    if workspace_id:
        q = q.filter(AnalysisRun.workspace_id == workspace_id)
    now = datetime.now(timezone.utc)
    recovered = 0
    for run in q.all():
        if is_stale_run(
            status=run.status,
            created_at=run.created_at,
            started_at=run.started_at,
            heartbeat_at=run.heartbeat_at,
            timeout_seconds=settings.STALE_RUN_TIMEOUT_SECONDS,
            now=now,
        ):
            run.status = "failed"
            run.stage_label = "failed"
            run.safe_error_code = "STALE_JOB_TIMEOUT"
            run.completed_at = now
            recovered += 1
    if recovered:
        db.commit()
    return recovered


def execute_generate_export(db: Session, export_id: str) -> dict:
    exp = db.get(ReportExport, export_id)
    if not exp:
        return {"status": "missing"}
    if exp.status == "ready" and exp.object_key:
        return {"status": "ready", "export_id": exp.id, "idempotent_replay": True}
    exp.status = "processing"
    db.commit()

    run = db.get(AnalysisRun, exp.run_id)
    version = db.get(DatasetVersion, run.dataset_version_id)
    dataset = db.get(Dataset, version.dataset_id)
    workspace = db.get(Workspace, exp.workspace_id)
    findings = db.query(Finding).filter_by(run_id=run.id).all()
    actions = db.query(ImprovementAction).filter_by(workspace_id=exp.workspace_id).all()

    findings_dicts = [
        {
            "id": f.id,
            "title": f.title,
            "summary": f.summary,
            "metric_id": f.metric_id,
            "target_segment": f.target_segment,
            "reference_segment": f.reference_segment,
            "comparison_json": f.comparison_json,
            "evidence_json": f.evidence_json,
        }
        for f in findings
    ]
    actions_dicts = [
        {
            "id": a.id,
            "title": a.title,
            "status": a.status,
            "owner_label": a.owner_label,
            "target_kpi": a.target_kpi,
            "review_date": a.review_date,
        }
        for a in actions
    ]

    ext = "json"
    if exp.export_type == "kpi_csv":
        payload = generate_kpi_csv(
            dataset_name=dataset.name,
            dataset_version_id=version.id,
            run_id=run.id,
            result=run.result_json or {},
            is_synthetic=version.is_synthetic,
        )
        ext = "csv"
    elif exp.export_type == "evidence_csv":
        payload = generate_evidence_csv(run_id=run.id, findings=findings_dicts)
        ext = "csv"
    elif exp.export_type == "manifest_json":
        payload = generate_manifest_json(
            workspace_name=workspace.name if workspace else "Workspace",
            dataset_name=dataset.name,
            dataset_version={
                "id": version.id,
                "version_number": version.version_number,
                "checksum_sha256": version.checksum_sha256,
                "is_synthetic": version.is_synthetic,
            },
            run_id=run.id,
            manifest=run.manifest_json or {},
            filters=run.filters_json or {},
        )
        ext = "json"
    else:
        payload = generate_analysis_pdf(
            workspace_name=workspace.name if workspace else "Workspace",
            dataset_name=dataset.name,
            source_checksum=version.checksum_sha256,
            is_synthetic=version.is_synthetic,
            run_id=run.id,
            readiness=version.readiness_json or {},
            result=run.result_json or {},
            findings=findings_dicts,
            actions=actions_dicts,
            manifest=run.manifest_json or {},
        )
        ext = "pdf"

    obj_key = f"workspaces/{exp.workspace_id}/exports/{exp.id}/opstrail_{exp.export_type}.{ext}"
    get_storage().put_bytes(obj_key, payload)
    exp.object_key = obj_key
    exp.status = "ready"
    exp.expires_at = datetime.now(timezone.utc) + timedelta(hours=settings.EXPORT_TTL_HOURS)
    exp.metadata_json = {
        "byte_size": len(payload),
        "checksum_sha256": hashlib.sha256(payload).hexdigest(),
        "filename": f"opstrail_{exp.export_type}_{run.id[:8]}.{ext}",
    }
    db.commit()
    return {"status": "ready", "export_id": exp.id}


@celery_app.task(name="opstrail.validate_dataset", bind=True, autoretry_for=(ConnectionError, TimeoutError), retry_backoff=True, max_retries=3)
def validate_dataset(self, dataset_version_id: str, correlation_id: str | None = None):
    tok = correlation_id_ctx.set(correlation_id or "")
    db = SessionLocal()
    try:
        return execute_validate_dataset(db, dataset_version_id)
    except Exception as exc:
        version = db.get(DatasetVersion, dataset_version_id)
        if version:
            version.readiness_status = "failed"
            version.readiness_json = {"status": "failed", "safe_error_code": "VALIDATION_FAILED"}
            db.commit()
        logger.error("Dataset validation failed: version_id=%s error_type=%s", dataset_version_id, type(exc).__name__)
        return {"status": "failed", "safe_error_code": "VALIDATION_FAILED"}
    finally:
        db.close()
        correlation_id_ctx.reset(tok)


@celery_app.task(name="opstrail.analyze_run", bind=True, autoretry_for=(ConnectionError, TimeoutError), retry_backoff=True, max_retries=2)
def analyze_run(self, run_id: str, correlation_id: str | None = None):
    tok = correlation_id_ctx.set(correlation_id or "")
    db = SessionLocal()
    try:
        return execute_analyze_run(db, run_id)
    except Exception as exc:
        run = db.get(AnalysisRun, run_id)
        if run and not is_terminal_run_status(run.status):
            run.status = "failed"
            run.stage_label = "failed"
            run.safe_error_code = "ANALYSIS_FAILED"
            run.completed_at = datetime.now(timezone.utc)
            db.commit()
        logger.error("Analysis failed: run_id=%s error_type=%s", run_id, type(exc).__name__)
        return {"status": "failed", "safe_error_code": "ANALYSIS_FAILED"}
    finally:
        db.close()
        correlation_id_ctx.reset(tok)


@celery_app.task(name="opstrail.generate_export", bind=True, autoretry_for=(ConnectionError, TimeoutError), retry_backoff=True, max_retries=2)
def generate_export(self, export_id: str, correlation_id: str | None = None):
    tok = correlation_id_ctx.set(correlation_id or "")
    db = SessionLocal()
    try:
        return execute_generate_export(db, export_id)
    except Exception as exc:
        exp = db.get(ReportExport, export_id)
        if exp:
            exp.status = "failed"
            exp.safe_error_code = "EXPORT_FAILED"
            db.commit()
        logger.error("Export failed: export_id=%s error_type=%s", export_id, type(exc).__name__)
        return {"status": "failed", "safe_error_code": "EXPORT_FAILED"}
    finally:
        db.close()
        correlation_id_ctx.reset(tok)


def _record_outbox(db: Session, job_type: str, resource_id: str, corr_id: str) -> JobOutbox:
    entry = JobOutbox(job_type=job_type, resource_id=resource_id, correlation_id=corr_id or None, status="pending")
    db.add(entry)
    db.commit()
    return entry


def dispatch_validate(db: Session, dataset_version_id: str) -> str:
    corr_id = get_correlation_id()
    outbox = _record_outbox(db, "validate_dataset", dataset_version_id, corr_id)
    if _celery_broker_reachable():
        task = validate_dataset.delay(dataset_version_id, corr_id)
        task_id = str(task.id)
    else:
        execute_validate_dataset(db, dataset_version_id)
        task_id = f"inline-val-{dataset_version_id[:8]}"
    outbox.status = "dispatched"
    outbox.task_id = task_id
    outbox.attempt_count = 1
    outbox.dispatched_at = datetime.now(timezone.utc)
    db.commit()
    return task_id


def dispatch_analyze(db: Session, run_id: str) -> str:
    corr_id = get_correlation_id()
    outbox = _record_outbox(db, "analyze_run", run_id, corr_id)
    if _celery_broker_reachable():
        task = analyze_run.delay(run_id, corr_id)
        task_id = str(task.id)
    else:
        execute_analyze_run(db, run_id)
        task_id = f"inline-run-{run_id[:8]}"
    outbox.status = "dispatched"
    outbox.task_id = task_id
    outbox.attempt_count = 1
    outbox.dispatched_at = datetime.now(timezone.utc)
    db.commit()
    return task_id


def dispatch_export(db: Session, export_id: str) -> str:
    corr_id = get_correlation_id()
    outbox = _record_outbox(db, "generate_export", export_id, corr_id)
    if _celery_broker_reachable():
        task = generate_export.delay(export_id, corr_id)
        task_id = str(task.id)
    else:
        execute_generate_export(db, export_id)
        task_id = f"inline-exp-{export_id[:8]}"
    outbox.status = "dispatched"
    outbox.task_id = task_id
    outbox.attempt_count = 1
    outbox.dispatched_at = datetime.now(timezone.utc)
    db.commit()
    return task_id
