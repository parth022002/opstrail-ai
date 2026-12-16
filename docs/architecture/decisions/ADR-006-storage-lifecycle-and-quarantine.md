# ADR-006: Private Object-Storage Lifecycle & Upload Quarantine

- **Status:** Accepted
- **Date:** 2026-12-13

## Context
Untrusted CSV and XES uploads expose parsers and users to XML entity expansion (XXE), path traversal, oversized payloads/memory exhaustion, spreadsheet formula injection, and XSS payloads embedded in activity labels.

## Decision
1. **Generated Storage Keys Only:** Never use uploaded filenames as storage keys or filesystem paths. Keys follow server-generated UUID structures scoped by `workspace_id`.
2. **Quarantine-to-Approved Lifecycle:**
   - **Step 1 (Quarantine):** Initial HTTP upload saves bytes to `workspaces/{workspace_id}/quarantine/{dataset_id}/{version_id}/raw{ext}` (`quarantine_object_key`).
   - **Step 2 (Scan & Structural Guard):** Enforce max byte size, per-workspace quota (`MAX_WORKSPACE_STORAGE_BYTES`), file magic/header inspection (reject binary executables/ZIP archives masquerading as `.csv`/`.xes`), strict XML safety via `defusedxml`, max rows, max columns, and max cell length.
   - **Step 3 (Promotion to Immutable Approved Source):** Upon passing initial validation, copy/promote payload to `workspaces/{workspace_id}/datasets/{dataset_id}/versions/{version_id}/approved{ext}` (`raw_object_key`), clean up the quarantine object, record SHA-256, and generate the normalized canonical artifact (`canonical.parquet` or `canonical.csv.gz`). If validation fails permanently, mark version invalid and purge quarantine payload cleanly or hold for error inspection within policy limits.
3. **Private Access & Short-Lived Signed Downloads:** Raw and derived artifacts live outside public web roots. Downloads use HMAC-signed short-lived object-scoped tokens (`GET /api/v1/reports/{id}/download?token=...`) and formula-neutralized CSV outputs (`'`, `=`, `+`, `-`, `@`, tab/CR prefixes escaped).

## Consequences
- Prevents malformed or malicious uploads from reaching canonical artifacts or exports.
- Requires both `LocalStorage` (development) and `S3Storage` (production) adapters to support prefix deletion and atomic promotion/cleanup.
