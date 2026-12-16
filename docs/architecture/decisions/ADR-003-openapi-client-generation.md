# ADR-003: OpenAPI-Generated Angular API Client & Compatibility Policy

- **Status:** Accepted
- **Date:** 2026-12-13

## Context
Hand-maintained TypeScript interfaces (`apps/web/src/lib/api.ts`) easily drift from FastAPI schemas and conceal breaking contract changes until runtime.

## Decision
1. FastAPI `/api/v1` Pydantic schemas and explicit `response_model` annotations are the single source of truth for REST contracts.
2. Export the versioned OpenAPI specification to `contracts/openapi/openapi.json` via a deterministic script (`scripts/export_openapi.py`).
3. Generate strongly typed Angular TypeScript interfaces and client services from `contracts/openapi/openapi.json` into `frontend-angular/src/app/api/` (generated code must never be hand-edited).
4. Enforce a unified API error envelope across all `/api/v1` error responses:
   ```json
   {
     "code": "CONFLICT",
     "message": "Human-safe summary without internals or stack traces.",
     "request_id": "...",
     "correlation_id": "...",
     "field_errors": []
   }
   ```
5. CI checks validate that `contracts/openapi/openapi.json` and `frontend-angular/src/app/api/` match the current FastAPI schema.

## Consequences
- Eliminates manual DTO duplication between Python and Angular.
- Requires FastAPI route handlers to define explicit Pydantic response models rather than returning untyped dictionaries.
