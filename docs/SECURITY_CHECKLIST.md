# Security implementation checklist

Aligned with `OpsTrail_AI_Security_Privacy_and_Safety_Requirements_v1.0`.

## Do not use real operational data until all P0 items are complete

- [ ] Replace development bearer-token auth with managed OIDC identity and secure sessions.
- [ ] Implement and test the approved Owner / Analyst / Operations Manager / Viewer matrix.
- [ ] Enforce workspace object authorization on every read/write/list/download/export/delete/job operation.
- [ ] Configure private storage, short-lived signed URLs and production storage adapter credentials.
- [ ] Validate file byte limits, MIME/signature, supported types, parser bounds and cleanup.
- [ ] Isolate parsing/analytics workers; no shell execution or arbitrary network egress.
- [ ] Configure TLS, encryption at rest and managed secret storage.
- [ ] Redact raw rows, ticket text, personal data, tokens and provider payloads from logs.
- [ ] Define approved retention, deletion, export expiry and backup expiry lifecycle.
- [ ] Audit uploads, mapping changes, run creation, evidence access, action updates, exports and deletions.
- [ ] Complete privacy notice, processor/subprocessor review, incident owner and restore drill.
- [ ] Run IDOR, XSS, CSRF, upload abuse, CSV formula injection and deletion tests.

## P1 feature-specific gates

- [ ] Provider review and data minimisation before AI.
- [ ] Prompt-injection tests; uploaded text is data, never instruction.
- [ ] Typed allow-listed tools; no unrestricted DB/network/filesystem access.
- [ ] Validate every numerical AI claim against analytics output; at least 30 known-answer questions and 100% supported numeric correctness.
- [ ] Human confirmation before creating/updating an action.
- [ ] Prediction leakage audit, chronological splits, model card, calibration and disable switch.
- [ ] Simulation assumptions, observed-vs-simulated distinction, sensitivity and historical backtest.

## Current scaffold warnings

- `AUTH_MODE=dev_token` and `NEXT_PUBLIC_DEV_API_TOKEN` are local-development-only.
- Local filesystem storage is not a production object-store implementation.
- Dataset deletion lifecycle, secure signed downloads, full audit coverage and broad role matrix are not finished.
- Do not deploy the current scaffold to a public URL with the sample credentials.
