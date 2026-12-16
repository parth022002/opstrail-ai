from __future__ import annotations

import pandas as pd

from app.analytics.canonical import to_canonical
from app.core.config import settings
from app.modules.prediction.service import train_and_evaluate_delay_risk


def _seed_workspace_and_run(client, auth_headers, *, include_due_at: bool) -> tuple[str, str, str]:
    ws = client.post(
        "/api/v1/workspaces",
        headers=auth_headers,
        json={"name": f"Phase6 WS {'SLA' if include_due_at else 'NoSLA'}"},
    ).json()
    ws_id = ws["id"]

    if include_due_at:
        rows = ["case_id,activity,timestamp,queue,priority,created_at,due_at,resolved_at"]
    else:
        rows = ["case_id,activity,timestamp,queue,priority,created_at,resolved_at"]

    for idx in range(1, 81):
        day = 1 + ((idx - 1) // 3)
        month_day = f"2026-09-{day:02d}"
        if idx % 2 == 0:
            # Slower 14h cases breaching an 8h due_at (or exceeding training P75 elapsed)
            if include_due_at:
                rows.append(
                    f"PH6-{idx},Ticket Created,{month_day}T00:00:00Z,Service Desk,P1,{month_day}T00:00:00Z,{month_day}T08:00:00Z,{month_day}T14:00:00Z"
                )
                rows.append(
                    f"PH6-{idx},Assigned,{month_day}T02:00:00Z,Network Team,P1,{month_day}T00:00:00Z,{month_day}T08:00:00Z,{month_day}T14:00:00Z"
                )
                rows.append(
                    f"PH6-{idx},Assigned,{month_day}T06:00:00Z,Service Desk,P1,{month_day}T00:00:00Z,{month_day}T08:00:00Z,{month_day}T14:00:00Z"
                )
                rows.append(
                    f"PH6-{idx},Resolved,{month_day}T14:00:00Z,Service Desk,P1,{month_day}T00:00:00Z,{month_day}T08:00:00Z,{month_day}T14:00:00Z"
                )
            else:
                rows.append(
                    f"PH6-{idx},Ticket Created,{month_day}T00:00:00Z,Service Desk,P1,{month_day}T00:00:00Z,{month_day}T14:00:00Z"
                )
                rows.append(
                    f"PH6-{idx},Assigned,{month_day}T02:00:00Z,Network Team,P1,{month_day}T00:00:00Z,{month_day}T14:00:00Z"
                )
                rows.append(
                    f"PH6-{idx},Assigned,{month_day}T06:00:00Z,Service Desk,P1,{month_day}T00:00:00Z,{month_day}T14:00:00Z"
                )
                rows.append(
                    f"PH6-{idx},Resolved,{month_day}T14:00:00Z,Service Desk,P1,{month_day}T00:00:00Z,{month_day}T14:00:00Z"
                )
        else:
            if include_due_at:
                rows.append(
                    f"PH6-{idx},Ticket Created,{month_day}T00:00:00Z,Service Desk,P2,{month_day}T00:00:00Z,{month_day}T08:00:00Z,{month_day}T03:00:00Z"
                )
                rows.append(
                    f"PH6-{idx},Resolved,{month_day}T03:00:00Z,Service Desk,P2,{month_day}T00:00:00Z,{month_day}T08:00:00Z,{month_day}T03:00:00Z"
                )
            else:
                rows.append(
                    f"PH6-{idx},Ticket Created,{month_day}T00:00:00Z,Service Desk,P2,{month_day}T00:00:00Z,{month_day}T03:00:00Z"
                )
                rows.append(
                    f"PH6-{idx},Resolved,{month_day}T03:00:00Z,Service Desk,P2,{month_day}T00:00:00Z,{month_day}T03:00:00Z"
                )

    csv_bytes = ("\n".join(rows) + "\n").encode("utf-8")
    up = client.post(
        f"/api/v1/workspaces/{ws_id}/datasets",
        headers=auth_headers,
        files={"file": ("phase6_events.csv", csv_bytes, "text/csv")},
    ).json()
    ds_id = up["dataset_id"]
    ver_id = up["dataset_version_id"]

    mapping_payload = {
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
    }
    if include_due_at:
        mapping_payload["due_at"] = "due_at"

    mapped = client.put(f"/api/v1/datasets/{ds_id}/mapping", headers=auth_headers, json=mapping_payload)
    assert mapped.status_code == 200

    run_resp = client.post(
        "/api/v1/analysis-runs",
        headers=auth_headers,
        json={"dataset_version_id": ver_id, "filters": {}},
    )
    assert run_resp.status_code in (201, 202)
    return ws_id, ds_id, run_resp.json()["run_id"]


def _build_no_sla_events_df() -> pd.DataFrame:
    rows = []
    for idx in range(1, 81):
        day = 1 + ((idx - 1) // 3)
        dstr = f"2026-09-{day:02d}"
        base = f"{dstr}T00:00:00Z"
        mod = idx % 5
        if mod == 0:
            # Top 20% slowest ping-pong cases (23h > train P75)
            rows.extend(
                [
                    {"case_id": f"NOSLA-{idx}", "activity": "Ticket Created", "timestamp": base, "queue": "Service Desk", "priority": "P1", "created_at": base, "resolved_at": f"{dstr}T23:00:00Z"},
                    {"case_id": f"NOSLA-{idx}", "activity": "Assigned", "timestamp": f"{dstr}T01:30:00Z", "queue": "Network Team", "priority": "P1", "created_at": base, "resolved_at": f"{dstr}T23:00:00Z"},
                    {"case_id": f"NOSLA-{idx}", "activity": "Assigned", "timestamp": f"{dstr}T08:00:00Z", "queue": "Service Desk", "priority": "P1", "created_at": base, "resolved_at": f"{dstr}T23:00:00Z"},
                    {"case_id": f"NOSLA-{idx}", "activity": "Resolved", "timestamp": f"{dstr}T23:00:00Z", "queue": "Service Desk", "priority": "P1", "created_at": base, "resolved_at": f"{dstr}T23:00:00Z"},
                ]
            )
        elif mod == 1:
            rows.extend(
                [
                    {"case_id": f"NOSLA-{idx}", "activity": "Ticket Created", "timestamp": base, "queue": "Service Desk", "priority": "P2", "created_at": base, "resolved_at": f"{dstr}T08:00:00Z"},
                    {"case_id": f"NOSLA-{idx}", "activity": "Resolved", "timestamp": f"{dstr}T08:00:00Z", "queue": "Service Desk", "priority": "P2", "created_at": base, "resolved_at": f"{dstr}T08:00:00Z"},
                ]
            )
        else:
            rows.extend(
                [
                    {"case_id": f"NOSLA-{idx}", "activity": "Ticket Created", "timestamp": base, "queue": "Service Desk", "priority": "P3", "created_at": base, "resolved_at": f"{dstr}T03:00:00Z"},
                    {"case_id": f"NOSLA-{idx}", "activity": "Resolved", "timestamp": f"{dstr}T03:00:00Z", "queue": "Service Desk", "priority": "P3", "created_at": base, "resolved_at": f"{dstr}T03:00:00Z"},
                ]
            )
    raw = pd.DataFrame(rows)
    return to_canonical(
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


def test_prediction_zero_sla_proxy_guard_and_rollback(client, auth_headers, monkeypatch):
    monkeypatch.setattr(settings, "FEATURE_DELAY_RISK", True)

    # 1. Zero-SLA dataframe switches cleanly to P75 elapsed-time proxy target
    no_sla_events = _build_no_sla_events_df()
    proxy_res = train_and_evaluate_delay_risk(no_sla_events, checkpoint_hours=2.0)
    assert proxy_res.get("target_name") == "elapsed_cycle_p75_delay_proxy", proxy_res
    assert proxy_res["model_card"]["is_proxy_target"] is True
    assert "drift_summary" in proxy_res["evaluation"]
    assert proxy_res["evaluation"]["drift_summary"]["status"] in {"stable", "drift_alert"}
    assert "false_alert_rate_top_20pct" in proxy_res["evaluation"]["selected_metrics"]
    assert "class_imbalance_note" in proxy_res["evaluation"]

    # 2. Strict SLA dataset via API + Model Rollback
    _, _, run_id = _seed_workspace_and_run(client, auth_headers, include_due_at=True)
    trained = client.post(
        "/api/v1/prediction/train",
        headers=auth_headers,
        json={"run_id": run_id, "checkpoint_hours": 2.0},
    )
    assert trained.status_code == 200
    body = trained.json()
    assert body["target_name"] == "sla_breach_eventual"
    assert body["model_card"]["is_proxy_target"] is False
    model_id = body["model_id"]

    rolled = client.post(f"/api/v1/prediction/{model_id}/rollback", headers=auth_headers)
    assert rolled.status_code == 200
    assert rolled.json()["status"] == "disabled"

    latest = client.get(f"/api/v1/analysis-runs/{run_id}/prediction", headers=auth_headers)
    assert latest.status_code == 200
    assert latest.json()["status"] == "disabled"


def test_simulation_seed_and_horizon_disclosure(client, auth_headers, monkeypatch):
    monkeypatch.setattr(settings, "FEATURE_SCENARIO_SIMULATION", True)
    _, _, run_id = _seed_workspace_and_run(client, auth_headers, include_due_at=True)

    sim_resp = client.post(
        "/api/v1/simulation/run",
        headers=auth_headers,
        json={
            "run_id": run_id,
            "resolver_capacity_baseline": 4,
            "capacity_delta": 1,
            "ping_pong_reduction_pct": 30.0,
        },
    )
    assert sim_resp.status_code == 200
    payload = sim_resp.json()
    assert payload["output_label"] == "Simulated estimate"
    assert payload["inputs"]["parameters"]["sim_horizon_hours"] == 720.0
    assert payload["inputs"]["parameters"]["seeds"] == [101, 202, 303, 404, 505]

    listed = client.get(f"/api/v1/analysis-runs/{run_id}/simulations", headers=auth_headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1


def test_knowledge_approval_isolation_and_langgraph_retrieval(client, auth_headers, monkeypatch):
    monkeypatch.setattr(settings, "AI_ENABLED", True)
    monkeypatch.setattr(settings, "FEATURE_AI_ANALYST", True)

    ws_id, _, run_id = _seed_workspace_and_run(client, auth_headers, include_due_at=True)

    # 1. Create a draft SOP document (must NOT appear in search or LangGraph before approval)
    created = client.post(
        f"/api/v1/workspaces/{ws_id}/knowledge-docs",
        headers=auth_headers,
        json={
            "title": "Service Desk Ping-Pong Mitigation Runbook",
            "section_label": "Section 4.2 Escalation Gates",
            "content_text": "Require Network Team L1 pre-check diagnostics before ticket reassignment to avoid ping-pong loops. Contact alice@example.com for escalation owner review.",
        },
    )
    assert created.status_code == 200
    doc = created.json()
    assert doc["status"] == "draft"
    doc_id = doc["id"]

    draft_search = client.get(
        f"/api/v1/workspaces/{ws_id}/knowledge-docs/search?q=ping-pong+reassignment",
        headers=auth_headers,
    )
    assert draft_search.status_code == 200
    assert draft_search.json() == []

    ask_before = client.post(
        "/api/v1/ai/ask",
        headers=auth_headers,
        json={"run_id": run_id, "question": "What does our ping-pong runbook say?"},
    )
    assert ask_before.status_code == 200
    assert "No approved workspace runbooks" in ask_before.json()["answer"]

    # 2. Approve SOP document -> search and LangGraph retrieve it with [DOC:...] citation & PII redaction
    approved = client.post(f"/api/v1/knowledge-docs/{doc_id}/approve", headers=auth_headers)
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"

    ok_search = client.get(
        f"/api/v1/workspaces/{ws_id}/knowledge-docs/search?q=ping-pong+reassignment",
        headers=auth_headers,
    )
    assert ok_search.status_code == 200
    hits = ok_search.json()
    assert len(hits) == 1
    assert hits[0]["citation"].startswith("DOC:")
    assert "alice@example.com" not in hits[0]["excerpt"]
    assert "[REDACTED_EMAIL]" in hits[0]["excerpt"]

    ask_after = client.post(
        "/api/v1/ai/ask",
        headers=auth_headers,
        json={"run_id": run_id, "question": "What does our ping-pong runbook say about escalation?"},
    )
    assert ask_after.status_code == 200
    ai_body = ask_after.json()
    assert ai_body["intent"] == "knowledge_sop"
    assert any(ref.startswith("DOC:") for ref in ai_body["evidence_refs"])
    assert "Network Team L1 pre-check diagnostics" in ai_body["answer"]

    # 3. Cross-workspace / unauthorized user isolation check
    outsider_headers = {"Authorization": "Bearer outsider-denied-token"}
    denied = client.get(
        f"/api/v1/workspaces/{ws_id}/knowledge-docs/search?q=ping-pong",
        headers=outsider_headers,
    )
    assert denied.status_code in (401, 403, 404)
