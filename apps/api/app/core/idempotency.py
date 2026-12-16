from __future__ import annotations

import hashlib
import json
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.db.models import IdempotencyRecord


def compute_request_hash(payload: Any) -> str:
    serialized = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def lookup_idempotent_response(
    db: Session,
    *,
    actor_id: str,
    method: str,
    path: str,
    idempotency_key: str | None,
    payload_hash: str,
) -> tuple[int, Any] | None:
    if not idempotency_key or not idempotency_key.strip():
        return None
    key = idempotency_key.strip()[:120]
    rec = (
        db.query(IdempotencyRecord)
        .filter_by(actor_id=actor_id, method=method.upper(), path=path, idempotency_key=key)
        .first()
    )
    if not rec:
        return None
    if rec.request_hash != payload_hash:
        raise HTTPException(
            status_code=409,
            detail="Idempotency-Key was already used with a different request payload.",
        )
    return rec.status_code, rec.response_json


def save_idempotent_response(
    db: Session,
    *,
    actor_id: str,
    method: str,
    path: str,
    idempotency_key: str | None,
    payload_hash: str,
    status_code: int,
    response_payload: Any,
) -> None:
    if not idempotency_key or not idempotency_key.strip():
        return
    key = idempotency_key.strip()[:120]
    existing = (
        db.query(IdempotencyRecord)
        .filter_by(actor_id=actor_id, method=method.upper(), path=path, idempotency_key=key)
        .first()
    )
    if existing:
        return
    db.add(
        IdempotencyRecord(
            actor_id=actor_id,
            method=method.upper(),
            path=path,
            idempotency_key=key,
            request_hash=payload_hash,
            status_code=status_code,
            response_json=response_payload,
        )
    )
    db.commit()
