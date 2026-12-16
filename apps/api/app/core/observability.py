from __future__ import annotations

import json
import logging
import re
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence
from uuid import uuid4

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import (
    ConsoleSpanExporter,
    SimpleSpanProcessor,
    SpanExporter,
    SpanExportResult,
)
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from app.core.config import settings

request_id_ctx: ContextVar[str] = ContextVar("opstrail_request_id", default="")
correlation_id_ctx: ContextVar[str] = ContextVar("opstrail_correlation_id", default="")
actor_id_ctx: ContextVar[str] = ContextVar("opstrail_actor_id", default="")
workspace_id_ctx: ContextVar[str] = ContextVar("opstrail_workspace_id", default="")

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_BEARER_RE = re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE)
_SECRET_KV_RE = re.compile(r"(token|secret|password|api_key|x-goog-api-key)\s*[=:]\s*\S+", re.IGNORECASE)
_PROVIDER_KEY_RE = re.compile(r"(?:gsk_[A-Za-z0-9]{16,}|sk-or-v1-[A-Za-z0-9]{16,}|AIza[0-9A-Za-z_\-]{20,}|AQ\.[A-Za-z0-9_\-]{20,})")

_TRACER_PROVIDER: TracerProvider | None = None
_MEMORY_EXPORTER: InMemorySpanExporter | None = None
_INSTRUMENTED_APP_IDS: set[int] = set()


def new_id() -> str:
    return uuid4().hex


def get_request_id() -> str:
    return request_id_ctx.get() or ""


def get_correlation_id() -> str:
    return correlation_id_ctx.get() or get_request_id()


def sanitize_telemetry_value(val: object) -> object:
    """Scrub emails, Bearer tokens, and key-value secrets before storing telemetry."""
    if isinstance(val, str):
        cleaned = _EMAIL_RE.sub("[REDACTED_EMAIL]", val)
        cleaned = _BEARER_RE.sub("Bearer [REDACTED_TOKEN]", cleaned)
        cleaned = _SECRET_KV_RE.sub(r"\1=[REDACTED]", cleaned)
        cleaned = _PROVIDER_KEY_RE.sub("[REDACTED_API_KEY]", cleaned)
        return cleaned[:240]
    if isinstance(val, (int, float, bool)) or val is None:
        return val
    return sanitize_telemetry_value(str(val))


class LocalRedactingJsonlSpanExporter(SpanExporter):
    """Zero-cost local JSONL file span exporter with PII/secret redaction."""

    def __init__(self, target_file: Path) -> None:
        self.target_file = target_file

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        try:
            self.target_file.parent.mkdir(parents=True, exist_ok=True)
            lines: list[str] = []
            for span in spans:
                attrs = {
                    str(k): sanitize_telemetry_value(v)
                    for k, v in (span.attributes or {}).items()
                }
                rec = {
                    "trace_id": format(span.context.trace_id, "032x"),
                    "span_id": format(span.context.span_id, "016x"),
                    "name": span.name,
                    "start_time": span.start_time,
                    "end_time": span.end_time,
                    "status": str(span.status.status_code.name),
                    "attributes": attrs,
                }
                lines.append(json.dumps(rec, ensure_ascii=True))
            with self.target_file.open("a", encoding="utf-8") as fh:
                fh.write("\n".join(lines) + "\n")
            return SpanExportResult.SUCCESS
        except OSError:
            return SpanExportResult.FAILURE

    def shutdown(self) -> None:
        return None


def configure_opentelemetry() -> TracerProvider:
    """Configure local-only OpenTelemetry SDK tracing (external telemetry remains blocked)."""
    global _TRACER_PROVIDER, _MEMORY_EXPORTER
    if _TRACER_PROVIDER is not None:
        return _TRACER_PROVIDER

    if settings.ALLOW_EXTERNAL_TELEMETRY:
        raise RuntimeError("External telemetry cannot be enabled in zero_cost mode.")

    provider = TracerProvider(
        resource=Resource.create(
            {
                "service.name": "opstrail-api",
                "service.version": settings.APP_VERSION,
                "deployment.environment": settings.APP_ENV,
                "opstrail.cost_mode": settings.COST_MODE,
            }
        )
    )

    if settings.OTEL_ENABLED:
        mode = settings.OTEL_EXPORTER.lower().strip()
        if mode == "console":
            provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
        elif mode == "file":
            trace_path = Path(settings.STORAGE_ROOT) / settings.OTEL_LOCAL_TRACE_FILE
            provider.add_span_processor(SimpleSpanProcessor(LocalRedactingJsonlSpanExporter(trace_path)))
        _MEMORY_EXPORTER = InMemorySpanExporter()
        provider.add_span_processor(SimpleSpanProcessor(_MEMORY_EXPORTER))

    trace.set_tracer_provider(provider)
    _TRACER_PROVIDER = provider
    return provider


def get_in_memory_exporter() -> InMemorySpanExporter:
    configure_opentelemetry()
    assert _MEMORY_EXPORTER is not None
    return _MEMORY_EXPORTER


def get_tracer(name: str = "opstrail"):
    configure_opentelemetry()
    return trace.get_tracer(name)


def instrument_fastapi_app(app) -> None:
    """Attach local FastAPI OpenTelemetry middleware cleanly once per app instance."""
    if not settings.OTEL_ENABLED:
        return
    configure_opentelemetry()
    app_id = id(app)
    if app_id in _INSTRUMENTED_APP_IDS:
        return
    try:
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

        FastAPIInstrumentor.instrument_app(app)
        _INSTRUMENTED_APP_IDS.add(app_id)
    except Exception:
        # Never block FastAPI startup if optional ASGI instrumentation conflicts with ASGI test harness
        _INSTRUMENTED_APP_IDS.add(app_id)


class JsonStructuredFormatter(logging.Formatter):
    """Structured JSON log formatter emitting opaque identifiers without sensitive payloads."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "module": record.name,
            "message": record.getMessage(),
            "request_id": get_request_id() or None,
            "correlation_id": get_correlation_id() or None,
            "actor_id": actor_id_ctx.get() or None,
            "workspace_id": workspace_id_ctx.get() or None,
        }
        return json.dumps({k: v for k, v in payload.items() if v is not None}, ensure_ascii=True)
