from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import Dataset, DatasetVersion


def get_workspace_storage_bytes(db: Session, workspace_id: str) -> int:
    total = (
        db.query(func.coalesce(func.sum(DatasetVersion.byte_size), 0))
        .join(Dataset, Dataset.id == DatasetVersion.dataset_id)
        .filter(Dataset.workspace_id == workspace_id, Dataset.is_deleted.is_(False))
        .scalar()
    )
    return int(total or 0)


def enforce_workspace_quota(db: Session, workspace_id: str, incoming_bytes: int) -> None:
    used = get_workspace_storage_bytes(db, workspace_id)
    if used + incoming_bytes > settings.MAX_WORKSPACE_STORAGE_BYTES:
        raise HTTPException(
            status_code=413,
            detail="Workspace storage quota exceeded. Delete unused datasets before uploading.",
        )


def build_quarantine_key(workspace_id: str, dataset_id: str, version_id: str, suffix: str) -> str:
    return f"workspaces/{workspace_id}/quarantine/{dataset_id}/{version_id}/raw{suffix}"


def build_approved_key(workspace_id: str, dataset_id: str, version_id: str, suffix: str) -> str:
    return f"workspaces/{workspace_id}/datasets/{dataset_id}/versions/{version_id}/approved{suffix}"


def promote_quarantine_to_approved(storage, *, workspace_id: str, dataset: Dataset, version: DatasetVersion) -> None:
    """Promote validated raw artifact from quarantine/ to immutable approved/ zone and purge quarantine."""
    if version.storage_zone == "approved" and version.raw_object_key and "/datasets/" in version.raw_object_key:
        return
    src_key = version.quarantine_object_key or version.raw_object_key
    raw_bytes = storage.get_bytes(src_key)
    suffix = f".{dataset.source_format.lower().lstrip('.')}"
    approved_key = build_approved_key(workspace_id, dataset.id, version.id, suffix)
    storage.put_bytes(approved_key, raw_bytes)
    if version.quarantine_object_key and version.quarantine_object_key != approved_key:
        storage.delete(version.quarantine_object_key)
    version.raw_object_key = approved_key
    version.quarantine_object_key = None
    version.storage_zone = "approved"
