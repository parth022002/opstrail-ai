# Data Handling, Privacy & Retention Policy

**Applies To:** All uploaded event logs (`.csv`, `.tsv`, `.txt`, `.log`, `.xlsx`, `.xes`, `.xml`, `.json`, `.jsonl`, `.ndjson`, `.parquet`, `.yaml`, `.yml`, `.gz`), canonical normalized artifacts (`Parquet` / `CSV.gz`), database rows, exports, local AI prompts, and OpenTelemetry logs.

---

## 1. Storage Zones & Lifecycle
1. **Quarantine Zone (`quarantine/`):** Every uploaded byte stream lands in a generated object key (`workspaces/{ws_id}/datasets/{ds_id}/v{ver}/quarantine/...`) — raw client filenames are never used as filesystem paths or object keys. Path traversal (`..`, `/` prefixes) is blocked and logged.
2. **Validation & Anti-Abuse Gate:** Enforces bounded byte size (`MAX_UPLOAD_BYTES`), row/column caps (`MAX_UPLOAD_ROWS`, `MAX_UPLOAD_COLUMNS`), max cell lengths (`MAX_FIELD_LENGTH`), workspace byte quotas (`MAX_WORKSPACE_STORAGE_BYTES`), per-format magic sniffing (`PAR1` Parquet, `PK\x03\x04` macro-free XLSX, bounded `.gz`), `defusedxml` XXE prevention for XES/XML/XLSX, API rate limiting (`RATE_LIMIT_RPM`), JSON payload caps (`MAX_JSON_BODY_BYTES`), and CSV formula injection sanitization on exports (`=`, `+`, `-`, `@` prefix escaping).
3. **Approved Immutable Zone (`approved/`):** Once structurally validated via Pandera + domain rules, source files are stored immutably with SHA-256 digests (`checksum_sha256`). Subsequent mapping corrections create new immutable dataset versions; historical raw events are never silently deleted or rewritten.
4. **Private Web Separation:** Storage resides outside any web-served static root (`./data/private` locally, or `STORAGE_ROOT`). Signed download URLs expire (`EXPORT_TTL_HOURS`, default 7 days).

## 2. PII & Identifier Protection
- **HMAC Case Pseudonymization:** Canonical artifacts store HMAC-SHA256 `case_token` alongside explicit opt-in drill-down attributes (`CASE_ID_HMAC_KEY`), refusing default local keys when `APP_ENV=production`.
- **AI Prompt Minimization:** Only aggregate metrics, anonymized case tokens, activity names, and bounded truncated snippets flow to local Ollama (`OLLAMA_BASE_URL` loopback/host-gateway only). Emails, phone numbers, credentials, and excluded privacy columns (`privacy_exclusions_json`) are redacted before reaching model context or OTel traces.

## 3. Deletion, Retention & Backups
- Workspaces define configurable retention windows (`retention_days`, default `180`), soft-deletion flags (`is_deleted`), and append-only `audit_events`.
- Database backups and storage snapshots created manually by operators retain copies according to host backup retention and must be purged when exercising hard deletion of a local environment.
