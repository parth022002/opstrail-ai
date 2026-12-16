from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.core.observability import get_correlation_id, get_request_id


class FieldErrorItem(BaseModel):
    field: str
    message: str
    code: str = "validation_error"


class ErrorEnvelope(BaseModel):
    code: str
    message: str
    detail: str
    request_id: str | None = None
    correlation_id: str | None = None
    field_errors: list[FieldErrorItem] = Field(default_factory=list)


STATUS_CODES = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    409: "CONFLICT",
    413: "PAYLOAD_TOO_LARGE",
    422: "VALIDATION_ERROR",
    503: "SERVICE_UNAVAILABLE",
}


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
        msg = exc.detail if isinstance(exc.detail, str) else "Request failed"
        code = STATUS_CODES.get(exc.status_code, "HTTP_ERROR")
        envelope = ErrorEnvelope(
            code=code,
            message=msg,
            detail=msg,
            request_id=get_request_id() or None,
            correlation_id=get_correlation_id() or None,
            field_errors=[],
        )
        return JSONResponse(status_code=exc.status_code, content=envelope.model_dump(), headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        field_errors = [
            FieldErrorItem(
                field=".".join(str(x) for x in err.get("loc", []) if x != "body") or "request",
                message=str(err.get("msg", "Invalid value")),
                code=str(err.get("type", "validation_error")),
            )
            for err in exc.errors()[:20]
        ]
        msg = "Request validation failed"
        envelope = ErrorEnvelope(
            code="VALIDATION_ERROR",
            message=msg,
            detail=msg,
            request_id=get_request_id() or None,
            correlation_id=get_correlation_id() or None,
            field_errors=field_errors,
        )
        return JSONResponse(status_code=422, content=envelope.model_dump())

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        msg = "An internal error occurred while processing your request."
        envelope = ErrorEnvelope(
            code="INTERNAL_ERROR",
            message=msg,
            detail=msg,
            request_id=get_request_id() or None,
            correlation_id=get_correlation_id() or None,
            field_errors=[],
        )
        return JSONResponse(status_code=500, content=envelope.model_dump())
