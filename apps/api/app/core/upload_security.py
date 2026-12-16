from __future__ import annotations

import defusedxml.ElementTree as DefusedET
from fastapi import HTTPException

from app.core.config import settings

DISALLOWED_MAGIC_PREFIXES: tuple[tuple[bytes, str], ...] = (
    (b"PK\x03\x04", "Archive or binary Office container rejected; upload plain CSV or XES XML."),
    (b"%PDF-", "PDF document rejected; upload event-log CSV or XES XML."),
    (b"MZ", "Executable binary payload rejected."),
    (b"\x7fELF", "Executable binary payload rejected."),
    (b"\x1f\x8b", "Compressed gzip payload must be decompressed before CSV/XES upload."),
)


def inspect_upload_payload(content: bytes, source_format: str) -> None:
    """Validate signature/magic headers, control bytes, and XML XXE safety for quarantined files."""
    if not content:
        raise HTTPException(status_code=400, detail="Empty upload.")
    if len(content) > settings.MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Upload exceeds configured size limit.")

    head = content[:8192]
    for magic, reason in DISALLOWED_MAGIC_PREFIXES:
        if head.startswith(magic):
            raise HTTPException(status_code=400, detail=reason)

    # Reject binary NUL-heavy payloads masquerading as text CSV/XML
    if head.count(b"\x00") > 0:
        raise HTTPException(status_code=400, detail="Binary content is not allowed in CSV/XES uploads.")

    fmt = source_format.lower().lstrip(".")
    if fmt == "xes":
        upper = head.upper()
        if b"<!DOCTYPE" in upper or b"<!ENTITY" in upper:
            raise HTTPException(status_code=400, detail="XML DTD/ENTITY declarations are forbidden in XES uploads.")
        stripped = content.lstrip()
        if not (stripped.startswith(b"<")):
            raise HTTPException(status_code=400, detail="XES upload does not contain valid XML markup.")
        try:
            root = DefusedET.fromstring(content)
        except DefusedET.DefusedXmlException as exc:
            raise HTTPException(status_code=400, detail="Unsafe XML construct detected in XES upload.") from exc
        except Exception as exc:
            raise HTTPException(status_code=400, detail="Malformed XES XML structure.") from exc
        if not root.tag.lower().endswith("log"):
            raise HTTPException(status_code=400, detail="XES file root element must be <log>.")
    elif fmt != "csv":
        raise HTTPException(status_code=400, detail="Unsupported file format. Use CSV or XES.")
