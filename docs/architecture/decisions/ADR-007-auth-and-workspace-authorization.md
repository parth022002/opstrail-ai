# ADR-007: Authentication Provider, Session Model & Workspace Authorization

- **Status:** Accepted
- **Date:** 2026-12-13

## Context
The browser must never enforce authorization alone or carry privileged database/storage credentials. Development convenience must not weaken production fail-closed behavior.

## Decision
1. **Server-Side Authorization Authority:** FastAPI validates identity and enforces tenant-scoped RBAC (`owner`, `analyst`, `operations_manager`, `viewer`) in repository/application queries on every read, list, create, update, run, export, and delete endpoint.
2. **Anti-Enumeration:** Non-members receive HTTP `404` for tenant-scoped resources; insufficient role permissions receive `403`.
3. **Auth Modes & Fail-Closed Production Guard:**
   - `AUTH_MODE=oidc_jwks`: Verifies signed JWT/OIDC tokens via JWKS URL/issuer/audience (optional `HttpOnly` secure session cookie exchange).
   - `AUTH_MODE=dev_token` / `dev_session`: Strictly restricted to `APP_ENV in {"development", "test"}`; API startup fails immediately if enabled when `APP_ENV == "production"`.
4. **Angular Auth Handling:** Angular routes use guards for UX navigation flow only; an HTTP interceptor attaches dev/session credentials securely without logging tokens to console, DOM storage telemetry, or error logs.

## Consequences
- Allows smooth local POC testing while guaranteeing fail-closed OIDC/JWKS enforcement in shared/production deployments.
