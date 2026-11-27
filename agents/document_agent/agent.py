"""Document Specialist Agent implemented with Google ADK LlmAgent."""

from __future__ import annotations

from google.adk.agents import LlmAgent
from google.genai import types

from agents.document_agent.prompts import (
    DOCUMENT_AGENT_INSTRUCTION,
    DOCUMENT_DELEGATE_INSTRUCTION,
)
from agents.runner_utils import execute_adk_agent
from core.config import get_settings
from core.safety import validate_prompt_input
from core.schemas import AgentExecutionTrace, DocumentAnalysisResult
from memory.memory_manager import GLOBAL_MEMORY
from tools.document_reader import extract_document_content, read_local_reference_document


def create_document_agent(
    model: str | None = None,
    structured: bool = True,
    name: str | None = None,
) -> LlmAgent:
    """Build a fresh Google ADK Document `LlmAgent`."""
    settings = get_settings()
    selected_model = model or settings.default_model

    if structured:
        return LlmAgent(
            name=name or "document_agent",
            model=selected_model,
            description=(
                "Reads PDF and plain-text technical documents, summarizes architecture and "
                "runbooks, extracts configuration values/errors, and answers grounded questions."
            ),
            instruction=DOCUMENT_AGENT_INSTRUCTION,
            output_schema=DocumentAnalysisResult,
            disallow_transfer_to_parent=True,
            disallow_transfer_to_peers=True,
        )

    return LlmAgent(
        name=name or "document_specialist",
        model=selected_model,
        description=(
            "Document specialist for reading uploaded PDFs, runbooks, logs, and configuration "
            "files and answering technical questions with supporting citations."
        ),
        instruction=DOCUMENT_DELEGATE_INSTRUCTION,
        tools=[read_local_reference_document],
    )


def analyze_document(
    doc_bytes: bytes,
    filename: str = "document.pdf",
    question: str = "Summarize this technical document and highlight critical configuration settings or errors.",
    user_id: str = "workshop_user",
    session_id: str = "document_session",
) -> tuple[DocumentAnalysisResult, AgentExecutionTrace]:
    """Validate, parse, and analyze a PDF or text document using the ADK Document Agent."""
    clean_question = validate_prompt_input(question)
    parsed = extract_document_content(doc_bytes, filename)

    media_parts: list[types.Part] = []
    if parsed["mime_type"] == "application/pdf":
        # Native Gemini multimodal PDF comprehension (tables, layouts, diagrams) + page text hints
        media_parts.append(types.Part.from_bytes(data=doc_bytes, mime_type="application/pdf"))
        prompt_body = (
            f"Document Filename: {parsed['filename']} ({parsed['page_count']} pages)\n"
            f"User Question: {clean_question}\n\n"
            f"Detected Configuration/Error Highlights:\n"
            + ("\n".join(parsed["detected_highlights"]) or "None pre-flagged")
        )
    else:
        prompt_body = (
            f"Document Filename: {parsed['filename']} ({parsed.get('line_count', 1)} lines)\n"
            f"User Question: {clean_question}\n\n"
            f"--- Document Content (with line numbers for citation) ---\n"
            f"{parsed['extracted_text'][:24000]}"
        )

    agent = create_document_agent(structured=True)
    _, result, trace = execute_adk_agent(
        agent=agent,
        prompt_text=prompt_body,
        media_parts=media_parts,
        user_id=user_id,
        session_id=session_id,
        schema_cls=DocumentAnalysisResult,
        cache_payload=doc_bytes,
    )
    assert result is not None

    GLOBAL_MEMORY.short_term.add_turn(
        session_id=session_id,
        role="user",
        content=f"[Document: {parsed['filename']}] {clean_question}",
        modality="document",
    )
    GLOBAL_MEMORY.short_term.add_turn(
        session_id=session_id,
        role="assistant",
        content=result.answer,
        modality="text",
        agent_name=agent.name,
    )
    return result, trace
