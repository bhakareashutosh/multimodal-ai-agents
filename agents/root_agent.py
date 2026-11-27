"""Root Multi-Agent Coordinator built with Google ADK `LlmAgent` and `sub_agents` delegation."""

from __future__ import annotations

from typing import Any

from google.adk.agents import LlmAgent
from google.adk.tools import ToolContext
from google.genai import types

from agents.audio_agent.agent import create_audio_agent
from agents.document_agent.agent import create_document_agent
from agents.reasoning_agent.agent import create_reasoning_agent
from agents.runner_utils import execute_adk_agent
from agents.vision_agent.agent import create_vision_agent
from core.config import get_settings
from core.safety import validate_prompt_input
from core.schemas import AgentExecutionTrace
from memory.memory_manager import GLOBAL_MEMORY
from tools.audio_processing import preprocess_audio_bytes
from tools.diagnostic_tools import (
    request_remediation_approval,
    simulate_diagnostic_check,
    suggest_diagnostic_commands,
)
from tools.document_reader import extract_document_content, read_local_reference_document
from tools.image_analysis import preprocess_image_bytes
from tools.knowledge_search import search_troubleshooting_kb
from tools.system_information import get_workshop_runtime_info

ROOT_COORDINATOR_INSTRUCTION = """You are the Root Multimodal Coordinator Agent built with Google Agent Development Kit (ADK).

You lead a team of specialized ADK sub-agents and diagnostic tools:
- `vision_specialist`: Delegate here when an image or screenshot is attached or visual UI/terminal inspection is needed.
- `audio_specialist`: Delegate here when an audio clip is attached or spoken recording analysis is requested.
- `document_specialist`: Delegate here when a PDF/text document is attached or a reference runbook/config needs inspection.
- `reasoning_specialist`: Delegate here when multi-signal root-cause correlation or complex troubleshooting synthesis is required.

You also have direct tools for:
- `save_user_preference_tool`: Save user preferences (e.g., preferred cluster platform, experience level) into session state and persistent SQLite memory.
- `recall_past_lab_issues_tool`: Search previously encountered lab incidents in SQLite long-term memory.
- `search_troubleshooting_kb`, `suggest_diagnostic_commands`, `simulate_diagnostic_check`, `request_remediation_approval`, and `get_workshop_runtime_info`.

Routing rules:
1. Choose the most appropriate specialized sub-agent when visual, audio, document, or deep root-cause reasoning is central to the user's request.
2. For direct preference updates, runtime checks, or quick multi-tool questions, invoke the relevant tools directly and answer clearly.
3. Never execute host commands and never expose internal chain-of-thought.
"""


def save_user_preference_tool(
    pref_key: str,
    pref_value: str,
    tool_context: ToolContext,
) -> dict[str, Any]:
    """Save a user preference into both ADK session state and persistent SQLite long-term memory.

    Args:
        pref_key: Preference identifier (e.g., 'default_environment', 'skill_level').
        pref_value: Preference value (e.g., 'Kubernetes', 'beginner').
    """
    user_id = str(tool_context.state.get("user_id", "workshop_user"))
    tool_context.state[f"pref:{pref_key}"] = pref_value
    GLOBAL_MEMORY.long_term.set_preference(user_id=user_id, key=pref_key, value=pref_value)
    return {
        "status": "saved",
        "user_id": user_id,
        "pref_key": pref_key,
        "pref_value": pref_value,
    }


def recall_past_lab_issues_tool(
    query: str,
    environment: str = "",
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Search persistent SQLite memory for previously diagnosed lab issues matching a query.

    Args:
        query: Error keyword or symptom to search (e.g., 'ImagePullBackOff', 'disk').
        environment: Optional platform filter ('Linux', 'Docker', 'Kubernetes', 'OpenShift').
    """
    user_id = None
    if tool_context is not None:
        user_id = str(tool_context.state.get("user_id", "")) or None
    incidents = GLOBAL_MEMORY.long_term.search_incidents(
        query=query,
        user_id=user_id,
        environment=environment or None,
        limit=5,
    )
    return {
        "matches_found": len(incidents),
        "incidents": incidents,
    }


def create_root_agent(model: str | None = None) -> LlmAgent:
    """Instantiate the complete ADK multi-agent hierarchy with specialized sub-agents and tools."""
    settings = get_settings()
    selected_model = model or settings.default_model

    vision_sub = create_vision_agent(model=selected_model, structured=False, name="vision_specialist")
    audio_sub = create_audio_agent(model=selected_model, structured=False, name="audio_specialist")
    doc_sub = create_document_agent(model=selected_model, structured=False, name="document_specialist")
    reasoning_sub = create_reasoning_agent(
        model=settings.reasoning_model,
        structured=False,
        name="reasoning_specialist",
    )

    return LlmAgent(
        name="multimodal_root_coordinator",
        model=selected_model,
        description="Root coordinator routing multimodal requests across Vision, Audio, Document, and Reasoning ADK agents.",
        instruction=ROOT_COORDINATOR_INSTRUCTION,
        sub_agents=[vision_sub, audio_sub, doc_sub, reasoning_sub],
        tools=[
            save_user_preference_tool,
            recall_past_lab_issues_tool,
            search_troubleshooting_kb,
            suggest_diagnostic_commands,
            simulate_diagnostic_check,
            request_remediation_approval,
            read_local_reference_document,
            get_workshop_runtime_info,
        ],
    )


# Export module-level `root_agent` for `adk web` / `adk run` CLI compatibility
root_agent = create_root_agent()


def run_multi_agent_request(
    prompt: str,
    image_upload: tuple[bytes, str] | None = None,
    audio_upload: tuple[bytes, str] | None = None,
    document_upload: tuple[bytes, str] | None = None,
    user_id: str = "workshop_user",
    session_id: str = "multi_agent_session",
) -> tuple[str, AgentExecutionTrace]:
    """Execute a natural-language (and optionally multimodal) request through the ADK Root Agent."""
    clean_prompt = validate_prompt_input(prompt)
    media_parts: list[types.Part] = []
    extra_notes: list[str] = []
    payload_hash_bytes = bytearray()

    if image_upload:
        img_bytes, img_name = image_upload
        opt_img, img_mime, img_meta = preprocess_image_bytes(img_bytes, img_name)
        media_parts.append(types.Part.from_bytes(data=opt_img, mime_type=img_mime))
        extra_notes.append(f"Attached Image: {img_meta['filename']} ({img_meta['processed_dimensions']})")
        payload_hash_bytes.extend(opt_img)

    if audio_upload:
        aud_bytes, aud_name = audio_upload
        val_aud, aud_mime, aud_meta = preprocess_audio_bytes(aud_bytes, aud_name)
        media_parts.append(types.Part.from_bytes(data=val_aud, mime_type=aud_mime))
        extra_notes.append(f"Attached Audio: {aud_meta['filename']} ({aud_mime})")
        payload_hash_bytes.extend(val_aud)

    if document_upload:
        doc_bytes, doc_name = document_upload
        parsed_doc = extract_document_content(doc_bytes, doc_name)
        if parsed_doc["mime_type"] == "application/pdf":
            media_parts.append(types.Part.from_bytes(data=doc_bytes, mime_type="application/pdf"))
            extra_notes.append(f"Attached PDF: {parsed_doc['filename']} ({parsed_doc['page_count']} pages)")
        else:
            extra_notes.append(
                f"Attached Text Document ({parsed_doc['filename']}):\n{parsed_doc['extracted_text'][:12000]}"
            )
        payload_hash_bytes.extend(doc_bytes)

    memory_ctx = GLOBAL_MEMORY.build_context_summary(
        user_id=user_id,
        session_id=session_id,
        query=clean_prompt,
    )
    full_prompt = clean_prompt
    if extra_notes:
        full_prompt += "\n\n" + "\n".join(extra_notes)
    full_prompt += f"\n\n[Memory Context]\n{memory_ctx}"

    coordinator = create_root_agent()
    response_text, _, trace = execute_adk_agent(
        agent=coordinator,
        prompt_text=full_prompt,
        media_parts=media_parts,
        user_id=user_id,
        session_id=session_id,
        state_delta={"user_id": user_id},
        enable_cache=False,  # Interactive multi-turn coordinator should reflect live session memory
        cache_payload=bytes(payload_hash_bytes) if payload_hash_bytes else None,
    )

    GLOBAL_MEMORY.short_term.add_turn(
        session_id=session_id,
        role="user",
        content=clean_prompt,
        modality="multimodal" if media_parts else "text",
    )
    GLOBAL_MEMORY.short_term.add_turn(
        session_id=session_id,
        role="assistant",
        content=response_text,
        modality="text",
        agent_name=" -> ".join(trace.agents_involved),
    )
    GLOBAL_MEMORY.persist_session(user_id=user_id, session_id=session_id)
    return response_text, trace
