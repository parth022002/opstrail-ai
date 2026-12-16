# Data model — starter baseline

The ORM schema is in `apps/api/app/db/models.py`.

```text
Workspace 1 ─── * Membership
    │
    └──── 1 ─── * Dataset 1 ─── * DatasetVersion 1 ─── * MappingProfile (version-scoped)
                                             │
                                             └──── * AnalysisRun
                                                       ├──── * Finding
                                                       │        └──── * ImprovementAction
                                                       └──── manifest + result JSON

Workspace ─── * AuditEvent
```

## Core records

- **Workspace:** tenant and process template.
- **Membership:** user-to-workspace role. API authorization must check this record server-side.
- **Dataset:** logical source collection and status.
- **DatasetVersion:** immutable uploaded raw object, checksum, size, readiness and normalized object reference.
- **MappingProfile:** source-to-canonical field mapping and explicit semantic confirmation.
- **AnalysisRun:** immutable run manifest, filters, metric version, job status and computed result summary.
- **Finding:** reviewed, persisted analytical pattern tied to a run and evidence/limitations metadata.
- **ImprovementAction:** human-owned hypothesis, owner label, target KPI, baseline, due/review date and status.
- **AuditEvent:** safe metadata for consequential activity; no raw payloads.

## Canonical event fields

Required: `case_id` source field, `activity`, `timestamp`. Optional when present and semantically confirmed: `event_id`, `lifecycle`, `resource`, `queue`, `priority`, `status`.

The starter canonicalizer creates an HMAC-based `case_ref` and a masked case label. The raw source file remains immutable and access-restricted. The HMAC key must be unique and secret outside local development.

## Versioning and lineage

Never overwrite an existing raw upload or prior analysis output. A changed file or mapping creates a new version/run. Every run manifest records source checksum, dataset version, mapping profile, metric version, filters and code implementation marker. Expand this to a formal versioned manifest with output hashes and all exclusions before production.
