"""PDF container forensics: %%EOF revision splitting, text diff across saves, producer check."""
from __future__ import annotations

import difflib
import re

import pymupdf as fitz

SUSPICIOUS_TOOLS = [
    "photoshop", "illustrator", "ilovepdf", "smallpdf", "sejda", "canva",
    "foxit", "nitro", "pdfescape", "acrobat", "pdf-xchange", "pdffiller",
]


def _text(pdf_bytes: bytes) -> str:
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        return "\n".join(p.get_text("text") for p in doc).strip()


def _has_raster(pdf_bytes: bytes) -> bool:
    try:
        with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
            return any(p.get_images() for p in doc)
    except Exception:
        return False


def find_eof_markers(data: bytes) -> list[int]:
    return [m.end() for m in re.finditer(rb"%%EOF", data)]


def analyze_pdf_diff(file_bytes: bytes, filename: str) -> dict:
    if not filename.lower().endswith(".pdf"):
        return {
            "is_pdf": False, "revision_count": 1, "has_incremental_edits": False,
            "suspicious_producer": False, "producer_name": "Image upload (no PDF container)",
            "rev1_text": "", "rev2_text": "", "diff_lines": [], "diff_summary": "Raster image - no PDF revision history to inspect.",
            "diff_score": 0, "producer_score": 0, "revision_score": 0, "has_raster": True, "full_text": "",
        }

    eofs = find_eof_markers(file_bytes)
    revision_count = max(1, len(eofs))
    try:
        with fitz.open(stream=file_bytes, filetype="pdf") as doc:
            meta = doc.metadata or {}
            producer = str(meta.get("producer") or "").strip()
            creator = str(meta.get("creator") or "").strip()
            current = "\n".join(p.get_text("text") for p in doc).strip()
    except Exception as exc:
        raise ValueError(f"Unable to read PDF '{filename}': {exc}") from exc

    producer_name = "Unknown"
    if producer and creator and producer != creator:
        producer_name = f"{producer} / {creator}"
    elif producer or creator:
        producer_name = producer or creator
    suspicious = any(t in f"{producer} {creator}".lower() for t in SUSPICIOUS_TOOLS)

    rev1, has_edits, diff_lines = "", False, []
    summary = "Single PDF revision - no hidden edit history."
    if revision_count > 1:
        try:
            rev1 = _text(file_bytes[: eofs[0]])
            old, new = rev1.splitlines(), current.splitlines()
            has_edits = old != new
            diff_lines = list(difflib.unified_diff(old, new, "Revision 1 (Original)", "Revision 2 (Edited)", lineterm=""))
            summary = (f"{revision_count} saved revisions found; visible text changed between them."
                       if has_edits else
                       f"{revision_count} saved revisions found, but the visible text is identical (metadata/annotation save).")
        except Exception:
            rev1 = ""
            summary = f"{revision_count} revisions found; the earlier version could not be rebuilt."
    else:
        rev1 = current

    revision_score = 45 if has_edits else (10 if revision_count > 1 else 0)
    producer_score = 25 if suspicious else 0
    return {
        "is_pdf": True, "revision_count": revision_count, "has_incremental_edits": bool(has_edits),
        "suspicious_producer": bool(suspicious), "producer_name": producer_name,
        "rev1_text": rev1, "rev2_text": current, "diff_lines": diff_lines, "diff_summary": summary,
        "diff_score": revision_score + producer_score, "producer_score": producer_score,
        "revision_score": revision_score, "has_raster": _has_raster(file_bytes), "full_text": current,
    }
