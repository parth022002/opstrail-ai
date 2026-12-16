from __future__ import annotations

import logging
import re
from typing import Any

from sqlalchemy.orm import Session

from app.core.observability import get_correlation_id, get_request_id
from app.db.models import AuditEvent

SENSITIVE_KEY_PATTERN = re.compile(
    r"(password|secret|token|authorization|cookie|email|description|narrative|raw_row|raw_text|prompt_raw|api_key)",
    re.IGNORECASE,
)
EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
BEARER_PATTERN = re.compile(r"Bearer\s+[A-Za-z0-9._\-]+", re.IGNORECASE)
API_KEY_PATTERN = re.compile(r"(?:gsk_[A-Za-z0-9]{16,}|sk-or-v1-[A-Za-z0-9]{16,}|AIza[0-9A-Za-z_\-]{20,}|AQ\.[A-Za-z0-9_\-]{20,})")


def redact_text(value: str) -> str:
    masked = EMAIL_PATTERN.sub("[REDACTED_EMAIL]", value)
    masked = BEARER_PATTERN.sub("Bearer [REDACTED]", masked)
    masked = API_KEY_PATTERN.sub("[REDACTED_API_KEY]", masked)
    return masked


def sanitize_metadata(metadata: dict[str, Any] | None) -> dict[str, Any]:
    if not metadata:
        return {}
    clean: dict[str, Any] = {}
    for key, val in metadata.items():
        if SENSITIVE_KEY_PATTERN.search(str(key)):
            clean[key] = "[REDACTED]"
        elif isinstance(val, str):
            clean[key] = redact_text(val[:240])
        elif isinstance(val, dict):
            clean[key] = sanitize_metadata(val)
        elif isinstance(val, list):
            clean[key] = [redact_text(str(x)[:120]) if isinstance(x, str) else x for x in val[:25]]
        else:
            clean[key] = val
    return clean


class RedactingLogFilter(logging.Filter):
    """Ensure structured logs never emit raw emails, bearer tokens, or sensitive payloads."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_text(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(redact_text(a) if isinstance(a, str) else a for a in record.args)
            elif isinstance(record.args, dict):
                record.args = sanitize_metadata(record.args)
        return True


def record_audit(
    db: Session,
    actor_id: str,
    event_type: str,
    resource_type: str,
    workspace_id: str | None = None,
    resource_id: str | None = None,
    metadata: dict | None = None,
) -> None:
    safe_meta = sanitize_metadata(metadata)
    req_id = get_request_id()
    corr_id = get_correlation_id()
    if req_id:
        safe_meta.setdefault("request_id", req_id)
    if corr_id:
        safe_meta.setdefault("correlation_id", corr_id)
    db.add(
        AuditEvent(
            actor_id=actor_id,
            event_type=event_type,
            resource_type=resource_type,
            workspace_id=workspace_id,
            resource_id=resource_id,
            metadata_json=safe_meta,
        )
    )
