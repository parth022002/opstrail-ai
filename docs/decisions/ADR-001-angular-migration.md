# ADR-001: Replace Next.js Frontend with Modern Angular

- **Status:** Accepted
- **Date:** 2026-12-13
- **Supersedes:** Starter-kit Next.js/React frontend direction (`apps/web/`)

## Context
OpsTrail AI requires a strongly typed, enterprise-maintainable web application for IT incident process mining, schema mapping, data readiness validation, evidence-backed investigations, improvement governance, and audited exports. The Architecture Change Proposal v1.0 mandates migrating the presentation layer from Next.js/React to modern Angular + TypeScript while leaving domain rules, permissions, and analytics strictly on the FastAPI/Python backend.

## Decision
1. Create a new frontend application at `frontend-angular/` built with **modern Angular** (current supported major release, never AngularJS 1.x), TypeScript strict mode, standalone components, lazy-loaded feature routes, Angular Router, Signals (UI/derived state), RxJS (HTTP/polling streams), Typed Reactive Forms, Angular Material/CDK themed with OpsTrail brand tokens, and Plotly.js for analytical visualizations.
2. Centralize all backend communication through OpenAPI-generated services in `frontend-angular/src/app/api/` wrapped by feature facades and HTTP interceptors (`X-Correlation-ID`, session/auth, normalized error envelope).
3. Retain `apps/web/` untouched during migration as an archived/reference baseline until all P0 Angular workflows achieve functional, visual, accessibility, and security parity and receive explicit removal sign-off.

## Consequences
- **Positive:** Uniform form typing, strict DI/module boundaries, clear separation between API DTOs and view components, and consistent enterprise UI patterns via themed Material/CDK components.
- **Negative / Trade-off:** Two frontend directories coexist temporarily (`apps/web/` and `frontend-angular/`). Mitigated by freezing `apps/web/` and routing Docker Compose, CI, and developer docs to `frontend-angular/` once P0 parity tests pass.
- **Exit Criteria:** P0 workflow (`workspace -> upload -> mapping -> validation -> run status -> process discovery -> KPIs -> investigations -> improvements -> reports`) passes unit, contract, security, accessibility, and Playwright E2E suites.
