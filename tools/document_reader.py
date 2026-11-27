"""PDF and technical text document extraction, configuration scanning, and safe local reader."""

from __future__ import annotations

import io
from pathlib import Path
import re
from typing import Any

from pypdf import PdfReader

from core.config import PROJECT_ROOT
from core.safety import ValidationError, validate_upload

_CONFIG_OR_ERROR_LINE = re.compile(
    r"(?i)(error|exception|failed|backoff|denied|timeout|port\b|image:|memory:|cpu:|replicas:|listen\s+\d+|upstream\b|limit)"
)


def extract_document_content(doc_bytes: bytes, filename: str) -> dict[str, Any]:
    """Validate and parse a PDF or plain-text technical document.

    Args:
        doc_bytes: Raw bytes of the uploaded PDF or text file.
        filename: Original filename for validation.

    Returns:
        Dictionary containing extracted text, page/section breakdown, and detected highlights.
    """
    safe_name, mime_type = validate_upload(doc_bytes, filename, category="document")

    pages: list[dict[str, Any]] = []
    highlights: list[str] = []

    if mime_type == "application/pdf":
        try:
            reader = PdfReader(io.BytesIO(doc_bytes))
            for idx, page in enumerate(reader.pages, start=1):
                page_text = (page.extract_text() or "").strip()
                pages.append({"page": idx, "text": page_text})
                for line in page_text.splitlines():
                    stripped = line.strip()
                    if stripped and _CONFIG_OR_ERROR_LINE.search(stripped) and len(highlights) < 20:
                        highlights.append(f"[Page {idx}] {stripped[:180]}")
        except Exception as exc:
            raise ValidationError(f"Unable to read PDF '{safe_name}': {exc}") from exc

        combined_text = "\n\n".join(
            f"--- Page {p['page']} ---\n{p['text']}" for p in pages if p["text"]
        )
        return {
            "filename": safe_name,
            "mime_type": mime_type,
            "page_count": len(pages),
            "extracted_text": combined_text,
            "detected_highlights": highlights,
            "size_bytes": len(doc_bytes),
        }

    # Plain-text / Markdown / YAML / Log / JSON
    decoded = doc_bytes.decode("utf-8")
    numbered_lines: list[str] = []
    for line_no, line in enumerate(decoded.splitlines(), start=1):
        numbered_lines.append(f"L{line_no:03d}: {line}")
        stripped = line.strip()
        if stripped and _CONFIG_OR_ERROR_LINE.search(stripped) and len(highlights) < 25:
            highlights.append(f"[L{line_no}] {stripped[:180]}")

    return {
        "filename": safe_name,
        "mime_type": mime_type,
        "page_count": 1,
        "line_count": len(numbered_lines),
        "extracted_text": "\n".join(numbered_lines),
        "detected_highlights": highlights,
        "size_bytes": len(doc_bytes),
    }


def read_local_reference_document(document_name: str) -> dict[str, Any]:
    """Read a reference runbook or configuration file stored in sample_data/documents.

    Args:
        document_name: Exact filename in sample_data/documents (e.g., 'kubernetes_runbook.pdf' or 'nginx_reverse_proxy.conf').

    Returns:
        Dictionary with extracted text, highlights, and metadata, or a 'not_found' status.
    """
    docs_dir = (PROJECT_ROOT / "sample_data" / "documents").resolve()
    candidate = (docs_dir / Path(document_name).name).resolve()
    if candidate.parent != docs_dir or not candidate.exists():
        available = [p.name for p in docs_dir.iterdir() if p.is_file()] if docs_dir.exists() else []
        return {
            "status": "not_found",
            "message": f"Document '{document_name}' not found in sample_data/documents.",
            "available_documents": available,
        }

    parsed = extract_document_content(candidate.read_bytes(), candidate.name)
    parsed["status"] = "ok"
    # Truncate returned text inside tool payload to keep context compact
    parsed["extracted_text"] = parsed["extracted_text"][:8000]
    return parsed
