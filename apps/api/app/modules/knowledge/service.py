"""Zero-cost workspace-scoped SOP / runbook retrieval (no paid embeddings or external vector SaaS)."""

from __future__ import annotations

import hashlib
import re
from typing import Any

from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.db.models import KnowledgeDocument
from app.services.audit import redact_text

TOKEN_RE = re.compile(r"[a-z0-9_]{2,}")


def create_knowledge_document(
    db: Session,
    *,
    workspace_id: str,
    title: str,
    section_label: str,
    content_text: str,
    actor_id: str,
) -> KnowledgeDocument:
    cleaned_body = redact_text(content_text.strip())[:20000]
    digest = hashlib.sha256(cleaned_body.encode("utf-8")).hexdigest()
    doc = KnowledgeDocument(
        workspace_id=workspace_id,
        title=title.strip()[:200],
        section_label=section_label.strip()[:120] or "General Runbook",
        doc_version=1,
        status="draft",
        content_text=cleaned_body,
        content_sha256=digest,
        created_by=actor_id,
    )
    db.add(doc)
    db.flush()
    return doc


def search_approved_knowledge(
    db: Session,
    *,
    workspace_id: str,
    query: str,
    limit: int = 4,
) -> list[dict[str, Any]]:
    """Rank strictly approved workspace runbooks via zero-cost local lexical scoring."""
    q_clean = (query or "").strip().lower()
    if not q_clean:
        return []
    q_tokens = set(TOKEN_RE.findall(q_clean))
    if not q_tokens:
        return []

    rows = (
        db.query(KnowledgeDocument)
        .filter(
            KnowledgeDocument.workspace_id == workspace_id,
            KnowledgeDocument.status == "approved",
        )
        .order_by(desc(KnowledgeDocument.updated_at))
        .limit(100)
        .all()
    )

    scored: list[tuple[float, KnowledgeDocument]] = []
    for doc in rows:
        haystack = f"{doc.title} {doc.section_label} {doc.content_text}".lower()
        doc_tokens = set(TOKEN_RE.findall(haystack))
        overlap = len(q_tokens & doc_tokens)
        if overlap == 0 and q_clean not in haystack:
            continue
        phrase_bonus = 2.0 if q_clean in haystack else 0.0
        title_bonus = 0.5 * len(q_tokens & set(TOKEN_RE.findall(doc.title.lower())))
        score = round(overlap + phrase_bonus + title_bonus, 2)
        scored.append((score, doc))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    results: list[dict[str, Any]] = []
    for score, doc in scored[: max(1, min(int(limit), 10))]:
        excerpt = redact_text(doc.content_text[:320]).replace("\n", " ")
        results.append(
            {
                "doc_id": doc.id,
                "citation": f"DOC:{doc.id[:8]} v{doc.doc_version} §{doc.section_label}",
                "title": doc.title,
                "section_label": doc.section_label,
                "doc_version": doc.doc_version,
                "score": score,
                "excerpt": excerpt,
            }
        )
    return results
