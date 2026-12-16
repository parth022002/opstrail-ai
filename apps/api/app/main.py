from __future__ import annotations

import logging
import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import router
from app.core.config import settings
from app.core.errors import register_exception_handlers
from app.core.observability import (
    JsonStructuredFormatter,
    correlation_id_ctx,
    instrument_fastapi_app,
    new_id,
    request_id_ctx,
)
from app.services.audit import RedactingLogFilter

_handler = logging.StreamHandler()
_handler.setFormatter(JsonStructuredFormatter())
_handler.addFilter(RedactingLogFilter())

opstrail_logger = logging.getLogger("opstrail")
if not opstrail_logger.handlers:
    opstrail_logger.addHandler(_handler)
opstrail_logger.setLevel(logging.INFO)
logging.getLogger().addFilter(RedactingLogFilter())

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="OpsTrail AI — Incident & Service Operations Process Intelligence API",
    docs_url="/docs" if settings.APP_ENV.lower() == "development" else None,
    redoc_url=None,
)

register_exception_handlers(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=settings.CORS_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "Idempotency-Key",
        "If-Match",
        "X-Demo-Role",
        "X-Request-ID",
        "X-Correlation-ID",
    ],
    expose_headers=["X-Request-ID", "X-Correlation-ID", "ETag"],
)


RATE_LIMITED_PATHS = {
    f"{settings.API_V1_PREFIX}/assistant/ask",
    f"{settings.API_V1_PREFIX}/ai/ask",
    f"{settings.API_V1_PREFIX}/auth/showcase-session",
}
_rate_buckets: dict[tuple[str, str], deque[float]] = defaultdict(deque)
_rate_lock = Lock()


def reset_rate_limiter() -> None:
    with _rate_lock:
        _rate_buckets.clear()


@app.middleware("http")
async def correlation_and_security_headers_middleware(request: Request, call_next):
    req_id = (request.headers.get("X-Request-ID") or "").strip()[:80] or new_id()
    corr_id = (request.headers.get("X-Correlation-ID") or "").strip()[:80] or req_id
    t_req = request_id_ctx.set(req_id)
    t_corr = correlation_id_ctx.set(corr_id)
    try:
        ctype = (request.headers.get("content-type") or "").lower()
        clen_hdr = request.headers.get("content-length")
        if clen_hdr and "multipart/form-data" not in ctype:
            try:
                if int(clen_hdr) > settings.MAX_JSON_BODY_BYTES:
                    return JSONResponse(
                        status_code=413,
                        content={"code": "PAYLOAD_TOO_LARGE", "detail": "Request JSON body exceeds configured limit."},
                    )
            except ValueError:
                pass

        if settings.RATE_LIMIT_ENABLED and request.method == "POST" and request.url.path in RATE_LIMITED_PATHS:
            client_ip = (request.client.host if request.client else "unknown") or "unknown"
            now = time.monotonic()
            bucket_key = (client_ip, request.url.path)
            with _rate_lock:
                q = _rate_buckets[bucket_key]
                while q and (now - q[0]) > 60.0:
                    q.popleft()
                if len(q) >= settings.RATE_LIMIT_RPM:
                    return JSONResponse(
                        status_code=429,
                        headers={"Retry-After": "60", "X-Request-ID": req_id, "X-Correlation-ID": corr_id},
                        content={
                            "code": "RATE_LIMITED",
                            "detail": "Too many AI/session requests. Please wait a minute before retrying.",
                        },
                    )
                q.append(now)

        response = await call_next(request)
        response.headers["X-Request-ID"] = req_id
        response.headers["X-Correlation-ID"] = corr_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if request.url.path.startswith(settings.API_V1_PREFIX):
            response.headers["Cache-Control"] = "no-store"
        return response
    finally:
        request_id_ctx.reset(t_req)
        correlation_id_ctx.reset(t_corr)


app.include_router(router, prefix=settings.API_V1_PREFIX)
instrument_fastapi_app(app)


@app.get("/health")
def root_health():
    return {"status": "ok", "service": "opstrail-api", "version": settings.APP_VERSION}
