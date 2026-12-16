from __future__ import annotations

import time

import pandas as pd

from app.analytics.canonical import to_canonical
from app.analytics.process_mining import discover_process
from app.core.config import settings
from app.main import reset_rate_limiter


def test_security_headers_rate_limiting_and_body_cap(client, monkeypatch):
    reset_rate_limiter()
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"
    assert res.headers.get("Cache-Control") == "no-store"

    # Non-multipart oversized payload rejection
    monkeypatch.setattr(settings, "MAX_JSON_BODY_BYTES", 128)
    big = client.post(
        "/api/v1/assistant/ask",
        json={"question": "x" * 300},
    )
    assert big.status_code == 413

    monkeypatch.setattr(settings, "MAX_JSON_BODY_BYTES", 2 * 1024 * 1024)
    monkeypatch.setattr(settings, "RATE_LIMIT_RPM", 2)
    reset_rate_limiter()
    assert client.post("/api/v1/assistant/ask", json={"question": "What is OpsTrail AI?"}).status_code == 200
    assert client.post("/api/v1/assistant/ask", json={"question": "What is M06?"}).status_code == 200
    limited = client.post("/api/v1/assistant/ask", json={"question": "Explain M11"})
    assert limited.status_code == 429
    assert limited.headers.get("Retry-After") == "60"
    reset_rate_limiter()


def test_analytics_10k_event_local_performance_benchmark():
    rows = []
    for i in range(5000):
        cid = f"PERF-{i}"
        rows.append(
            {
                "case_id": cid,
                "activity": "Ticket Created",
                "timestamp": "2026-10-01T00:00:00Z",
                "queue": "Service Desk",
                "priority": "P2",
                "created_at": "2026-10-01T00:00:00Z",
                "resolved_at": "2026-10-01T03:00:00Z",
            }
        )
        rows.append(
            {
                "case_id": cid,
                "activity": "Resolved",
                "timestamp": "2026-10-01T03:00:00Z",
                "queue": "Service Desk",
                "priority": "P2",
                "created_at": "2026-10-01T00:00:00Z",
                "resolved_at": "2026-10-01T03:00:00Z",
            }
        )
    raw = pd.DataFrame(rows)
    canonical = to_canonical(
        raw,
        {
            "case_id": "case_id",
            "activity": "activity",
            "timestamp": "timestamp",
            "queue": "queue",
            "priority": "priority",
            "created_at": "created_at",
            "resolved_at": "resolved_at",
            "timezone": "UTC",
            "confirm_timezone": True,
            "confirm_activity_semantics": True,
        },
    )
    t0 = time.perf_counter()
    summary = discover_process(canonical)
    elapsed_s = time.perf_counter() - t0
    assert summary["summary"]["case_count"] == 5000
    assert summary["summary"]["event_count"] == 10000
    assert elapsed_s < 15.0
