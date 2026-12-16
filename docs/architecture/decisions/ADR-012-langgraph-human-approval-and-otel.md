# ADR-012: Single Controlled LangGraph Analyst with Human Approval & Local OpenTelemetry

**Status:** Accepted  
**Date:** 2026-12-14  
**Context:** The Zero-Cost Enhancement Specification forbids unconstrained multi-agent swarms and arbitrary SQL/code execution by LLMs, while requiring durable human approval checkpoints and local observability without paid tracing platforms.

## Decision
1. Orchestrate the AI Process Analyst via a single controlled **LangGraph (`langgraph==1.3.3`, MIT)** state graph (`authorize_request -> classify_intent -> resolve_context -> call_analytics_tools -> validate_tool_result -> compose_answer -> verify_claims -> prepare_action -> human_approval -> commit_approved_action`).
2. Persist human-approval thread checkpoints directly inside the existing relational database (`ai_approval_threads` table in PostgreSQL / SQLite dev) rather than provisioning a separate checkpoint database.
3. Enforce fresh RBAC authorization checks (`require_workspace` / editor+ role) and `Idempotency-Key`/thread-status guards at `commit_approved_action` so unapproved drafts never mutate `improvement_actions` and duplicate approval requests never create duplicate actions.
4. Instrument FastAPI and LangGraph runs using **OpenTelemetry SDK (`1.46.1`, Apache-2.0)** with `ConsoleSpanExporter` / local redacted JSONL file exporter (`./data/private/traces/otel-spans.jsonl`). External OTLP exporters remain disabled when `ALLOW_EXTERNAL_TELEMETRY=false`; optional self-hosted Langfuse is exposed only via a non-default `--profile langfuse` Compose definition.
