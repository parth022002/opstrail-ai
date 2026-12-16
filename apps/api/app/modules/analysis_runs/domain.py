from __future__ import annotations

from datetime import datetime, timedelta, timezone

ACTIVE_RUN_STATUSES = frozenset({"queued", "validating", "processing"})
TERMINAL_RUN_STATUSES = frozenset({"succeeded", "succeeded_with_warnings", "failed", "cancelled"})
ALL_RUN_STATUSES = ACTIVE_RUN_STATUSES | TERMINAL_RUN_STATUSES

ALLOWED_RUN_TRANSITIONS: dict[str, set[str]] = {
    "queued": {"validating", "processing", "failed", "cancelled"},
    "validating": {"processing", "failed", "cancelled"},
    "processing": {"succeeded", "succeeded_with_warnings", "failed", "cancelled"},
    "succeeded": set(),
    "succeeded_with_warnings": set(),
    "failed": {"queued"},
    "cancelled": {"queued"},
}


def validate_run_transition(current: str, target: str) -> None:
    if current == target:
        return
    allowed = ALLOWED_RUN_TRANSITIONS.get(current, set())
    if target not in allowed:
        raise ValueError(f"Illegal analysis run state transition: '{current}' -> '{target}'")


def is_terminal_run_status(status: str) -> bool:
    return status in TERMINAL_RUN_STATUSES


def is_stale_run(
    *,
    status: str,
    created_at: datetime,
    started_at: datetime | None,
    heartbeat_at: datetime | None,
    timeout_seconds: int,
    now: datetime | None = None,
) -> bool:
    if status not in ACTIVE_RUN_STATUSES:
        return False
    ref = heartbeat_at or started_at or created_at
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=timezone.utc)
    current = now or datetime.now(timezone.utc)
    return ref < (current - timedelta(seconds=timeout_seconds))
