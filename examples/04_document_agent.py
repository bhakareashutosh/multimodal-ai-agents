"""Example 04 — Technical Document & Configuration Agent

================================================================================
WHAT WE ARE BUILDING
  An ADK Document Agent that reads both a multi-page PDF runbook
  (`kubernetes_production_runbook.pdf`) using Gemini native PDF comprehension and
  a broken Nginx configuration file (`nginx_reverse_proxy.conf`), answering
  questions with supporting page/line citations.

WHY IT MATTERS
  Troubleshooting rarely happens in a vacuum—agents must cross-check live errors
  against team runbooks, architecture PDFs, and configuration files without
  hallucinating thresholds or ports.

PREREQUISITES
  - `GEMINI_API_KEY` set in `.env`
  - Sample documents generated (`python sample_data/generate_samples.py`)

HOW TO EXECUTE
  python examples/04_document_agent.py

EXPECTED OUTPUT
  - Structured `DocumentAnalysisResult` answering runbook memory limit questions
    with `[Page 1]` citations and pinpointing the missing semicolon in Nginx.

WHAT PARTICIPANTS SHOULD LEARN
  - Native PDF multimodal understanding vs line-numbered plain-text config parsing.
================================================================================
"""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agents.document_agent import analyze_document
from core.config import PROJECT_ROOT, get_settings
from core.logging_utils import configure_logging
from sample_data.generate_samples import generate_document_samples
from tools.document_reader import extract_document_content


def main() -> None:
    configure_logging()
    settings = get_settings()
    print("=== Workshop Example 04: Document Agent (PDF & Config Analysis) ===")

    docs_dir = PROJECT_ROOT / "sample_data" / "documents"
    pdf_path = docs_dir / "kubernetes_production_runbook.pdf"
    nginx_path = docs_dir / "nginx_reverse_proxy.conf"
    if not pdf_path.exists() or not nginx_path.exists():
        generate_document_samples()

    parsed_pdf = extract_document_content(pdf_path.read_bytes(), pdf_path.name)
    print(f"Verified PDF      : {pdf_path.name} ({parsed_pdf['page_count']} page(s))")
    print(f"Pre-flagged Lines : {parsed_pdf['detected_highlights'][:3]}")

    if not settings.has_api_key:
        print("\n[Setup Needed] Set GEMINI_API_KEY in `.env` to run live Document Agent Q&A.")
        return

    print("\n--- Querying PDF Runbook ---")
    pdf_res, pdf_trace = analyze_document(
        doc_bytes=pdf_path.read_bytes(),
        filename=pdf_path.name,
        question="What memory limit is required for metrics-ingestor and why does 128Mi fail?",
    )
    print(f"Document Type : {pdf_res.document_title_or_type}")
    print(f"Answer        : {pdf_res.answer}")
    print(f"Configs/Errors: {pdf_res.extracted_configs_and_errors}")
    print(f"References    : {pdf_res.supporting_references}")
    print(f"[Telemetry] latency={pdf_trace.latency_ms}ms | ~${pdf_trace.estimated_cost_usd:.6f}")

    print("\n--- Auditing Nginx Config ---")
    conf_res, _ = analyze_document(
        doc_bytes=nginx_path.read_bytes(),
        filename=nginx_path.name,
        question="Identify every configuration bug or port mismatch in this Nginx file with line numbers.",
    )
    print(f"Answer        : {conf_res.answer}")
    print(f"References    : {conf_res.supporting_references}")


if __name__ == "__main__":
    main()
