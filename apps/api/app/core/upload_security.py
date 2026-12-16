from __future__ import annotations

import gzip
import io
import zipfile
from pathlib import Path

import defusedxml.ElementTree as DefusedET
from defusedxml.common import DefusedXmlException
from fastapi import HTTPException

from app.core.config import settings

COMPOUND_GZ_INNER_EXTS = {".csv", ".tsv", ".txt", ".log", ".xes", ".xml", ".json", ".jsonl", ".ndjson", ".yaml", ".yml"}
SUPPORTED_FORMATS_LABEL = ".csv, .tsv, .txt, .log, .xlsx, .xes, .xml, .json, .jsonl, .ndjson, .parquet, .yaml, .yml, or .gz"

DISALLOWED_ARCHIVE_AND_BIN_PREFIXES: tuple[tuple[bytes, str], ...] = (
    (b"PK\x03\x04", "Archive or binary Office container rejected for this extension."),
    (b"%PDF-", "PDF document rejected; upload tabular event-log data instead."),
    (b"MZ", "Executable binary payload rejected."),
    (b"\x7fELF", "Executable binary payload rejected."),
    (b"\x1f\x8b", "Compressed gzip payload must use a .gz extension."),
)


def resolve_upload_format(filename: str) -> str:
    """Resolve safe canonical source_format string (<=10 chars) and enforce allowed extension policy."""
    path = Path(filename or "")
    suffixes = [s.lower() for s in path.suffixes]
    if not suffixes:
        raise HTTPException(status_code=400, detail=f"Missing file extension. Supported: {SUPPORTED_FORMATS_LABEL}.")

    last = suffixes[-1]
    if last not in settings.allowed_extensions:
        raise HTTPException(status_code=400, detail=f"Unsupported file extension '{last}'. Use {SUPPORTED_FORMATS_LABEL}.")

    if last == ".gz" and len(suffixes) >= 2 and suffixes[-2] in COMPOUND_GZ_INNER_EXTS:
        compound = f"{suffixes[-2].lstrip('.')}.gz"
        if len(compound) <= 10:
            return compound
    return last.lstrip(".")[:10]


def safe_decompress_gzip(content: bytes) -> bytes:
    """Decompress gzip upload with strict bounded output cap to block gzip bombs."""
    max_decompressed = max(settings.MAX_UPLOAD_BYTES * 2, 100 * 1024 * 1024)
    out = io.BytesIO()
    total = 0
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(content), mode="rb") as gz:
            while True:
                chunk = gz.read(65536)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_decompressed:
                    raise HTTPException(
                        status_code=413,
                        detail="Decompressed .gz upload exceeds safe size limit (gzip-bomb guard).",
                    )
                out.write(chunk)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Malformed or corrupted .gz archive.") from exc
    result = out.getvalue()
    if not result:
        raise HTTPException(status_code=400, detail="Compressed .gz file expanded to empty payload.")
    return result


def sniff_plain_format(data: bytes) -> str:
    stripped = data.lstrip()
    if stripped.startswith(b"<log") or b"<trace" in stripped[:2048]:
        return "xes"
    if stripped.startswith(b"<"):
        return "xml"
    if stripped.startswith((b"{", b"[")):
        first_line = stripped.splitlines()[0] if stripped.splitlines() else stripped
        if stripped.startswith(b"{") and b"\n" in stripped and not stripped.rstrip().endswith(b"]"):
            try:
                import json

                json.loads(first_line.decode("utf-8"))
                return "jsonl"
            except Exception:
                pass
        return "json"
    return "csv"


def _inspect_xlsx_zip(content: bytes) -> None:
    if not content[:4] == b"PK\x03\x04":
        raise HTTPException(status_code=400, detail="XLSX file does not have a valid OOXML ZIP signature.")
    max_decompressed = max(settings.MAX_UPLOAD_BYTES * 2, 100 * 1024 * 1024)
    try:
        with zipfile.ZipFile(io.BytesIO(content), mode="r") as zf:
            infos = zf.infolist()
            if len(infos) > 250:
                raise HTTPException(status_code=400, detail="XLSX workbook contains too many archive entries.")
            total_uncompressed = sum(info.file_size for info in infos)
            if total_uncompressed > max_decompressed:
                raise HTTPException(status_code=413, detail="XLSX uncompressed XML exceeds safe size limit.")
            names = {info.filename for info in infos}
            if "xl/vbaProject.bin" in names or any(n.lower().endswith(".bin") for n in names if "vba" in n.lower()):
                raise HTTPException(status_code=400, detail="Macro-enabled Excel workbooks are rejected by policy.")
            if "[Content_Types].xml" not in names or "xl/workbook.xml" not in names:
                raise HTTPException(status_code=400, detail="Invalid XLSX structure: missing workbook metadata.")
            for xml_name in ("[Content_Types].xml", "xl/workbook.xml"):
                raw_xml = zf.read(xml_name)
                if b"<!DOCTYPE" in raw_xml[:4096].upper() or b"<!ENTITY" in raw_xml[:4096].upper():
                    raise HTTPException(status_code=400, detail="DTD/ENTITY declarations forbidden inside XLSX XML.")
                DefusedET.fromstring(raw_xml)
    except HTTPException:
        raise
    except DefusedXmlException as exc:
        raise HTTPException(status_code=400, detail="Unsafe XML construct detected inside XLSX workbook.") from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Malformed XLSX archive.") from exc


def inspect_upload_payload(content: bytes, source_format: str) -> None:
    """Validate signature/magic headers, archive safety, control bytes, and XXE rules per format."""
    if not content:
        raise HTTPException(status_code=400, detail="Empty upload.")
    if len(content) > settings.MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Upload exceeds configured size limit.")

    fmt = source_format.lower().lstrip(".")
    head = content[:8192]

    # Always block executables and PDF across every extension
    if head.startswith((b"MZ", b"\x7fELF")):
        raise HTTPException(status_code=400, detail="Executable binary payload rejected.")
    if head.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="PDF document rejected; upload structured event-log data.")

    if fmt == "xlsx":
        _inspect_xlsx_zip(content)
        return

    if fmt == "parquet":
        if len(content) < 12 or content[:4] != b"PAR1" or content[-4:] != b"PAR1":
            raise HTTPException(status_code=400, detail="Parquet upload missing required PAR1 header/footer magic.")
        return

    if fmt == "gz" or fmt.endswith(".gz"):
        if not head.startswith(b"\x1f\x8b"):
            raise HTTPException(status_code=400, detail="File with .gz extension does not contain a valid gzip header.")
        inner_bytes = safe_decompress_gzip(content)
        inner_fmt = fmt[:-3] if fmt.endswith(".gz") and len(fmt) > 3 else sniff_plain_format(inner_bytes)
        inspect_upload_payload(inner_bytes, inner_fmt)
        return

    for magic, reason in DISALLOWED_ARCHIVE_AND_BIN_PREFIXES:
        if head.startswith(magic):
            raise HTTPException(status_code=400, detail=reason)

    # Reject binary NUL-heavy payloads masquerading as text/XML/JSON/YAML
    if head.count(b"\x00") > 0:
        raise HTTPException(status_code=400, detail="Binary content is not allowed in text/XML/JSON uploads.")

    if fmt in {"xes", "xml"}:
        upper = head.upper()
        if b"<!DOCTYPE" in upper or b"<!ENTITY" in upper:
            raise HTTPException(status_code=400, detail="XML DTD/ENTITY declarations are forbidden.")
        stripped = content.lstrip()
        if not stripped.startswith(b"<"):
            raise HTTPException(status_code=400, detail="XML/XES upload does not contain valid XML markup.")
        try:
            root = DefusedET.fromstring(content)
        except DefusedXmlException as exc:
            raise HTTPException(status_code=400, detail="Unsafe XML construct detected in upload.") from exc
        except Exception as exc:
            raise HTTPException(status_code=400, detail="Malformed XML structure.") from exc
        if fmt == "xes" and not root.tag.lower().endswith("log"):
            raise HTTPException(status_code=400, detail="XES file root element must be <log>.")
        return

    text_formats = {"csv", "tsv", "txt", "log", "json", "jsonl", "ndjson", "yaml", "yml"}
    if fmt not in text_formats:
        raise HTTPException(status_code=400, detail=f"Unsupported file format '{fmt}'. Use {SUPPORTED_FORMATS_LABEL}.")
